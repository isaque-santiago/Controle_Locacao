-- =====================================================================
-- 20261207130000_conector_contratos.sql
-- Contratos pelo chat do claude.ai (seção 24 do plano, item "contratos e demais entidades").
--
-- Decisão do dono em 07/12/2026: o contrato criado pelo chat segue o mesmo caminho simplificado que
-- `fn_hist_aplicar_contrato` já usa (migration 20261203150000) para aplicar o histórico — sem vistoria de entrada e
-- sem motos vinculadas, só a moto principal. O valor do período **não tem teto** (mesma trava de digitação de
-- R$ 1.000.000,00 do pagamento, decisão de 02/12/2026); o contrato criado pelo chat pode ser **desfeito** pelo
-- dono em 7 dias, como os demais lançamentos automáticos (apaga as cobranças geradas, libera a moto e apaga o
-- contrato; se já houver pagamento numa cobrança, a trava de chave estrangeira recusa com a mesma mensagem
-- genérica que os outros tipos já usam).
--
--   rpc_conector_buscar_clientes(busca)     usuário de serviço ou dono: clientes por nome ou CPF parcial (mesmo
--                                           padrão de rpc_conector_veiculos), para achar o cliente_id;
--   rpc_conector_cadastrar_contrato(payload) grava o contrato direto (cliente e veículo já precisam existir);
--   rpc_pendencia_desfazer(id, motivo)      ganha o ramo 'contrato'.
--
-- Compatível com a versão anterior do app: só um valor novo no `check` de tipo e funções novas ou substituídas.
-- =====================================================================

alter table pendencias_lancamento drop constraint if exists pendencias_lancamento_tipo_check;
alter table pendencias_lancamento add constraint pendencias_lancamento_tipo_check
  check (tipo in ('pagamento', 'despesa', 'cliente', 'veiculo', 'contrato'));

-- ---------- Buscar clientes (mesmo padrão de rpc_conector_veiculos) ----------
create or replace function rpc_conector_buscar_clientes(p_busca text, p_limite int default 10) returns jsonb
language plpgsql stable security definer set search_path = public as $$
declare
  v_busca  text := fn_pend_sem_acento(btrim(coalesce(p_busca, '')));
  v_digitos text := regexp_replace(coalesce(p_busca, ''), '\D', '', 'g');
  v_limite int := least(greatest(coalesce(p_limite, 10), 1), 30);
begin
  perform fn_pend_exige_servico_ou_dono();
  if length(v_busca) < 2 and length(v_digitos) < 4 then
    raise exception 'Informe ao menos 2 letras ou 4 dígitos do CPF para buscar.';
  end if;
  return coalesce((
    select jsonb_agg(jsonb_build_object('cliente_id', id, 'nome', nome, 'cpf_final', right(cpf, 4), 'status', status) order by nome)
      from (select * from clientes
             where (length(v_busca) >= 2 and fn_pend_sem_acento(nome) like '%' || v_busca || '%')
                or (length(v_digitos) >= 4 and cpf like '%' || v_digitos || '%')
             order by nome limit v_limite) c
  ), '[]'::jsonb);
end $$;

-- ---------- Cadastrar contrato ----------
-- dados: {"cliente_id", "moto_id", "data_inicio", "periodicidade", "valor_periodo", "caucao_valor"}
-- Mesmo caminho de fn_hist_aplicar_contrato: chama rpc_criar_contrato sem vistoria e sem motos_vinculadas.
create or replace function rpc_conector_cadastrar_contrato(payload jsonb) returns jsonb
language plpgsql security definer set search_path = public as $$
declare
  c              record;
  d              jsonb := payload->'dados';
  v_cliente      uuid;
  v_moto         uuid;
  v_periodicidade text;
  v_valor        numeric;
  v_caucao       numeric;
  v_data         date;
  v_id           uuid := gen_random_uuid();
  v_payload      jsonb;
  v_resultado    jsonb;
  v_contrato     uuid;
  v_ja           jsonb;
  v_resumo       text;
  v_quem         uuid;
  v_cliente_nome text;
  v_placa        text;
begin
  select * into c from fn_pend_confere_chamada(payload);
  v_ja := fn_pend_ja_gravada(c.o_chave);
  if v_ja is not null then return v_ja; end if;
  v_quem := fn_pend_solicitado_por(payload);
  if d is null or jsonb_typeof(d) <> 'object' then raise exception 'Os dados do contrato precisam ser um objeto.'; end if;

  begin
    v_cliente := nullif(d->>'cliente_id', '')::uuid;
  exception when others then
    raise exception 'O identificador do cliente é inválido.';
  end;
  begin
    v_moto := nullif(d->>'moto_id', '')::uuid;
  exception when others then
    raise exception 'O identificador do veículo é inválido.';
  end;
  if v_cliente is null then raise exception 'Informe o cliente (cliente_id, obtido em buscar_clientes).'; end if;
  if v_moto is null then raise exception 'Informe o veículo (moto_id, obtido em buscar_veiculos).'; end if;

  v_periodicidade := fn_pend_sem_acento(coalesce(d->>'periodicidade', ''));
  if v_periodicidade not in ('semanal', 'quinzenal', 'mensal', 'diaria') then
    raise exception 'A periodicidade precisa ser: semanal, quinzenal, mensal ou diaria.';
  end if;
  begin
    v_valor := (d->>'valor_periodo')::numeric;
  exception when others then
    raise exception 'O valor do período precisa ser um número positivo com até duas casas decimais.';
  end;
  if v_valor is null or v_valor <= 0 or v_valor <> round(v_valor, 2) then
    raise exception 'O valor do período precisa ser um número positivo com até duas casas decimais.';
  end if;
  begin
    v_caucao := coalesce(nullif(d->>'caucao_valor', '')::numeric, 0);
  exception when others then
    raise exception 'O valor da caução precisa ser um número positivo com até duas casas decimais.';
  end;
  if v_caucao < 0 or v_caucao <> round(v_caucao, 2) then
    raise exception 'O valor da caução precisa ser um número positivo com até duas casas decimais.';
  end if;
  begin
    v_data := coalesce(nullif(d->>'data_inicio', '')::date, hoje_br());
  exception when others then
    raise exception 'A data de início precisa estar no formato aaaa-mm-dd.';
  end;

  v_payload := jsonb_build_object('moto_id', v_moto, 'cliente_id', v_cliente, 'data_inicio', to_char(v_data, 'YYYY-MM-DD'),
                                  'periodicidade', v_periodicidade, 'valor_periodo', to_char(v_valor, 'FM999999990.00'),
                                  'caucao_valor', to_char(v_caucao, 'FM999999990.00'));
  v_resultado := rpc_criar_contrato(v_payload);  -- levanta erro em português se o cliente/moto não servir (já tratado como as demais RPCs)
  v_contrato := (v_resultado->>'contrato_id')::uuid;
  select nome into v_cliente_nome from clientes where id = v_cliente;
  select placa into v_placa from motos where id = v_moto;
  v_resumo := 'Contrato criado: ' || coalesce(v_cliente_nome, '?') || ' / ' || coalesce(v_placa, '?')
    || ' (' || fn_pend_moeda(v_valor) || ' por ' || v_periodicidade || ')';
  perform fn_pend_registrar_automatica(v_id, 'contrato', c.o_origem, c.o_chave,
            jsonb_build_object('cliente_id', v_cliente, 'moto_id', v_moto, 'periodicidade', v_periodicidade,
                               'valor_periodo', to_char(v_valor, 'FM999999990.00')),
            v_resumo, c.o_trecho, v_contrato, v_cliente, v_contrato, null, v_moto, v_quem);
  return jsonb_build_object('gravado', true, 'repetida', false, 'pendencia_id', v_id, 'registro_id', v_contrato, 'resumo', v_resumo);
end $$;

-- ---------- Desfazer: ganha o ramo 'contrato' ----------
-- Apaga as cobranças geradas e o contrato, e libera a moto principal. Sem motos_vinculadas (o chat nunca as usa) e sem
-- vistoria (não foi criada): nada mais está ligado ao contrato, exceto se já houver pagamento numa cobrança, caso em
-- que o apagar de `cobrancas` colide com a chave estrangeira e cai na mesma mensagem genérica dos outros tipos.
create or replace function rpc_pendencia_desfazer(p_id uuid, p_motivo text) returns jsonb
language plpgsql security definer set search_path = public as $$
declare
  v_p      pendencias_lancamento%rowtype;
  v_motivo text := nullif(btrim(coalesce(p_motivo, '')), '');
  v_apagou int;
  v_moto   uuid;
begin
  perform fn_pend_exige_dono();
  if v_motivo is null then raise exception 'Informe o motivo para desfazer.'; end if;
  if length(v_motivo) > 300 then raise exception 'O motivo passa de 300 caracteres.'; end if;
  select * into v_p from pendencias_lancamento where id = p_id for update;
  if not found then raise exception 'Lançamento não encontrado.'; end if;
  if v_p.status = 'desfeita' then raise exception 'Este lançamento já foi desfeito.'; end if;
  if v_p.status <> 'aprovada' or not v_p.decisao_automatica then
    raise exception 'Só dá para desfazer lançamentos gravados direto pelo chat.';
  end if;
  if v_p.decidido_em < now() - interval '7 days' then
    raise exception 'Passaram mais de 7 dias: corrija pelo app.';
  end if;

  begin
    if v_p.tipo = 'pagamento' then
      delete from pagamentos where id = v_p.registro_id;
      get diagnostics v_apagou = row_count;
    elsif v_p.tipo = 'despesa' then
      delete from despesas where id = v_p.registro_id;
      get diagnostics v_apagou = row_count;
    elsif v_p.tipo = 'cliente' then
      delete from clientes where id = v_p.registro_id;
      get diagnostics v_apagou = row_count;
    elsif v_p.tipo = 'veiculo' then
      delete from motos where id = v_p.registro_id;
      get diagnostics v_apagou = row_count;
    else  -- contrato: apaga as cobrancas geradas e o contrato, e libera a moto principal
      select moto_id into v_moto from contratos where id = v_p.registro_id;
      delete from cobrancas where contrato_id = v_p.registro_id;
      delete from contratos where id = v_p.registro_id;
      get diagnostics v_apagou = row_count;
      if v_moto is not null then
        update motos set status = 'disponivel' where id = v_moto and status = 'alugada';
      end if;
    end if;
  exception when foreign_key_violation then
    raise exception 'Este registro já tem outros dados ligados (contrato, cobrança, manutenção...): corrija pelo app.';
  end;
  if v_apagou = 0 then raise exception 'O registro já não existe: ele foi apagado ou alterado pelo app.'; end if;

  update pendencias_lancamento
     set status = 'desfeita', desfeita_em = now(), desfeita_por = auth.uid(), motivo_desfazer = v_motivo
   where id = p_id;
  return jsonb_build_object('id', p_id, 'status', 'desfeita');
end $$;

-- ---------- Permissões ----------
revoke all on function rpc_conector_buscar_clientes(text, int) from public, anon;
revoke all on function rpc_conector_cadastrar_contrato(jsonb) from public, anon;
grant execute on function rpc_conector_buscar_clientes(text, int) to authenticated;
grant execute on function rpc_conector_cadastrar_contrato(jsonb) to authenticated;

notify pgrst, 'reload schema';
