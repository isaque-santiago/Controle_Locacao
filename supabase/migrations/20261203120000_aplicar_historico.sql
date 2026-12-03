-- =====================================================================
-- 20261203120000_aplicar_historico.sql
-- Aplicar o histórico do conector no financeiro, sem carga SQL manual (revisão da seção 24.9 do plano, 03/12/2026).
--
-- Decisão do dono: a "sessão de sincronização" externa (SQL colado à mão) deixa de ser o caminho. O dono decide, registro a
-- registro, dentro do próprio app (tela «Histórico dos chats»), e a gravação passa pelas MESMAS RPCs de negócio da gravação
-- direta do dia a dia (nunca `insert` fora de RPC). A caixa de rascunho e a comparação automática (`ja_existe`/`nova`/`diverge`)
-- continuam do jeito que estão: só mudou o que acontece depois da comparação.
--
--   rpc_historico_aplicar(p_id, p_ajustes)   só dono: aplica UM registro do rascunho, numa transação única.
--     - `nova` e `sem_comparacao` (já corrigido pelo dono) aplicam direto; `diverge` exige `p_ajustes` com o dado corrigido;
--     - cliente e veículo: mesma validação de `rpc_conector_cadastrar_cliente`/`veiculo` (CPF, placa, homônimo, provisório);
--     - contrato: resolve cliente e veículo já aplicados/cadastrados e chama `rpc_criar_contrato` (precisa de
--       `periodicidade` e `valor_periodo`; sem eles, ou sem cliente/veículo identificados, recusa com o motivo);
--     - pagamento: resolve o cliente e procura uma cobrança ABERTA do contrato dele na janela de datas (mesma janela de
--       `fn_hist_comparar`); sem cobrança encontrada, recusa — não cria cobrança nova, isso é desenho de agenda, fora daqui;
--     - despesa: mesma validação de `rpc_conector_registrar_despesa`, mas SEM o teto de R$ 5.000,00 (aqui é decisão do
--       dono, não gravação automática do chat; vale o limite de R$ 50.000,00 de `fn_pend_normalizar`);
--     - multa, dívida, movimento de sócio e "outro" NÃO são suportados por esta RPC (não há tela nem RPC de negócio para
--       eles ainda): recusa pedindo para tratar fora, por enquanto.
--   O que foi aplicado marca `historico_chat_registros.situacao = 'aplicada'` e grava uma linha em `pendencias_lancamento`
--   (coluna nova `historico_registro_id`, `decisao_automatica = false`): um rastro único para gravação automática do chat,
--   pendência manual e histórico aplicado.
--
-- Depende de 20261124120000 (pendencias_lancamento), 20261124130000 (fn_pend_*, fn_cpf_valido) e 20261125130000
-- (historico_chat_registros, fn_hist_comparar, fn_hist_tipo_de_cobranca). Compatível com a versão anterior: só objetos novos
-- e uma coluna nova; o `tipo` de pendência ganha 'contrato' (cliente e veículo já estavam liberados).
-- =====================================================================

alter table pendencias_lancamento
  add column if not exists historico_registro_id uuid references historico_chat_registros(id) on delete set null;
create index if not exists ix_pendencias_historico on pendencias_lancamento (historico_registro_id) where historico_registro_id is not null;

alter table pendencias_lancamento drop constraint if exists pendencias_lancamento_tipo_check;
alter table pendencias_lancamento add constraint pendencias_lancamento_tipo_check
  check (tipo in ('pagamento', 'despesa', 'cliente', 'veiculo', 'contrato'));

-- ---------- Resolver cliente e veículo pelos dados livres do registro (mesma comparação de fn_hist_comparar) ----------
create or replace function fn_hist_resolver_cliente(p_dados jsonb) returns uuid
language plpgsql stable security definer set search_path = public as $$
declare
  v_cpf  text := nullif(p_dados->>'cpf', '');
  v_nome text := coalesce(nullif(p_dados->>'cliente', ''), nullif(p_dados->>'nome', ''));
  v_id   uuid;
begin
  if v_cpf is not null then
    select id into v_id from clientes where cpf = v_cpf;
    if found then return v_id; end if;
  end if;
  if v_nome is not null then
    select id into v_id from clientes where fn_pend_sem_acento(nome) = fn_pend_sem_acento(v_nome) limit 1;
    if found then return v_id; end if;
  end if;
  return null;
end $$;

create or replace function fn_hist_resolver_moto(p_dados jsonb) returns uuid
language plpgsql stable security definer set search_path = public as $$
declare
  v_placa text := nullif(p_dados->>'placa', '');
  v_id    uuid;
begin
  if v_placa is null then return null; end if;
  select id into v_id from motos where placa = v_placa;
  return v_id;
end $$;

-- Cobrança ABERTA do contrato do cliente (e da moto, se informada) dentro da janela de datas (mesma de fn_hist_comparar).
create or replace function fn_hist_resolver_cobranca(p_cliente uuid, p_moto uuid, p_data date, p_dados jsonb) returns uuid
language plpgsql stable security definer set search_path = public as $$
declare
  v_cob    text := fn_hist_tipo_de_cobranca(p_dados->>'finalidade');
  v_estim  boolean;
  v_janela int;
  v_id     uuid;
begin
  if p_cliente is null or p_data is null then return null; end if;
  begin v_estim := coalesce((p_dados->>'data_estimada')::boolean, false); exception when others then v_estim := false; end;
  v_janela := case when v_estim then 7 else 0 end;
  select c.id into v_id
    from cobrancas c
    join contratos ct on ct.id = c.contrato_id
   where ct.cliente_id = p_cliente
     and c.status = 'aberta'
     and (v_cob is null or c.tipo = v_cob)
     and (p_moto is null or ct.moto_id = p_moto or exists (
           select 1 from contrato_motos cm where cm.contrato_id = ct.id and cm.moto_id = p_moto))
     and c.vencimento between p_data - v_janela and p_data + v_janela
   order by abs(c.vencimento - p_data)
   limit 1;
  return v_id;
end $$;

-- ---------- Registra no histórico uma aplicação decidida pelo dono (decisao_automatica = false) ----------
create or replace function fn_pend_registrar_aplicacao(
  p_tipo text, p_origem text, p_dados jsonb, p_resumo text, p_trecho text, p_registro uuid, p_historico uuid,
  p_cliente uuid default null, p_contrato uuid default null, p_cobranca uuid default null, p_moto uuid default null) returns uuid
language plpgsql security definer set search_path = public as $$
declare v_id uuid := gen_random_uuid();
begin
  insert into pendencias_lancamento (id, tipo, origem, chave_operacao, dados, cliente_id, contrato_id, cobranca_id, moto_id,
                                     resumo, trecho_origem, avisos, status, registro_id, criado_por, decidido_por, decidido_em,
                                     decisao_automatica, historico_registro_id)
  values (v_id, p_tipo, p_origem, 'historico:' || p_historico::text, p_dados, p_cliente, p_contrato, p_cobranca, p_moto,
          p_resumo, p_trecho, '[]'::jsonb, 'aprovada', p_registro, auth.uid(), auth.uid(), now(), false, p_historico)
  returning id into v_id;
  return v_id;
end $$;

-- ---------- Cliente ----------
create or replace function fn_hist_aplicar_cliente(p_dados jsonb) returns jsonb
language plpgsql security definer set search_path = public as $$
declare
  v_nome text; v_cpf text; v_prov boolean; v_tel text; v_zap text; v_email text; v_end text; v_obs text;
  v_outro record; v_n int := 1; v_cli uuid;
begin
  v_nome := fn_pend_texto(p_dados->>'nome', 160, 'nome');
  if v_nome is null or length(v_nome) < 3 or position(' ' in v_nome) = 0 then
    raise exception 'Informe o nome completo do cliente (nome e sobrenome); ajuste os dados antes de aplicar.';
  end if;
  v_prov := coalesce((p_dados->>'cpf_provisorio')::boolean, false);
  v_cpf := regexp_replace(coalesce(p_dados->>'cpf', ''), '\D', '', 'g');
  if v_prov and v_cpf <> '' then raise exception 'Com cpf_provisorio não se informa CPF.'; end if;
  if not v_prov and not fn_cpf_valido(v_cpf) then
    raise exception 'Informe um CPF válido; sem CPF, ajuste com cpf_provisorio=true.';
  end if;
  v_tel := fn_pend_telefone(p_dados->>'telefone', 'telefone');
  v_zap := fn_pend_telefone(p_dados->>'whatsapp', 'WhatsApp');
  v_email := fn_pend_texto(p_dados->>'email', 160, 'e-mail');
  if v_email is not null and v_email !~ '^[^@\s]+@[^@\s]+\.[^@\s]+$' then raise exception 'Informe um e-mail válido.'; end if;
  v_end := fn_pend_texto(p_dados->>'endereco', 300, 'endereco');
  v_obs := fn_pend_texto(p_dados->>'observacoes', 500, 'observacoes');

  if not v_prov then
    select nome into v_outro from clientes where cpf = v_cpf;
    if found then raise exception 'Já existe o cliente % com este CPF.', v_outro.nome; end if;
  end if;
  select nome, cpf into v_outro from clientes where fn_pend_sem_acento(nome) = fn_pend_sem_acento(v_nome) limit 1;
  if found and not coalesce((p_dados->>'confirmar_homonimo')::boolean, false) then
    raise exception 'Já existe um cliente com este nome (CPF final %). Se é outra pessoa, ajuste com confirmar_homonimo=true.', right(v_outro.cpf, 4);
  end if;

  if v_prov then  -- CPF provisório: 0000000000N com dígito verificador inválido e ainda não usado
    loop
      v_cpf := lpad(v_n::text, 11, '0');
      exit when not fn_cpf_valido(v_cpf) and not exists (select 1 from clientes where cpf = v_cpf);
      v_n := v_n + 1;
      if v_n > 100000 then raise exception 'Não foi possível gerar um CPF provisório livre.'; end if;
    end loop;
    v_obs := '[CPF PROVISÓRIO]' || coalesce(' ' || v_obs, '');
  end if;

  insert into clientes (nome, cpf, telefone, whatsapp, email, endereco, observacoes)
  values (v_nome, v_cpf, v_tel, v_zap, v_email, v_end, v_obs) returning id into v_cli;
  return jsonb_build_object('registro_id', v_cli, 'cliente_id', v_cli, 'resumo', 'Cliente cadastrado: ' || v_nome ||
    case when v_prov then ' (CPF provisório ' || v_cpf || ')' else ' (CPF final ' || right(v_cpf, 4) || ')' end);
end $$;

-- ---------- Veículo ----------
create or replace function fn_hist_aplicar_veiculo(p_dados jsonb) returns jsonb
language plpgsql security definer set search_path = public as $$
declare
  v_placa text; v_marca text; v_modelo text; v_tipo text; v_km int; v_af int; v_am int; v_cor text; v_obs text; v_moto uuid;
begin
  v_placa := upper(regexp_replace(coalesce(p_dados->>'placa', ''), '[\s-]', '', 'g'));
  if v_placa !~ '^[A-Z]{3}([0-9]{4}|[0-9][A-Z][0-9]{2})$' then raise exception 'Placa: use ABC1234 ou ABC1D23.'; end if;
  v_marca := fn_pend_texto(p_dados->>'marca', 60, 'marca');
  v_modelo := fn_pend_texto(p_dados->>'modelo', 80, 'modelo');
  if v_marca is null or v_modelo is null then raise exception 'Informe a marca e o modelo do veículo (ajuste os dados antes de aplicar).'; end if;
  v_tipo := fn_pend_sem_acento(coalesce(nullif(btrim(p_dados->>'tipo'), ''), 'moto'));
  if v_tipo not in ('moto', 'carro') then raise exception 'O tipo precisa ser moto ou carro.'; end if;
  begin
    v_km := coalesce(nullif(replace(coalesce(p_dados->>'km_atual', ''), '.', ''), '')::int, 0);
    v_af := nullif(p_dados->>'ano_fabricacao', '')::int;
    v_am := nullif(p_dados->>'ano_modelo', '')::int;
  exception when others then
    raise exception 'Quilometragem e anos precisam ser números inteiros.';
  end;
  if v_km < 0 or v_km > 2000000 then raise exception 'A quilometragem precisa estar entre 0 e 2.000.000.'; end if;
  v_cor := left(fn_pend_texto(p_dados->>'cor', 80, 'cor'), 40);
  v_obs := fn_pend_texto(p_dados->>'observacoes', 500, 'observacoes');
  if exists (select 1 from motos where placa = v_placa) then raise exception 'Já existe um veículo com a placa %.', v_placa; end if;

  insert into motos (placa, marca, modelo, tipo, km_atual, ano_fabricacao, ano_modelo, cor, observacoes)
  values (v_placa, v_marca, v_modelo, v_tipo, v_km, v_af, v_am, v_cor, v_obs) returning id into v_moto;
  return jsonb_build_object('registro_id', v_moto, 'moto_id', v_moto, 'resumo', 'Veículo cadastrado: ' || v_placa || ', ' || v_marca || ' ' || v_modelo);
end $$;

-- ---------- Contrato ----------
-- Cliente e veículo precisam já existir no sistema (aplicados antes, ou já cadastrados). Não cria contrato encerrado nem
-- parcelas antigas: só o contrato ativo, com as cobranças geradas a partir da data de início (mesma regra de rpc_criar_contrato).
create or replace function fn_hist_aplicar_contrato(p_dados jsonb, p_data date) returns jsonb
language plpgsql security definer set search_path = public as $$
declare
  v_cliente       uuid := fn_hist_resolver_cliente(p_dados);
  v_moto          uuid := fn_hist_resolver_moto(p_dados);
  v_periodicidade text := fn_pend_sem_acento(coalesce(p_dados->>'periodicidade', ''));
  v_valor         numeric;
  v_caucao        numeric := coalesce(nullif(p_dados->>'caucao_valor', '')::numeric, 0);
  v_payload       jsonb;
  v_resultado     jsonb;
  v_cliente_nome  text;
  v_placa         text;
begin
  if p_data is null then raise exception 'Este registro não tem a data de início: ajuste "data_inicio" antes de aplicar.'; end if;
  if v_cliente is null then
    raise exception 'Não foi possível identificar o cliente deste contrato (nome ou CPF). Aplique ou cadastre o cliente primeiro.';
  end if;
  if v_moto is null then
    raise exception 'Não foi possível identificar o veículo (placa) deste contrato. Aplique ou cadastre o veículo primeiro.';
  end if;
  begin v_valor := coalesce(nullif(p_dados->>'valor_periodo', ''), nullif(p_dados->>'valor', ''))::numeric; exception when others then v_valor := null; end;
  if v_valor is null or v_valor <= 0 then raise exception 'Informe valor_periodo (ajuste) para criar o contrato.'; end if;
  if v_periodicidade not in ('semanal', 'quinzenal', 'mensal', 'diaria') then
    raise exception 'Informe periodicidade (semanal, quinzenal, mensal ou diaria) para criar o contrato (ajuste).';
  end if;

  v_payload := jsonb_build_object('moto_id', v_moto, 'cliente_id', v_cliente, 'data_inicio', to_char(p_data, 'YYYY-MM-DD'),
                                  'periodicidade', v_periodicidade, 'valor_periodo', to_char(v_valor, 'FM999999990.00'),
                                  'caucao_valor', to_char(v_caucao, 'FM999999990.00'));
  v_resultado := rpc_criar_contrato(v_payload);
  select nome into v_cliente_nome from clientes where id = v_cliente;
  select placa into v_placa from motos where id = v_moto;
  return jsonb_build_object('registro_id', (v_resultado->>'contrato_id')::uuid, 'contrato_id', (v_resultado->>'contrato_id')::uuid,
                            'cliente_id', v_cliente, 'moto_id', v_moto,
                            'resumo', 'Contrato criado: ' || coalesce(v_cliente_nome, '?') || ' / ' || coalesce(v_placa, '?')
                                      || ' (' || fn_pend_moeda(v_valor) || ' por ' || v_periodicidade || ')');
end $$;

-- ---------- Pagamento ----------
-- Não cria cobrança: se não achar uma cobrança aberta do contrato do cliente na janela de datas, recusa (desenho próprio, fora daqui).
create or replace function fn_hist_aplicar_pagamento(p_dados jsonb, p_data date) returns jsonb
language plpgsql security definer set search_path = public as $$
declare
  v_cliente  uuid := fn_hist_resolver_cliente(p_dados);
  v_moto     uuid := fn_hist_resolver_moto(p_dados);
  v_cobranca uuid;
  v_payload  jsonb;
  v_vinc     record;
  v_avisos   jsonb;
  v_bloqueio text;
  v_reg      uuid;
begin
  if p_data is null then raise exception 'Este registro não tem data: ajuste "data" antes de aplicar.'; end if;
  if v_cliente is null then
    raise exception 'Não foi possível identificar o cliente (nome ou CPF) deste pagamento. Aplique o cliente primeiro ou ajuste os dados.';
  end if;
  v_cobranca := fn_hist_resolver_cobranca(v_cliente, v_moto, p_data, p_dados);
  if v_cobranca is null then
    raise exception 'Nenhuma cobrança aberta foi encontrada para esse cliente nesse período. Verifique o contrato e as cobranças pelo app antes de aplicar.';
  end if;

  v_payload := fn_pend_normalizar('pagamento', p_dados || jsonb_build_object('cobranca_id', v_cobranca::text, 'data_pagamento', to_char(p_data, 'YYYY-MM-DD')));
  select * into v_vinc from fn_pend_vinculos('pagamento', v_payload);
  v_avisos := fn_pend_avisos('pagamento', v_payload);
  select a->>'texto' into v_bloqueio from jsonb_array_elements(v_avisos) a
   where a->>'codigo' in ('cobranca_nao_identificada', 'cobranca_paga', 'cobranca_cancelada', 'valor_acima_do_saldo') limit 1;
  if v_bloqueio is not null then raise exception 'Não dá para aplicar: %', v_bloqueio; end if;

  insert into pagamentos (cobranca_id, data_pagamento, valor, multa_juros, forma, observacoes, chave_operacao)
  values ((v_payload->>'cobranca_id')::uuid, (v_payload->>'data_pagamento')::date, (v_payload->>'valor')::numeric,
          (v_payload->>'multa_juros')::numeric, v_payload->>'forma', v_payload->>'observacoes', gen_random_uuid())
  returning id into v_reg;
  return jsonb_build_object('registro_id', v_reg, 'resumo', v_vinc.o_resumo, 'cliente_id', v_vinc.o_cliente,
                            'contrato_id', v_vinc.o_contrato, 'cobranca_id', v_vinc.o_cobranca, 'moto_id', v_vinc.o_moto);
end $$;

-- ---------- Despesa ----------
-- Mesma validação da gravação direta do chat, sem o teto de R$ 5.000,00 (decisão do dono, não automática).
create or replace function fn_hist_aplicar_despesa(p_dados jsonb, p_data date) returns jsonb
language plpgsql security definer set search_path = public as $$
declare
  v_moto    uuid := fn_hist_resolver_moto(p_dados);
  v_payload jsonb;
  v_vinc    record;
  v_avisos  jsonb;
  v_bloqueio text;
  v_reg     uuid;
begin
  if p_data is null then raise exception 'Este registro não tem data: ajuste "data" antes de aplicar.'; end if;
  v_payload := p_dados || jsonb_build_object('data', to_char(p_data, 'YYYY-MM-DD'),
                                             'moto_id', coalesce(v_moto::text, ''),
                                             'observacoes', coalesce(p_dados->>'observacoes', p_dados->>'descricao'));
  v_payload := fn_pend_normalizar('despesa', v_payload);
  select * into v_vinc from fn_pend_vinculos('despesa', v_payload);
  v_avisos := fn_pend_avisos('despesa', v_payload);
  select a->>'texto' into v_bloqueio from jsonb_array_elements(v_avisos) a where a->>'codigo' = 'veiculo_nao_identificado' limit 1;
  if v_bloqueio is not null then raise exception 'Não dá para aplicar: %', v_bloqueio; end if;

  insert into despesas (data, moto_id, descricao_veiculo, categoria, valor, repassar_locatario, observacoes)
  values ((v_payload->>'data')::date, nullif(v_payload->>'moto_id', '')::uuid, v_payload->>'descricao_veiculo',
          v_payload->>'categoria', (v_payload->>'valor')::numeric, (v_payload->>'repassar_locatario')::boolean, v_payload->>'observacoes')
  returning id into v_reg;
  return jsonb_build_object('registro_id', v_reg, 'resumo', v_vinc.o_resumo, 'moto_id', v_vinc.o_moto);
end $$;

-- ---------- Dispatcher: aplica UM registro do rascunho ----------
create or replace function rpc_historico_aplicar(p_id uuid, p_ajustes jsonb default null) returns jsonb
language plpgsql security definer set search_path = public as $$
declare
  v_r       historico_chat_registros%rowtype;
  v_dados   jsonb;
  v_res     jsonb;
  v_pend_id uuid;
begin
  perform fn_pend_exige_dono();
  select * into v_r from historico_chat_registros where id = p_id for update;
  if not found then raise exception 'Registro do histórico não encontrado.'; end if;
  if v_r.situacao = 'aplicada' then raise exception 'Este registro já foi aplicado.'; end if;
  if v_r.situacao = 'descartada' then raise exception 'Este registro foi descartado: não pode ser aplicado.'; end if;
  if v_r.situacao = 'diverge' and coalesce(p_ajustes, '{}'::jsonb) = '{}'::jsonb then
    raise exception 'Este registro diverge do sistema (%): informe os ajustes com o dado correto antes de aplicar.', coalesce(v_r.detalhe, '');
  end if;
  v_dados := v_r.dados || coalesce(p_ajustes, '{}'::jsonb);

  if v_r.tipo = 'cliente' then
    v_res := fn_hist_aplicar_cliente(v_dados);
  elsif v_r.tipo = 'veiculo' then
    v_res := fn_hist_aplicar_veiculo(v_dados);
  elsif v_r.tipo = 'contrato' then
    v_res := fn_hist_aplicar_contrato(v_dados, v_r.data_ref);
  elsif v_r.tipo = 'pagamento' then
    v_res := fn_hist_aplicar_pagamento(v_dados, v_r.data_ref);
  elsif v_r.tipo = 'despesa' then
    v_res := fn_hist_aplicar_despesa(v_dados, v_r.data_ref);
  else
    raise exception 'Aplicar registros do tipo "%" ainda não é suportado por esta ferramenta.', v_r.tipo;
  end if;

  v_pend_id := fn_pend_registrar_aplicacao(v_r.tipo, v_r.fonte, v_dados, v_res->>'resumo', v_r.trecho,
                 (v_res->>'registro_id')::uuid, v_r.id, (v_res->>'cliente_id')::uuid, (v_res->>'contrato_id')::uuid,
                 (v_res->>'cobranca_id')::uuid, (v_res->>'moto_id')::uuid);
  update historico_chat_registros set situacao = 'aplicada' where id = v_r.id;
  return jsonb_build_object('historico_id', v_r.id, 'pendencia_id', v_pend_id, 'registro_id', v_res->>'registro_id', 'resumo', v_res->>'resumo');
end $$;

-- ---------- Permissões ----------
revoke all on function fn_hist_resolver_cliente(jsonb), fn_hist_resolver_moto(jsonb), fn_hist_resolver_cobranca(uuid, uuid, date, jsonb),
  fn_pend_registrar_aplicacao(text, text, jsonb, text, text, uuid, uuid, uuid, uuid, uuid, uuid),
  fn_hist_aplicar_cliente(jsonb), fn_hist_aplicar_veiculo(jsonb), fn_hist_aplicar_contrato(jsonb, date),
  fn_hist_aplicar_pagamento(jsonb, date), fn_hist_aplicar_despesa(jsonb, date) from public, anon, authenticated;
revoke all on function rpc_historico_aplicar(uuid, jsonb) from public, anon;
grant execute on function rpc_historico_aplicar(uuid, jsonb) to authenticated;

notify pgrst, 'reload schema';
