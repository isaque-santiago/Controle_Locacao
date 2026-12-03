-- Executar no SQL Editor de DESENVOLVIMENTO após aplicar a migration 20261203130000_conector_atrasados.sql
-- Verifica: rpc_conector_atrasados lista só cobranças vencidas (status 'aberta', vencimento < hoje) e com saldo, com os
--   encargos (multa + adicional diário, mesma regra de src/domain/encargos.py) somados ao saldo; sem busca lista todos;
--   com busca filtra por nome, CPF parcial ou placa (principal ou vinculada); cobrança sem atraso, paga, cancelada ou de
--   tipo sem encargos (ex. caução) não aparece ou aparece sem encargos; só o usuário de serviço e o dono chamam a RPC.
-- Precisa existir pelo menos um administrador (dono). Todas as alterações deste roteiro são desfeitas ao final (ROLLBACK).
-- Usa nomes de teste próprios (Edite/Edmar Testeatraso, ATR1A11/ATR2B22) para dados reais não interferirem.
-- Rode só no DESENVOLVIMENTO: ele cria dados de teste e, se algum assert falhar, a transação é abortada.
begin;
do $$
declare
  robo       uuid := gen_random_uuid();
  estranho   uuid := gen_random_uuid();
  cli1       uuid;
  cli2       uuid;
  moto1      uuid;
  moto2      uuid;
  moto_vinc  uuid;
  ct1        uuid;
  ct2        uuid;
  cob_atrasada  uuid;
  cob_em_dia    uuid;
  cob_paga      uuid;
  cob_caucao    uuid;
  cob_vinculada uuid;
  v_multa    numeric;
  v_diario   numeric;
  r          jsonb;
begin
  select multa_atraso_valor, encargo_diario_valor into v_multa, v_diario from configuracoes where id = 1;

  assert not exists (select 1 from clientes where nome like 'Edite Testeatraso%' or nome like 'Edmar Testeatraso%'),
    'Cliente de teste já existe neste banco';
  assert not exists (select 1 from motos where placa in ('ATR1A11', 'ATR2B22', 'ATR3C33')), 'Placa de teste já existe neste banco';

  insert into clientes (nome, cpf) values ('Edite Testeatraso Souza', '90000000233') returning id into cli1;
  insert into clientes (nome, cpf) values ('Edmar Testeatraso Lima', '90000000314') returning id into cli2;
  insert into motos (placa, marca, modelo, km_atual) values ('ATR1A11', 'Honda', 'Testeatraso 160', 100) returning id into moto1;
  insert into motos (placa, marca, modelo, km_atual) values ('ATR2B22', 'Yamaha', 'Testeatraso Fazer', 100) returning id into moto2;
  insert into motos (placa, marca, modelo, km_atual) values ('ATR3C33', 'Honda', 'Testeatraso Vinculada', 100) returning id into moto_vinc;
  insert into contratos (moto_id, cliente_id, data_inicio, periodicidade, valor_periodo, km_inicial)
    values (moto1, cli1, hoje_br() - 10, 'semanal', 275, 100) returning id into ct1;
  insert into contratos (moto_id, cliente_id, data_inicio, periodicidade, valor_periodo, km_inicial)
    values (moto2, cli2, hoje_br() - 10, 'semanal', 275, 100) returning id into ct2;
  insert into contrato_motos (contrato_id, moto_id) values (ct1, moto_vinc);

  -- cobrança atrasada 3 dias (cliente 1, moto principal)
  insert into cobrancas (contrato_id, tipo, vencimento, valor, descricao)
    values (ct1, 'locacao', hoje_br() - 3, 275, 'Atrasada') returning id into cob_atrasada;
  -- cobrança ainda não vencida (não deve aparecer)
  insert into cobrancas (contrato_id, tipo, vencimento, valor, descricao)
    values (ct1, 'locacao', hoje_br() + 3, 275, 'Em dia') returning id into cob_em_dia;
  -- cobrança vencida mas já paga (não deve aparecer)
  insert into cobrancas (contrato_id, tipo, vencimento, valor, descricao)
    values (ct1, 'locacao', hoje_br() - 5, 275, 'Paga') returning id into cob_paga;
  insert into pagamentos (cobranca_id, data_pagamento, valor, forma) values (cob_paga, hoje_br(), 275, 'pix');
  -- caução vencida (tipo sem encargos): aparece, mas com encargos zero
  insert into cobrancas (contrato_id, tipo, vencimento, valor, descricao)
    values (ct1, 'caucao', hoje_br() - 4, 500, 'Caução vencida') returning id into cob_caucao;
  -- cobrança do cliente 2, atrasada 1 dia, achada pela placa VINCULADA ao contrato 1 (não ao próprio contrato)
  insert into cobrancas (contrato_id, tipo, vencimento, valor, descricao)
    values (ct2, 'locacao', hoje_br() - 1, 275, 'Atrasada cliente 2') returning id into cob_vinculada;

  insert into servico_conector (user_id) values (robo);

  -- ---------- quem não é dono nem robô não chama ----------
  perform set_config('request.jwt.claim.sub', estranho::text, true);
  set local role authenticated;
  begin perform rpc_conector_atrasados(); raise exception 'Estranho não deveria listar atrasados';
  exception when insufficient_privilege then null; end;
  reset role;

  perform set_config('request.jwt.claim.sub', robo::text, true);
  set local role authenticated;

  -- ---------- sem busca: lista as 3 cobranças em atraso (atrasada, caução vencida, cliente 2), não a em dia nem a paga ----------
  r := rpc_conector_atrasados();
  assert jsonb_array_length(r) = 3, 'Deveria listar 3 cobranças em atraso (sem busca): ' || r::text;
  assert not exists (select 1 from jsonb_array_elements(r) e where e->>'cobranca_id' in (cob_em_dia::text, cob_paga::text)),
    'Cobrança em dia ou paga não deveria aparecer: ' || r::text;

  -- ---------- cobrança de locação: 3 dias de atraso, multa + 3x adicional diário, somados ao saldo ----------
  select e into r from jsonb_array_elements(rpc_conector_atrasados('Edite Testeatraso')) e where e->>'cobranca_id' = cob_atrasada::text;
  assert r is not null, 'Não achou a cobrança atrasada por nome: ' || cob_atrasada::text;
  assert (r->>'dias_atraso')::int = 3, 'Dias de atraso errados: ' || r::text;
  assert (r->>'encargos')::numeric = v_multa + v_diario * 3, 'Encargos errados: ' || r::text;
  assert (r->>'total')::numeric = 275 + v_multa + v_diario * 3, 'Total com encargos errado: ' || r::text;

  -- ---------- caução vencida: aparece, mas sem encargos (só a regra de locação os tem) ----------
  select e into r from jsonb_array_elements(rpc_conector_atrasados()) e where e->>'cobranca_id' = cob_caucao::text;
  assert r is not null, 'Caução vencida deveria aparecer: ' || cob_caucao::text;
  assert (r->>'encargos')::numeric = 0, 'Caução não deveria ter encargos: ' || r::text;

  -- ---------- busca por placa VINCULADA ao contrato 1 acha a cobrança do cliente 1, não a do cliente 2 ----------
  r := rpc_conector_atrasados('ATR3C33');
  assert jsonb_array_length(r) = 1 and r->0->>'cobranca_id' = cob_atrasada::text,
    'Placa vinculada deveria achar a cobrança do contrato 1: ' || r::text;

  -- ---------- busca por CPF parcial do cliente 2 acha só a cobrança dele ----------
  r := rpc_conector_atrasados('0000314');
  assert jsonb_array_length(r) = 1 and r->0->>'cobranca_id' = cob_vinculada::text,
    'CPF parcial deveria achar só a cobrança do cliente 2: ' || r::text;

  reset role;
  raise notice 'verificar_conector_atrasados.sql: todos os asserts passaram.';
end $$;
rollback;
