-- Executar no SQL Editor de DESENVOLVIMENTO após aplicar a migration
--   20261207150000_convites_administrador.sql
-- Verifica: gerar convite (só administrador), listar, cancelar, impedir papel inválido, atualizar
--   nome/papel de um administrador, impedir remover o último administrador e remover um segundo.
-- Todas as alterações deste roteiro são desfeitas ao final (ROLLBACK).
begin;
do $$
declare
  dono     uuid;
  outro    uuid := gen_random_uuid();
  fora     uuid := gen_random_uuid();
  v_convite jsonb;
  v_lista   jsonb;
begin
  select user_id into dono from administradores order by criado_em limit 1;
  assert dono is not null, 'Deveria existir ao menos um administrador';
  insert into administradores (user_id, nome, papel) values (outro, 'Segundo Administrador', 'financeiro');

  -- gerar convite, como administrador
  perform set_config('request.jwt.claim.sub', dono::text, true);
  set local role authenticated;
  v_convite := rpc_convite_administrador_gerar(jsonb_build_object('codigo', 'TEST-CODE', 'papel', 'financeiro'));
  assert v_convite->>'codigo' = 'TEST-CODE', 'O código gerado deveria voltar na resposta';
  assert v_convite->>'papel' = 'financeiro', 'O papel do convite deveria ser financeiro';

  v_lista := rpc_convite_administrador_listar();
  assert jsonb_array_length(v_lista) >= 1, 'A listagem deveria trazer o convite gerado';

  -- papel inválido é recusado
  begin
    perform rpc_convite_administrador_gerar(jsonb_build_object('codigo', 'OUTRO-COD', 'papel', 'gerente'));
    raise exception 'Deveria ter recusado papel inválido';
  exception when others then
    if sqlerrm like 'Deveria ter recusado%' then raise; end if;
  end;

  -- cancela o convite gerado
  perform rpc_convite_administrador_cancelar(jsonb_build_object(
    'id', (select id from convites_administrador where codigo = 'TEST-CODE')
  ));
  assert (select cancelado_em from convites_administrador where codigo = 'TEST-CODE') is not null,
    'O convite deveria estar cancelado';

  -- cancelar de novo falha (já cancelado)
  begin
    perform rpc_convite_administrador_cancelar(jsonb_build_object(
      'id', (select id from convites_administrador where codigo = 'TEST-CODE')
    ));
    raise exception 'Deveria ter recusado cancelar de novo';
  exception when others then
    if sqlerrm like 'Deveria ter recusado%' then raise; end if;
  end;

  -- atualizar nome/papel do segundo administrador
  perform rpc_administrador_atualizar(jsonb_build_object('user_id', outro, 'nome', 'Fulano Financeiro', 'papel', 'dono'));
  assert (select papel from administradores where user_id = outro) = 'dono', 'O papel deveria ter mudado para dono';

  reset role;

  -- quem não é administrador não gera convite nem lista nada
  perform set_config('request.jwt.claim.sub', fora::text, true);
  set local role authenticated;
  begin
    perform rpc_convite_administrador_gerar(jsonb_build_object('codigo', 'NAO-VALE', 'papel', 'dono'));
    raise exception 'Deveria ter negado acesso a quem não é administrador';
  exception when others then
    if sqlerrm like 'Deveria ter negado%' then raise; end if;
  end;
  reset role;

  perform set_config('request.jwt.claim.sub', dono::text, true);
  set local role authenticated;

  -- não remove o último (ainda há dois: dono e outro)
  perform rpc_administrador_remover(jsonb_build_object('user_id', outro));
  assert not exists (select 1 from administradores where user_id = outro), 'O segundo administrador deveria ter sido removido';

  -- agora só sobra o dono: remover deveria falhar
  begin
    perform rpc_administrador_remover(jsonb_build_object('user_id', dono));
    raise exception 'Deveria ter recusado remover o último administrador';
  exception when others then
    if sqlerrm like 'Deveria ter recusado%' then raise; end if;
  end;
  reset role;

  raise notice 'Verificação dos convites de administrador: OK';
end $$;
rollback;
