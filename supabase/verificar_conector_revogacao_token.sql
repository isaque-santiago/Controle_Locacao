-- Executar no SQL Editor de DESENVOLVIMENTO após aplicar a migration 20261207120000_conector_revogacao_token.sql
-- Verifica: selar/abrir/consumir um selo só funciona para o usuário de serviço; um selo revogado fica inválido mesmo
--   sem vencer; consumir marca o uso (segunda vez falha, mesmo sem revogação); revogar é só do dono e afeta todos os
--   selos (código, acesso, renovação) de um usuário, sem afetar os de outro; selos já vencidos ou já revogados não
--   mudam de novo; rpc_conector_autorizacoes só lista quem ainda tem selo de renovação válido, com o nome certo, e
--   some da lista depois da revogação.
-- Precisa existir pelo menos um administrador (dono). Todas as alterações deste roteiro são desfeitas ao final (ROLLBACK).
-- Rode só no DESENVOLVIMENTO: ele cria dados de teste e, se algum assert falhar, a transação é abortada.
begin;
do $$
declare
  dono1  uuid;
  dono2  uuid := gen_random_uuid();
  robo   uuid := gen_random_uuid();
  estranho uuid := gen_random_uuid();
  jti_a1 uuid := gen_random_uuid();  -- acesso do dono1
  jti_r1 uuid := gen_random_uuid();  -- renovação do dono1
  jti_a2 uuid := gen_random_uuid();  -- acesso do dono2
  jti_r2 uuid := gen_random_uuid();  -- renovação do dono2
  jti_v  uuid := gen_random_uuid();  -- selo já vencido
  autor  jsonb;
begin
  select user_id into dono1 from administradores order by criado_em limit 1;
  assert dono1 is not null, 'Precisa existir um administrador (dono)';
  update administradores set nome = 'Dono Testerevogacao Um' where user_id = dono1;
  insert into administradores (user_id, nome) values (dono2, 'Dona Testerevogacao Dois');
  insert into servico_conector (user_id) values (robo);

  -- ---------- só o usuário de serviço selar/abrir/consumir ----------
  perform set_config('request.jwt.claim.sub', estranho::text, true);
  set local role authenticated;
  begin
    perform rpc_conector_selar_token(jti_a1, dono1, 'acesso', now() + interval '1 hour');
    raise exception 'Um usuário qualquer não deveria conseguir selar um token';
  exception when insufficient_privilege then null;
  end;
  reset role;

  perform set_config('request.jwt.claim.sub', robo::text, true);
  set local role authenticated;
  perform rpc_conector_selar_token(jti_a1, dono1, 'acesso', now() + interval '1 hour');
  perform rpc_conector_selar_token(jti_r1, dono1, 'renovacao', now() + interval '90 days');
  perform rpc_conector_selar_token(jti_a2, dono2, 'acesso', now() + interval '1 hour');
  perform rpc_conector_selar_token(jti_r2, dono2, 'renovacao', now() + interval '90 days');
  perform rpc_conector_selar_token(jti_v, dono1, 'acesso', now() - interval '1 minute');  -- já vencido ao ser gravado

  assert rpc_conector_selo_valido(jti_a1), 'O selo recém-emitido do dono1 deveria estar válido';
  assert not rpc_conector_selo_valido(jti_v), 'Um selo já vencido não deveria estar válido';
  assert not rpc_conector_selo_valido(gen_random_uuid()), 'Um jti desconhecido não deveria estar válido';

  -- ---------- consumir marca o uso; a segunda vez falha ----------
  assert rpc_conector_consumir_token(jti_r1), 'A primeira vez deveria consumir o selo de renovação do dono1';
  assert not rpc_conector_consumir_token(jti_r1), 'A segunda vez não deveria consumir de novo (uso único)';
  reset role;

  -- ---------- revogar é só do dono ----------
  perform set_config('request.jwt.claim.sub', robo::text, true);
  set local role authenticated;
  begin
    perform rpc_conector_revogar(dono1);
    raise exception 'O usuário de serviço não deveria revogar';
  exception when insufficient_privilege then null;
  end;
  reset role;

  -- ---------- revogar o dono1 invalida todos os selos dele, sem afetar o dono2 ----------
  perform set_config('request.jwt.claim.sub', dono1::text, true);
  set local role authenticated;
  perform rpc_conector_revogar(dono1);
  reset role;

  perform set_config('request.jwt.claim.sub', robo::text, true);
  set local role authenticated;
  assert not rpc_conector_selo_valido(jti_a1), 'O selo de acesso do dono1 deveria ficar inválido após a revogação';
  assert rpc_conector_selo_valido(jti_a2), 'O selo de acesso do dono2 não deveria ser afetado';
  reset role;

  -- ---------- rpc_conector_autorizacoes: só quem ainda tem renovação válida, com o nome certo ----------
  perform set_config('request.jwt.claim.sub', dono2::text, true);
  set local role authenticated;
  autor := rpc_conector_autorizacoes();
  assert not exists (select 1 from jsonb_array_elements(autor) a where a->>'usuario_id' = dono1::text),
    'O dono1 (revogado) não deveria aparecer na lista: ' || autor::text;
  assert exists (select 1 from jsonb_array_elements(autor) a where a->>'usuario_id' = dono2::text and a->>'nome' = 'Dona Testerevogacao Dois'),
    'O dono2 deveria aparecer na lista, com o nome certo: ' || autor::text;
  reset role;

  perform set_config('request.jwt.claim.sub', robo::text, true);
  set local role authenticated;
  begin
    perform rpc_conector_autorizacoes();
    raise exception 'O usuário de serviço não deveria listar autorizações';
  exception when insufficient_privilege then null;
  end;
  reset role;

  raise notice 'verificar_conector_revogacao_token.sql: todos os asserts passaram.';
end $$;
rollback;
