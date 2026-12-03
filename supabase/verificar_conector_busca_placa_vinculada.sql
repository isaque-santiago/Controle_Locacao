-- Executar no SQL Editor de DESENVOLVIMENTO após aplicar a migration 20261203120000_conector_busca_placa_vinculada.sql
-- Verifica: a busca de cobranças em aberto do conector (rpc_conector_cobrancas_abertas) acha a cobrança pela placa de uma
--   moto VINCULADA ao contrato (contrato_motos), não só pela principal; a placa devolvida nesse caso é a da moto vinculada
--   encontrada; busca por nome ou CPF continua devolvendo a placa da moto principal; placa de outro contrato não acha nada.
-- Precisa existir pelo menos um administrador (dono). Todas as alterações deste roteiro são desfeitas ao final (ROLLBACK).
-- Usa nomes de teste próprios (Vicente Testevinculo, VIN1A11/VIN2B22) para dados reais não interferirem.
-- Rode só no DESENVOLVIMENTO: ele cria dados de teste e, se algum assert falhar, a transação é abortada.
begin;
do $$
declare
  robo       uuid := gen_random_uuid();
  cli1       uuid;
  moto_prin  uuid;
  moto_vinc  uuid;
  ct1        uuid;
  cob_a      uuid;
  r          jsonb;
begin
  assert not exists (select 1 from clientes where nome = 'Vicente Testevinculo'), 'Cliente de teste já existe neste banco';
  assert not exists (select 1 from motos where placa in ('VIN1A11', 'VIN2B22')), 'Placa de teste já existe neste banco';

  insert into clientes (nome, cpf) values ('Vicente Testevinculo', '90000000152') returning id into cli1;
  insert into motos (placa, marca, modelo, km_atual) values ('VIN1A11', 'Honda', 'Testevinculo 160', 100) returning id into moto_prin;
  insert into motos (placa, marca, modelo, km_atual) values ('VIN2B22', 'Yamaha', 'Testevinculo Fazer', 200) returning id into moto_vinc;
  insert into contratos (moto_id, cliente_id, data_inicio, periodicidade, valor_periodo, km_inicial)
    values (moto_prin, cli1, hoje_br() - 5, 'semanal', 275, 100) returning id into ct1;
  insert into contrato_motos (contrato_id, moto_id) values (ct1, moto_vinc);
  insert into cobrancas (contrato_id, tipo, vencimento, valor, descricao) values (ct1, 'outros', hoje_br(), 275, 'A') returning id into cob_a;
  insert into servico_conector (user_id) values (robo);

  perform set_config('request.jwt.claim.sub', robo::text, true);
  set local role authenticated;

  -- ---------- placa da moto VINCULADA acha a cobrança, com a placa vinculada no resultado ----------
  r := rpc_conector_cobrancas_abertas('VIN2B22');
  assert jsonb_array_length(r) = 1, 'Placa vinculada deveria achar 1 cobrança: ' || r::text;
  assert r->0->>'cobranca_id' = cob_a::text, 'Cobrança errada pela placa vinculada: ' || r::text;
  assert r->0->>'placa' = 'VIN2B22', 'Deveria devolver a placa vinculada encontrada: ' || r::text;

  -- ---------- placa da moto PRINCIPAL continua achando, com a placa principal no resultado ----------
  r := rpc_conector_cobrancas_abertas('VIN1A11');
  assert jsonb_array_length(r) = 1, 'Placa principal deveria achar 1 cobrança: ' || r::text;
  assert r->0->>'placa' = 'VIN1A11', 'Deveria devolver a placa principal: ' || r::text;

  -- ---------- busca por nome continua devolvendo a placa da moto principal ----------
  r := rpc_conector_cobrancas_abertas('Vicente Testevinculo');
  assert jsonb_array_length(r) = 1, 'Busca por nome deveria achar 1 cobrança: ' || r::text;
  assert r->0->>'placa' = 'VIN1A11', 'Busca por nome deveria mostrar a placa principal: ' || r::text;

  -- ---------- busca por CPF parcial continua devolvendo a placa da moto principal ----------
  r := rpc_conector_cobrancas_abertas('0000152');
  assert jsonb_array_length(r) = 1, 'Busca por CPF deveria achar 1 cobrança: ' || r::text;
  assert r->0->>'placa' = 'VIN1A11', 'Busca por CPF deveria mostrar a placa principal: ' || r::text;

  -- ---------- placa de outro contrato não acha nada ----------
  r := rpc_conector_cobrancas_abertas('ZZZ9Z99');
  assert jsonb_array_length(r) = 0, 'Placa inexistente não deveria achar nada: ' || r::text;

  reset role;
  raise notice 'verificar_conector_busca_placa_vinculada.sql: todos os asserts passaram.';
end $$;
rollback;
