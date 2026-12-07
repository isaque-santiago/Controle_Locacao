-- Executar no SQL Editor de DESENVOLVIMENTO após aplicar a migration 20261207130000_conector_contratos.sql
-- Verifica: rpc_conector_buscar_clientes acha por nome e por CPF parcial (só o usuário de serviço ou o dono);
--   rpc_conector_cadastrar_contrato grava direto um contrato limpo (sem vistoria, sem motos vinculadas), recusa moto
--   não disponível e cliente não ativo (mensagem da própria rpc_criar_contrato), e repetir a chave devolve o mesmo;
--   rpc_pendencia_desfazer (só dono) desfaz um contrato sem pagamento (apaga as cobranças geradas, libera a moto e
--   apaga o contrato) e recusa um contrato que já tem pagamento numa cobrança (chave estrangeira).
-- Precisa existir pelo menos um administrador (dono). Todas as alterações deste roteiro são desfeitas ao final (ROLLBACK).
-- Usa nomes de teste próprios (Otávio/Osana Testecontrato, OTC1A11, OTC2B22) para dados reais não interferirem.
-- Rode só no DESENVOLVIMENTO: ele cria dados de teste e, se algum assert falhar, a transação é abortada.
begin;
do $$
declare
  dono    uuid;
  robo    uuid := gen_random_uuid();
  cli1    uuid;
  cli2    uuid;
  moto1   uuid;
  moto2   uuid;
  r       jsonb;
  r2      jsonb;
  ct1     uuid;
  cob1    uuid;
  st      text;
begin
  select user_id into dono from administradores order by criado_em limit 1;
  assert dono is not null, 'Precisa existir um administrador (dono)';
  assert not exists (select 1 from clientes where nome ilike '%Testecontrato%'), 'Cliente de teste já existe neste banco';
  assert not exists (select 1 from motos where placa in ('OTC1A11', 'OTC2B22')), 'Placa de teste já existe neste banco';

  insert into clientes (nome, cpf) values ('Otávio Testecontrato Lima', '90000000250') returning id into cli1;
  insert into clientes (nome, cpf, status) values ('Osana Testecontrato Souza', '90000000277', 'inativo') returning id into cli2;
  insert into motos (placa, marca, modelo, km_atual, status) values ('OTC1A11', 'Honda', 'Testecontrato 160', 500, 'disponivel') returning id into moto1;
  insert into motos (placa, marca, modelo, km_atual, status) values ('OTC2B22', 'Honda', 'Testecontrato 160', 500, 'manutencao') returning id into moto2;
  insert into servico_conector (user_id) values (robo);

  perform set_config('request.jwt.claim.sub', robo::text, true);
  set local role authenticated;

  -- ---------- buscar_clientes ----------
  r := rpc_conector_buscar_clientes('Testecontrato');
  assert jsonb_array_length(r) = 2, 'buscar_clientes por nome deveria achar os dois: ' || r::text;
  r := rpc_conector_buscar_clientes('0250');
  assert jsonb_array_length(r) = 1 and r->0->>'cliente_id' = cli1::text, 'buscar_clientes por CPF parcial: ' || r::text;
  begin perform rpc_conector_buscar_clientes('a'); raise exception 'Busca curta deveria ser recusada';
  exception when others then if sqlerrm like 'Busca curta deveria%' then raise; end if; assert sqlerrm like 'Informe ao menos%', 'Mensagem: ' || sqlerrm; end;

  -- ---------- cadastrar_contrato: grava direto ----------
  r := rpc_conector_cadastrar_contrato(jsonb_build_object('origem', 'chat_contratos', 'chave_operacao', 'otc-ct-1',
         'dados', jsonb_build_object('cliente_id', cli1, 'moto_id', moto1, 'periodicidade', 'Semanal', 'valor_periodo', '275')));
  assert (r->>'gravado')::boolean and r->>'resumo' like 'Contrato criado: Otávio Testecontrato Lima / OTC1A11 (R$ 275,00 por semanal)',
    'Contrato limpo deveria gravar: ' || r::text;
  ct1 := (r->>'registro_id')::uuid;
  r2 := rpc_conector_cadastrar_contrato(jsonb_build_object('origem', 'chat_contratos', 'chave_operacao', 'otc-ct-1',
          'dados', jsonb_build_object('cliente_id', cli1, 'moto_id', moto1, 'periodicidade', 'semanal', 'valor_periodo', '275')));
  assert (r2->>'repetida')::boolean and (r2->>'registro_id')::uuid = ct1, 'Repetir a chave devolve o mesmo: ' || r2::text;
  reset role;
  assert (select status from contratos where id = ct1) = 'ativo', 'O contrato ficou ativo';
  assert (select status from motos where id = moto1) = 'alugada', 'A moto ficou alugada';
  assert (select count(*) from cobrancas where contrato_id = ct1) > 0, 'Cobranças geradas';
  select id into cob1 from cobrancas where contrato_id = ct1 order by vencimento limit 1;
  assert (select decisao_automatica and status = 'aprovada' and tipo = 'contrato' from pendencias_lancamento where registro_id = ct1),
    'Histórico: decisão automática';

  -- ---------- cadastrar_contrato: recusa (mensagem da própria rpc_criar_contrato) ----------
  perform set_config('request.jwt.claim.sub', robo::text, true);
  set local role authenticated;
  begin perform rpc_conector_cadastrar_contrato(jsonb_build_object('origem', 'chat_contratos', 'chave_operacao', 'otc-ct-2',
          'dados', jsonb_build_object('cliente_id', cli1, 'moto_id', moto2, 'periodicidade', 'semanal', 'valor_periodo', '275')));
    raise exception 'Moto em manutenção deveria ser recusada';
  exception when others then if sqlerrm like 'Moto em manutenção deveria%' then raise; end if;
    assert sqlerrm like '%não está disponível%', 'Mensagem: ' || sqlerrm; end;
  begin perform rpc_conector_cadastrar_contrato(jsonb_build_object('origem', 'chat_contratos', 'chave_operacao', 'otc-ct-3',
          'dados', jsonb_build_object('cliente_id', cli2, 'moto_id', moto1, 'periodicidade', 'semanal', 'valor_periodo', '275')));
    raise exception 'Cliente inativo deveria ser recusado';
  exception when others then if sqlerrm like 'Cliente inativo deveria%' then raise; end if;
    assert sqlerrm like '%não está ativo%', 'Mensagem: ' || sqlerrm; end;
  foreach st in array array['0', '-5', 'abc'] loop
    begin perform rpc_conector_cadastrar_contrato(jsonb_build_object('origem', 'chat_contratos', 'chave_operacao', 'otc-val-' || st,
            'dados', jsonb_build_object('cliente_id', cli1, 'moto_id', moto1, 'periodicidade', 'semanal', 'valor_periodo', st)));
      raise exception 'Valor % deveria ser recusado', st;
    exception when others then if sqlerrm like 'Valor % deveria%' then raise; end if; assert sqlerrm like 'O valor do período%', 'Mensagem: ' || sqlerrm; end;
  end loop;
  reset role;

  -- ---------- desfazer: contrato sem pagamento ----------
  perform set_config('request.jwt.claim.sub', dono::text, true);
  set local role authenticated;
  r := rpc_pendencia_desfazer((select id from pendencias_lancamento where registro_id = ct1), 'Contrato criado por engano');
  assert r->>'status' = 'desfeita', 'Desfeito: ' || r::text;
  reset role;
  assert not exists (select 1 from contratos where id = ct1), 'O contrato foi apagado';
  assert not exists (select 1 from cobrancas where contrato_id = ct1), 'As cobranças foram apagadas';
  assert (select status from motos where id = moto1) = 'disponivel', 'A moto voltou a ficar disponível';

  -- ---------- desfazer: contrato com pagamento numa cobrança não se desfaz ----------
  perform set_config('request.jwt.claim.sub', robo::text, true);
  set local role authenticated;
  r := rpc_conector_cadastrar_contrato(jsonb_build_object('origem', 'chat_contratos', 'chave_operacao', 'otc-ct-pago',
         'dados', jsonb_build_object('cliente_id', cli1, 'moto_id', moto1, 'periodicidade', 'semanal', 'valor_periodo', '275')));
  assert (r->>'gravado')::boolean, 'Segundo contrato deveria gravar: ' || r::text;
  ct1 := (r->>'registro_id')::uuid;
  reset role;
  select id into cob1 from cobrancas where contrato_id = ct1 order by vencimento limit 1;
  insert into pagamentos (cobranca_id, data_pagamento, valor, forma) values (cob1, hoje_br(), 275, 'pix');
  perform set_config('request.jwt.claim.sub', dono::text, true);
  set local role authenticated;
  begin perform rpc_pendencia_desfazer((select id from pendencias_lancamento where registro_id = ct1), 'Quero desfazer');
    raise exception 'Contrato com pagamento deveria ser recusado';
  exception when others then if sqlerrm like 'Contrato com pagamento deveria%' then raise; end if;
    assert sqlerrm like 'Este registro já tem outros dados ligados%', 'Mensagem: ' || sqlerrm; end;
  reset role;
  assert exists (select 1 from contratos where id = ct1), 'O contrato com pagamento não foi apagado';

  raise notice 'verificar_conector_contratos.sql: todos os asserts passaram.';
end $$;
rollback;
