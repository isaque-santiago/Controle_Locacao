-- =====================================================================
-- 20261203140000_conector_quem_pediu.sql
-- Registra quem pediu cada gravação direta do conector do claude.ai (seção 24 do plano, lacuna 3 da
-- revisão de 03/12/2026). O token OAuth já carrega o `sub` (o usuário dono que autorizou o Claude, ver
-- `src/web/rotas/conector.py`), mas esse dado nunca chegava a `pendencias_lancamento`: as RPCs gravam
-- `criado_por = auth.uid()`, que é sempre o usuário de serviço do conector, não quem autorizou. Hoje há
-- mais de um usuário dono (seção 24.7a do plano; `administradores`, migration `20261105120000`), e não
-- dava para saber quem disparou qual lançamento pelo chat.
--
--   * `administradores.nome`: nome para exibir (preenchido manualmente pelo dono, junto do `insert` que já
--     é feito hoje; ver README, "Administradores"). Continua sem email nem outro dado sensível.
--   * `pendencias_lancamento.solicitado_por`: o administrador que autorizou o token usado na chamada; `null`
--     para propostas manuais (sem conector) ou se o administrador foi removido depois.
--   * `rpc_administradores_listar()`: qualquer administrador lê `{user_id, nome}` de todos (sem email), para
--     telas mostrarem "Pedido por: Fulano".
--   * As quatro RPCs de gravação direta passam a receber `payload->>'solicitado_por'` e gravá-lo. O valor
--     NUNCA vem dos argumentos da ferramenta do chat (o esquema MCP não tem esse campo): só o próprio
--     servidor, lendo o `sub` do token já verificado, pode preenchê-lo (`src/web/rotas/conector.py`); se o
--     valor não corresponder a um administrador atual, é ignorado (grava `null`) em vez de falhar a gravação.
--
-- Compatível com a versão anterior do app: só colunas novas com padrão, uma função nova e um parâmetro novo
-- (com padrão `null`) nas funções existentes.
-- =====================================================================

alter table administradores add column if not exists nome text check (length(nome) <= 160);

alter table pendencias_lancamento
  add column if not exists solicitado_por uuid references administradores(user_id) on delete set null;

-- ---------- Registra a gravação automática, agora com quem pediu ----------
-- `create or replace` não troca a lista de parâmetros: a função antiga (12 parâmetros) precisa ser apagada antes de criar a
-- nova (13, com `p_solicitado_por` no fim), senão ficam as duas e uma chamada com 12 argumentos vira ambígua.
drop function if exists fn_pend_registrar_automatica(uuid, text, text, text, jsonb, text, text, uuid, uuid, uuid, uuid, uuid);

create or replace function fn_pend_registrar_automatica(
  p_id uuid, p_tipo text, p_origem text, p_chave text, p_dados jsonb, p_resumo text, p_trecho text, p_registro uuid,
  p_cliente uuid default null, p_contrato uuid default null, p_cobranca uuid default null, p_moto uuid default null,
  p_solicitado_por uuid default null) returns void
language sql security definer set search_path = public as $$
  insert into pendencias_lancamento (id, tipo, origem, chave_operacao, dados, cliente_id, contrato_id, cobranca_id, moto_id, resumo,
                                     trecho_origem, avisos, status, registro_id, criado_por, decidido_por, decidido_em, decisao_automatica,
                                     solicitado_por)
  values (p_id, p_tipo, p_origem, p_chave, p_dados, p_cliente, p_contrato, p_cobranca, p_moto, p_resumo, p_trecho, '[]'::jsonb,
          'aprovada', p_registro, auth.uid(), auth.uid(), now(), true, p_solicitado_por);
$$;

-- Administrador válido pelo payload, ou null (não informado ou já não é administrador: nunca falha a gravação por isso).
create or replace function fn_pend_solicitado_por(p_payload jsonb) returns uuid
language plpgsql stable security definer set search_path = public as $$
declare
  v_id uuid;
begin
  begin
    v_id := nullif(p_payload->>'solicitado_por', '')::uuid;
  exception when others then
    return null;
  end;
  if v_id is null or not exists (select 1 from administradores where user_id = v_id) then
    return null;
  end if;
  return v_id;
end $$;

-- ---------- Pagamento ----------
create or replace function rpc_conector_registrar_pagamento(payload jsonb) returns jsonb
language plpgsql security definer set search_path = public as $$
declare
  c        record;
  v_dados  jsonb;
  v_vinc   record;
  v_avisos jsonb;
  v_id     uuid := gen_random_uuid();
  v_reg    uuid;
  v_ja     jsonb;
  v_quem   uuid;
begin
  select * into c from fn_pend_confere_chamada(payload);
  v_ja := fn_pend_ja_gravada(c.o_chave);
  if v_ja is not null then return v_ja; end if;
  v_quem := fn_pend_solicitado_por(payload);

  v_dados := fn_pend_normalizar('pagamento', payload->'dados');
  if (v_dados->>'valor')::numeric > 10000 then
    return fn_pend_recusa('acima_do_teto', 'O valor passa de R$ 10.000,00, o máximo que o chat grava sozinho. Registre pelo app.');
  end if;
  select * into v_vinc from fn_pend_vinculos('pagamento', v_dados);
  v_avisos := fn_pend_avisos('pagamento', v_dados);
  if jsonb_array_length(v_avisos) > 0 then
    return fn_pend_recusa('duvida', fn_pend_textos_dos_avisos(v_avisos), v_avisos);
  end if;

  insert into pagamentos (cobranca_id, data_pagamento, valor, multa_juros, forma, observacoes, chave_operacao)
  values ((v_dados->>'cobranca_id')::uuid, (v_dados->>'data_pagamento')::date, (v_dados->>'valor')::numeric,
          (v_dados->>'multa_juros')::numeric, v_dados->>'forma', v_dados->>'observacoes', v_id)
  returning id into v_reg;
  perform fn_pend_registrar_automatica(v_id, 'pagamento', c.o_origem, c.o_chave, v_dados, v_vinc.o_resumo, c.o_trecho, v_reg,
                                       v_vinc.o_cliente, v_vinc.o_contrato, v_vinc.o_cobranca, v_vinc.o_moto, v_quem);
  return jsonb_build_object('gravado', true, 'repetida', false, 'pendencia_id', v_id, 'registro_id', v_reg, 'resumo', v_vinc.o_resumo);
end $$;

-- ---------- Despesa ----------
create or replace function rpc_conector_registrar_despesa(payload jsonb) returns jsonb
language plpgsql security definer set search_path = public as $$
declare
  c        record;
  v_dados  jsonb;
  v_vinc   record;
  v_avisos jsonb;
  v_id     uuid := gen_random_uuid();
  v_reg    uuid;
  v_ja     jsonb;
  v_quem   uuid;
begin
  select * into c from fn_pend_confere_chamada(payload);
  v_ja := fn_pend_ja_gravada(c.o_chave);
  if v_ja is not null then return v_ja; end if;
  v_quem := fn_pend_solicitado_por(payload);

  v_dados := fn_pend_normalizar('despesa', payload->'dados');
  if (v_dados->>'valor')::numeric > 5000 then
    return fn_pend_recusa('acima_do_teto', 'O valor passa de R$ 5.000,00, o máximo que o chat grava sozinho. Registre pelo app.');
  end if;
  select * into v_vinc from fn_pend_vinculos('despesa', v_dados);
  v_avisos := fn_pend_avisos('despesa', v_dados);
  if jsonb_array_length(v_avisos) > 0 then
    return fn_pend_recusa('duvida', fn_pend_textos_dos_avisos(v_avisos), v_avisos);
  end if;

  insert into despesas (data, moto_id, descricao_veiculo, categoria, valor, repassar_locatario, observacoes)
  values ((v_dados->>'data')::date, nullif(v_dados->>'moto_id', '')::uuid, v_dados->>'descricao_veiculo', v_dados->>'categoria',
          (v_dados->>'valor')::numeric, (v_dados->>'repassar_locatario')::boolean, v_dados->>'observacoes')
  returning id into v_reg;
  perform fn_pend_registrar_automatica(v_id, 'despesa', c.o_origem, c.o_chave, v_dados, v_vinc.o_resumo, c.o_trecho, v_reg,
                                       null, null, null, v_vinc.o_moto, v_quem);
  return jsonb_build_object('gravado', true, 'repetida', false, 'pendencia_id', v_id, 'registro_id', v_reg, 'resumo', v_vinc.o_resumo);
end $$;

-- ---------- Cliente ----------
create or replace function rpc_conector_cadastrar_cliente(payload jsonb) returns jsonb
language plpgsql security definer set search_path = public as $$
declare
  c         record;
  d         jsonb := payload->'dados';
  v_nome    text;
  v_cpf     text;
  v_prov    boolean;
  v_tel     text;
  v_zap     text;
  v_email   text;
  v_end     text;
  v_obs     text;
  v_outro   record;
  v_n       int := 1;
  v_id      uuid := gen_random_uuid();
  v_cli     uuid;
  v_ja      jsonb;
  v_resumo  text;
  v_quem    uuid;
begin
  select * into c from fn_pend_confere_chamada(payload);
  v_ja := fn_pend_ja_gravada(c.o_chave);
  if v_ja is not null then return v_ja; end if;
  v_quem := fn_pend_solicitado_por(payload);
  if d is null or jsonb_typeof(d) <> 'object' then raise exception 'Os dados do cliente precisam ser um objeto.'; end if;

  v_nome := fn_pend_texto(d->>'nome', 160, 'nome');
  if v_nome is null or length(v_nome) < 3 or position(' ' in v_nome) = 0 then
    raise exception 'Informe o nome completo do cliente (nome e sobrenome).';
  end if;
  v_prov := coalesce((d->>'cpf_provisorio')::boolean, false);
  v_cpf := regexp_replace(coalesce(d->>'cpf', ''), '\D', '', 'g');
  if v_prov and v_cpf <> '' then raise exception 'Com cpf_provisorio não se informa CPF.'; end if;
  if not v_prov and not fn_cpf_valido(v_cpf) then
    raise exception 'Informe um CPF válido; sem CPF, marque cpf_provisorio e complete depois.';
  end if;
  v_tel := fn_pend_telefone(d->>'telefone', 'telefone');
  v_zap := fn_pend_telefone(d->>'whatsapp', 'WhatsApp');
  v_email := fn_pend_texto(d->>'email', 160, 'e-mail');
  if v_email is not null and v_email !~ '^[^@\s]+@[^@\s]+\.[^@\s]+$' then raise exception 'Informe um e-mail válido.'; end if;
  v_end := fn_pend_texto(d->>'endereco', 300, 'endereco');
  v_obs := fn_pend_texto(d->>'observacoes', 500, 'observacoes');

  if not v_prov then
    select nome into v_outro from clientes where cpf = v_cpf;
    if found then
      return fn_pend_recusa('cpf_ja_cadastrado', 'Já existe o cliente ' || v_outro.nome || ' com este CPF.');
    end if;
  end if;
  select nome, cpf into v_outro from clientes
   where fn_pend_sem_acento(nome) = fn_pend_sem_acento(v_nome) limit 1;
  if found and not coalesce((d->>'confirmar_homonimo')::boolean, false) then
    return fn_pend_recusa('homonimo', 'Já existe um cliente com este nome (CPF final ' || right(v_outro.cpf, 4)
      || '). Se é outra pessoa, confirme com confirmar_homonimo.');
  end if;

  if v_prov then  -- CPF provisório: 0000000000N com dígito verificador inválido e ainda não usado
    loop
      v_cpf := lpad(v_n::text, 11, '0');
      exit when not fn_cpf_valido(v_cpf) and not exists (select 1 from clientes where cpf = v_cpf);
      v_n := v_n + 1;
      if v_n > 100000 then raise exception 'Não foi possível gerar um CPF provisório livre.'; end if;  -- nunca fica em laço
    end loop;
    v_obs := '[CPF PROVISÓRIO]' || coalesce(' ' || v_obs, '');
  end if;

  insert into clientes (nome, cpf, telefone, whatsapp, email, endereco, observacoes)
  values (v_nome, v_cpf, v_tel, v_zap, v_email, v_end, v_obs) returning id into v_cli;
  v_resumo := 'Cliente cadastrado: ' || v_nome || case when v_prov then ' (CPF provisório ' || v_cpf || ')' else ' (CPF final ' || right(v_cpf, 4) || ')' end;
  perform fn_pend_registrar_automatica(v_id, 'cliente', c.o_origem, c.o_chave,
            jsonb_build_object('nome', v_nome, 'cpf_final', right(v_cpf, 4), 'cpf_provisorio', v_prov), v_resumo, c.o_trecho, v_cli, v_cli,
            null, null, null, v_quem);
  return jsonb_build_object('gravado', true, 'repetida', false, 'pendencia_id', v_id, 'registro_id', v_cli, 'resumo', v_resumo);
end $$;

-- ---------- Veículo ----------
create or replace function rpc_conector_cadastrar_veiculo(payload jsonb) returns jsonb
language plpgsql security definer set search_path = public as $$
declare
  c        record;
  d        jsonb := payload->'dados';
  v_placa  text;
  v_marca  text;
  v_modelo text;
  v_tipo   text;
  v_km     int;
  v_af     int;
  v_am     int;
  v_cor    text;
  v_obs    text;
  v_id     uuid := gen_random_uuid();
  v_moto   uuid;
  v_ja     jsonb;
  v_resumo text;
  v_quem   uuid;
begin
  select * into c from fn_pend_confere_chamada(payload);
  v_ja := fn_pend_ja_gravada(c.o_chave);
  if v_ja is not null then return v_ja; end if;
  v_quem := fn_pend_solicitado_por(payload);
  if d is null or jsonb_typeof(d) <> 'object' then raise exception 'Os dados do veículo precisam ser um objeto.'; end if;

  v_placa := upper(regexp_replace(coalesce(d->>'placa', ''), '[\s-]', '', 'g'));
  if v_placa !~ '^[A-Z]{3}([0-9]{4}|[0-9][A-Z][0-9]{2})$' then raise exception 'Placa: use ABC1234 ou ABC1D23.'; end if;
  v_marca := fn_pend_texto(d->>'marca', 60, 'marca');
  v_modelo := fn_pend_texto(d->>'modelo', 80, 'modelo');
  if v_marca is null or v_modelo is null then raise exception 'Informe a marca e o modelo do veículo.'; end if;
  v_tipo := fn_pend_sem_acento(coalesce(nullif(btrim(d->>'tipo'), ''), 'moto'));
  if v_tipo not in ('moto', 'carro') then raise exception 'O tipo precisa ser moto ou carro.'; end if;
  begin
    v_km := coalesce(nullif(replace(coalesce(d->>'km_atual', ''), '.', ''), '')::int, 0);
    v_af := nullif(d->>'ano_fabricacao', '')::int;
    v_am := nullif(d->>'ano_modelo', '')::int;
  exception when others then
    raise exception 'Quilometragem e anos precisam ser números inteiros.';
  end;
  if v_km < 0 or v_km > 2000000 then raise exception 'A quilometragem precisa estar entre 0 e 2.000.000.'; end if;
  if v_af is not null and v_af not between 1950 and extract(year from hoje_br())::int + 1
     or v_am is not null and v_am not between 1950 and extract(year from hoje_br())::int + 1 then
    raise exception 'Informe anos entre 1950 e o ano que vem.';
  end if;
  v_cor := left(fn_pend_texto(d->>'cor', 80, 'cor'), 40);
  v_obs := fn_pend_texto(d->>'observacoes', 500, 'observacoes');

  if exists (select 1 from motos where placa = v_placa) then
    return fn_pend_recusa('placa_ja_cadastrada', 'Já existe um veículo com a placa ' || v_placa || '.');
  end if;
  insert into motos (placa, marca, modelo, tipo, km_atual, ano_fabricacao, ano_modelo, cor, observacoes)
  values (v_placa, v_marca, v_modelo, v_tipo, v_km, v_af, v_am, v_cor, v_obs) returning id into v_moto;
  v_resumo := 'Veículo cadastrado: ' || v_placa || ', ' || v_marca || ' ' || v_modelo;
  perform fn_pend_registrar_automatica(v_id, 'veiculo', c.o_origem, c.o_chave,
            jsonb_build_object('placa', v_placa, 'marca', v_marca, 'modelo', v_modelo, 'tipo', v_tipo), v_resumo, c.o_trecho, v_moto,
            null, null, null, v_moto, v_quem);
  return jsonb_build_object('gravado', true, 'repetida', false, 'pendencia_id', v_id, 'registro_id', v_moto, 'resumo', v_resumo);
end $$;

-- ---------- Últimos lançamentos: agora também com quem pediu ----------
create or replace function rpc_conector_minhas_pendencias(p_limite int default 10) returns jsonb
language plpgsql stable security definer set search_path = public as $$
declare
  v_limite int := least(greatest(coalesce(p_limite, 10), 1), 50);
begin
  perform fn_pend_exige_servico_ou_dono();
  return coalesce((
    select jsonb_agg(jsonb_build_object('id', id, 'tipo', tipo, 'resumo', resumo, 'status', status, 'motivo_recusa', motivo_recusa,
                                         'decisao_automatica', decisao_automatica, 'desfeita_em', desfeita_em, 'criado_em', criado_em,
                                         'solicitado_por', solicitado_por)
                     order by criado_em desc)
      from (select * from pendencias_lancamento where origem in ('chat_financeiro', 'chat_contratos')
             order by criado_em desc limit v_limite) p
  ), '[]'::jsonb);
end $$;

-- ---------- Nome de cada administrador, para telas mostrarem "Pedido por: ..." ----------
create or replace function rpc_administradores_listar() returns jsonb
language plpgsql stable security definer set search_path = public as $$
begin
  perform fn_pend_exige_dono();
  return coalesce((select jsonb_agg(jsonb_build_object('user_id', user_id, 'nome', nome) order by nome nulls last, user_id)
                      from administradores), '[]'::jsonb);
end $$;

-- ---------- Permissões ----------
revoke all on function fn_pend_solicitado_por(jsonb) from public, anon, authenticated;
revoke all on function rpc_administradores_listar() from public, anon;
grant execute on function rpc_administradores_listar() to authenticated;

notify pgrst, 'reload schema';
