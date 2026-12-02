-- =====================================================================
-- 20261202120000_pagamento_sem_teto.sql
-- Pagamento sem teto de gravação direta no conector (decisão do dono em 02/12/2026; seção 24.7b do plano).
--
--   * `rpc_conector_registrar_pagamento` não recusa mais por valor: sai a conferência de R$ 10.000,00 («acima_do_teto»).
--     O que decide a gravação continua sendo a proposta estar LIMPA (cobrança identificada, valor igual ao saldo, sem
--     duplicidade e sem data futura) — nada disso muda;
--   * `fn_pend_normalizar` passa a aceitar pagamento (e encargos) de até R$ 1.000.000,00, no lugar de R$ 20.000,00. Esse valor
--     não é alçada: é só a trava contra erro de digitação grosseiro (R$ 275,00 virar R$ 2.750.000,00).
--
-- A DESPESA não muda: segue com teto de R$ 5.000,00 na RPC e limite de R$ 50.000,00 na normalização.
-- Substitui funções das migrations 20261124120000_pendencias_lancamento.sql e 20261124130000_escrita_direta_conector.sql
-- (create or replace, que preserva as permissões; os grants são repetidos no fim por garantia).
-- Roteiro de conferência: supabase/verificar_escrita_direta.sql (só em dev, termina em ROLLBACK).
-- =====================================================================

-- Normaliza e valida a proposta (mesmas regras de src/domain/pendencias.py). Levanta mensagens em português.
create or replace function fn_pend_normalizar(p_tipo text, p_dados jsonb) returns jsonb
language plpgsql stable security definer set search_path = public as $$
declare
  v_valor    numeric;
  v_multa    numeric := 0;
  v_data     date;
  v_forma    text;
  v_cat      text;
  v_obs      text;
  v_desc     text;
  v_id       uuid;
  v_moto     uuid;
begin
  if p_dados is null or jsonb_typeof(p_dados) <> 'object' then
    raise exception 'A proposta precisa ser um objeto.';
  end if;

  begin
    v_valor := (p_dados->>'valor')::numeric;
  exception when others then
    raise exception 'O valor precisa ser um número positivo com até duas casas decimais.';
  end;
  if v_valor is null or v_valor <= 0 or v_valor <> round(v_valor, 2) then
    raise exception 'O valor precisa ser um número positivo com até duas casas decimais.';
  end if;

  if p_tipo = 'pagamento' then
    -- Trava contra erro de digitação, não alçada: o pagamento não tem mais teto (02/12/2026).
    if v_valor > 1000000 then raise exception 'O valor passa do limite de R$ 1.000.000,00 para uma proposta do chat.'; end if;
    begin
      v_data := coalesce(nullif(p_dados->>'data_pagamento', '')::date, hoje_br());
    exception when others then
      raise exception 'A data do pagamento precisa estar no formato aaaa-mm-dd.';
    end;
    if v_data > hoje_br() + 1 then raise exception 'A data do pagamento não pode estar no futuro.'; end if;
    v_forma := fn_pend_sem_acento(btrim(coalesce(nullif(p_dados->>'forma', ''), 'pix')));
    if v_forma not in ('pix', 'dinheiro', 'cartao', 'transferencia', 'outro') then
      raise exception 'A forma de pagamento precisa ser: pix, dinheiro, cartao, transferencia ou outro.';
    end if;
    begin
      v_multa := coalesce(nullif(p_dados->>'multa_juros', '')::numeric, 0);
    exception when others then
      raise exception 'O valor dos encargos precisa ser um número positivo com até duas casas decimais.';
    end;
    if v_multa < 0 or v_multa > 1000000 or v_multa <> round(v_multa, 2) then
      raise exception 'O valor dos encargos precisa ser um número positivo com até duas casas decimais.';
    end if;
    v_obs := nullif(btrim(regexp_replace(coalesce(p_dados->>'observacoes', ''), '\s+', ' ', 'g')), '');
    if length(coalesce(v_obs, '')) > 500 then raise exception 'O campo observações passa de 500 caracteres.'; end if;
    begin
      v_id := nullif(p_dados->>'cobranca_id', '')::uuid;
    exception when others then
      raise exception 'O identificador de cobrança é inválido.';
    end;
    return jsonb_build_object(
      'cobranca_id', v_id, 'valor', to_char(v_valor, 'FM999999990.00'), 'multa_juros', to_char(v_multa, 'FM999999990.00'),
      'data_pagamento', v_data, 'forma', v_forma, 'observacoes', v_obs);

  elsif p_tipo = 'despesa' then
    if v_valor > 50000 then raise exception 'O valor passa do limite de R$ 50.000,00 para uma proposta do chat.'; end if;
    begin
      v_data := coalesce(nullif(p_dados->>'data', '')::date, hoje_br());
    exception when others then
      raise exception 'A data da despesa precisa estar no formato aaaa-mm-dd.';
    end;
    if v_data > hoje_br() + 1 then raise exception 'A data da despesa não pode estar no futuro.'; end if;
    v_cat := replace(fn_pend_sem_acento(btrim(coalesce(nullif(p_dados->>'categoria', ''), 'outros'))), ' ', '_');
    if v_cat not in ('manutencao', 'documentacao', 'seguro_rastreador', 'multas', 'combustivel', 'outros') then
      raise exception 'A categoria precisa ser: manutencao, documentacao, seguro_rastreador, multas, combustivel ou outros.';
    end if;
    v_obs := nullif(btrim(regexp_replace(coalesce(p_dados->>'observacoes', ''), '\s+', ' ', 'g')), '');
    if v_obs is null then raise exception 'Descreva a despesa.'; end if;
    if length(v_obs) > 500 then raise exception 'O campo descrição passa de 500 caracteres.'; end if;
    v_desc := nullif(btrim(regexp_replace(coalesce(p_dados->>'descricao_veiculo', ''), '\s+', ' ', 'g')), '');
    if length(coalesce(v_desc, '')) > 120 then raise exception 'O campo veículo passa de 120 caracteres.'; end if;
    begin
      v_moto := nullif(p_dados->>'moto_id', '')::uuid;
    exception when others then
      raise exception 'O identificador de veículo é inválido.';
    end;
    return jsonb_build_object(
      'moto_id', v_moto, 'descricao_veiculo', v_desc, 'valor', to_char(v_valor, 'FM999999990.00'), 'data', v_data,
      'categoria', v_cat, 'repassar_locatario', coalesce((p_dados->>'repassar_locatario')::boolean, false), 'observacoes', v_obs);
  end if;

  raise exception 'Tipo de pendência desconhecido.';
end $$;

-- ---------- Pagamento (sem teto de valor) ----------
-- payload: {"origem": "chat_financeiro", "chave_operacao": text, "trecho_origem": text,
--           "dados": {"cobranca_id", "valor", "data_pagamento", "forma", "multa_juros", "observacoes"}}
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
begin
  select * into c from fn_pend_confere_chamada(payload);
  v_ja := fn_pend_ja_gravada(c.o_chave);
  if v_ja is not null then return v_ja; end if;

  v_dados := fn_pend_normalizar('pagamento', payload->'dados');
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
                                       v_vinc.o_cliente, v_vinc.o_contrato, v_vinc.o_cobranca, v_vinc.o_moto);
  return jsonb_build_object('gravado', true, 'repetida', false, 'pendencia_id', v_id, 'registro_id', v_reg, 'resumo', v_vinc.o_resumo);
end $$;

-- ---------- Permissões (repetidas: `create or replace` já as preserva) ----------
revoke all on function fn_pend_normalizar(text, jsonb) from public, anon, authenticated;
revoke all on function rpc_conector_registrar_pagamento(jsonb) from public, anon;
grant execute on function rpc_conector_registrar_pagamento(jsonb) to authenticated;

notify pgrst, 'reload schema';
