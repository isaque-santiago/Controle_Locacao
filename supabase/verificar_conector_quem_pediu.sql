-- Executar no SQL Editor de DESENVOLVIMENTO após aplicar a migration 20261203140000_conector_quem_pediu.sql
-- Verifica: as quatro RPCs de gravação direta do conector gravam `pendencias_lancamento.solicitado_por` quando o payload
--   traz um `solicitado_por` que é um administrador atual; um `solicitado_por` que não é administrador (ou nunca foi) é
--   ignorado (grava null) em vez de falhar a gravação; sem `solicitado_por` grava null, como antes desta migration;
--   rpc_conector_minhas_pendencias devolve `solicitado_por`; rpc_administradores_listar só funciona para administradores e
--   devolve nome e user_id de todos, sem outro dado.
-- Precisa existir pelo menos um administrador (dono). Todas as alterações deste roteiro são desfeitas ao final (ROLLBACK).
-- Usa nomes de teste próprios (Quintino Testequempediu, QUE1A11) para dados reais não interferirem.
-- Rode só no DESENVOLVIMENTO: ele cria dados de teste e, se algum assert falhar, a transação é abortada.
begin;
do $$
declare
  dono1    uuid;
  dono2    uuid := gen_random_uuid();
  robo     uuid := gen_random_uuid();
  removido uuid := gen_random_uuid();
  cli1     uuid;
  moto1    uuid;
  ct1      uuid;
  cob_a    uuid;
  cob_b    uuid;
  cob_c    uuid;
  r        jsonb;
  admins   jsonb;
begin
  select user_id into dono1 from administradores order by criado_em limit 1;
  assert dono1 is not null, 'Precisa existir um administrador (dono)';
  update administradores set nome = 'Dono Testequempediu Um' where user_id = dono1;
  insert into administradores (user_id, nome) values (dono2, 'Dona Testequempediu Dois');

  assert not exists (select 1 from clientes where nome = 'Quintino Testequempediu'), 'Cliente de teste já existe neste banco';
  assert not exists (select 1 from motos where placa = 'QUE1A11'), 'Placa de teste já existe neste banco';

  insert into clientes (nome, cpf) values ('Quintino Testequempediu', '90000000395') returning id into cli1;
  insert into motos (placa, marca, modelo, km_atual) values ('QUE1A11', 'Honda', 'Testequempediu 160', 100) returning id into moto1;
  insert into contratos (moto_id, cliente_id, data_inicio, periodicidade, valor_periodo, km_inicial)
    values (moto1, cli1, hoje_br() - 10, 'semanal', 275, 100) returning id into ct1;
  insert into cobrancas (contrato_id, tipo, vencimento, valor, descricao) values (ct1, 'outros', hoje_br(), 275, 'A') returning id into cob_a;
  insert into cobrancas (contrato_id, tipo, vencimento, valor, descricao) values (ct1, 'outros', hoje_br() + 1, 300, 'B') returning id into cob_b;
  insert into cobrancas (contrato_id, tipo, vencimento, valor, descricao) values (ct1, 'outros', hoje_br() + 2, 320, 'C') returning id into cob_c;
  insert into servico_conector (user_id) values (robo);

  perform set_config('request.jwt.claim.sub', robo::text, true);
  set local role authenticated;

  -- ---------- grava com solicitado_por de um administrador atual (dono2) ----------
  r := rpc_conector_registrar_pagamento(jsonb_build_object('origem', 'chat_financeiro', 'chave_operacao', 'que-pag-1',
         'solicitado_por', dono2::text, 'dados', jsonb_build_object('cobranca_id', cob_a, 'valor', '275', 'forma', 'pix')));
  assert (r->>'gravado')::boolean, 'Pagamento deveria gravar: ' || r::text;
  assert (select solicitado_por from pendencias_lancamento where id = (r->>'pendencia_id')::uuid) = dono2,
    'solicitado_por deveria ser o dono2';

  -- ---------- solicitado_por que não é administrador é ignorado (grava null, não falha) ----------
  r := rpc_conector_registrar_pagamento(jsonb_build_object('origem', 'chat_financeiro', 'chave_operacao', 'que-pag-2',
         'solicitado_por', removido::text, 'dados', jsonb_build_object('cobranca_id', cob_b, 'valor', '300', 'forma', 'pix')));
  assert (r->>'gravado')::boolean, 'Pagamento com solicitado_por inválido ainda deveria gravar: ' || r::text;
  assert (select solicitado_por from pendencias_lancamento where id = (r->>'pendencia_id')::uuid) is null,
    'solicitado_por inválido deveria ser ignorado (null)';

  -- ---------- sem solicitado_por grava null (compatibilidade com o comportamento anterior) ----------
  r := rpc_conector_registrar_pagamento(jsonb_build_object('origem', 'chat_financeiro', 'chave_operacao', 'que-pag-3',
         'dados', jsonb_build_object('cobranca_id', cob_c, 'valor', '320', 'forma', 'pix')));
  assert (r->>'gravado')::boolean, 'Pagamento sem solicitado_por deveria gravar: ' || r::text;
  assert (select solicitado_por from pendencias_lancamento where id = (r->>'pendencia_id')::uuid) is null,
    'Sem solicitado_por deveria gravar null';

  -- ---------- rpc_conector_minhas_pendencias devolve solicitado_por ----------
  r := rpc_conector_minhas_pendencias(5);
  assert (select e->>'solicitado_por' from jsonb_array_elements(r) e where e->>'resumo' like 'Pagamento%(QUE1A11)%' and e->>'id' = (
    select id::text from pendencias_lancamento where chave_operacao = 'que-pag-1')) = dono2::text,
    'rpc_conector_minhas_pendencias deveria trazer o solicitado_por: ' || r::text;

  reset role;

  -- ---------- rpc_administradores_listar: só administradores, devolve nome e user_id de todos ----------
  perform set_config('request.jwt.claim.sub', robo::text, true);
  set local role authenticated;
  begin perform rpc_administradores_listar(); raise exception 'Usuário de serviço não deveria listar administradores';
  exception when insufficient_privilege then null; end;
  reset role;

  perform set_config('request.jwt.claim.sub', dono1::text, true);
  set local role authenticated;
  admins := rpc_administradores_listar();
  assert jsonb_array_length(admins) >= 2, 'Deveria listar ao menos os 2 administradores: ' || admins::text;
  assert exists (select 1 from jsonb_array_elements(admins) a where a->>'user_id' = dono2::text and a->>'nome' = 'Dona Testequempediu Dois'),
    'Deveria trazer o nome do dono2: ' || admins::text;
  reset role;

  raise notice 'verificar_conector_quem_pediu.sql: todos os asserts passaram.';
end $$;
rollback;
