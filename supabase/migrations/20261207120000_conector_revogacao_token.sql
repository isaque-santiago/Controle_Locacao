-- =====================================================================
-- 20261207120000_conector_revogacao_token.sql
-- Revogação de um token isolado do conector do claude.ai (seção 24 do plano, lacuna 2 da revisão de 03/12/2026).
--
-- O conector é sem estado (Fernet, `src/web/selos_conector.py`): código, token de acesso e de renovação carregam os
-- próprios dados e a validade, sem nada gravado no banco. Por isso só dava para "desligar tudo de uma vez" (trocar
-- `CONECTOR_CHAVE`), nunca revogar uma pessoa só. Esta migration guarda o identificador (`jti`, já gerado por
-- `Conector.selar()`) de cada selo emitido, numa tabela que só as RPCs abaixo tocam:
--
--   * `conector_tokens`: uma linha por selo (código, acesso ou renovação). Não guarda o token em si, só o `jti`
--     (um nonce aleatório sem relação com a cifra) e quem autorizou (`usuario_id`, o `sub` do selo);
--   * `rpc_conector_selar_token` / `rpc_conector_selo_valido` / `rpc_conector_consumir_token`: usadas pelo próprio
--     `Conector` (via o usuário de serviço) a cada selar, abrir e consumir um selo — ver `src/web/rotas/conector.py`;
--   * `rpc_conector_revogar`: só dono; revoga de uma vez todos os selos ainda válidos de um administrador (mesma
--     lógica do "Sair de todos os dispositivos" que já existe para a sessão do app);
--   * `rpc_conector_autorizacoes`: só dono; lista quem tem o conector autorizado hoje, para a tela de Configurações.
--
-- Compatível com a versão anterior do app: só objetos novos. A tabela cresce com o tempo (uma linha por token
-- emitido); não há limpeza automática nesta etapa — linhas vencidas podem ser apagadas manualmente se precisar.
-- =====================================================================

create table if not exists conector_tokens (
  jti         uuid primary key,
  usuario_id  uuid not null,
  tipo        text not null check (tipo in ('codigo', 'acesso', 'renovacao')),
  emitido_em  timestamptz not null default now(),
  expira_em   timestamptz not null,
  usado_em    timestamptz,
  revogado_em timestamptz
);
create index if not exists ix_conector_tokens_usuario on conector_tokens (usuario_id) where revogado_em is null;
create index if not exists ix_conector_tokens_expira on conector_tokens (expira_em);

alter table conector_tokens enable row level security;
revoke all on conector_tokens from anon, authenticated;
-- Sem policy nenhuma: ninguém lê ou grava direto, só as RPCs (security definer) abaixo.

create or replace function fn_conector_exige_servico() returns void
language plpgsql stable security definer set search_path = public as $$
begin
  if not is_servico_conector() then
    raise exception 'Sem permissão para usar o conector.' using errcode = '42501';
  end if;
end $$;

-- ---------- Usadas pelo próprio Conector (usuário de serviço) ----------

create or replace function rpc_conector_selar_token(p_jti uuid, p_usuario_id uuid, p_tipo text, p_expira_em timestamptz) returns void
language plpgsql security definer set search_path = public as $$
begin
  perform fn_conector_exige_servico();
  if p_tipo not in ('codigo', 'acesso', 'renovacao') then
    raise exception 'Tipo de selo desconhecido.';
  end if;
  insert into conector_tokens (jti, usuario_id, tipo, expira_em) values (p_jti, p_usuario_id, p_tipo, p_expira_em);
end $$;

create or replace function rpc_conector_selo_valido(p_jti uuid) returns boolean
language plpgsql stable security definer set search_path = public as $$
begin
  perform fn_conector_exige_servico();
  return exists (select 1 from conector_tokens where jti = p_jti and revogado_em is null and expira_em > now());
end $$;

create or replace function rpc_conector_consumir_token(p_jti uuid) returns boolean
language plpgsql security definer set search_path = public as $$
declare
  v_linhas int;
begin
  perform fn_conector_exige_servico();
  update conector_tokens set usado_em = now()
   where jti = p_jti and usado_em is null and revogado_em is null and expira_em > now();
  get diagnostics v_linhas = row_count;
  return v_linhas = 1;
end $$;

-- ---------- Usadas pela tela do dono (Configurações) ----------

create or replace function rpc_conector_revogar(p_usuario_id uuid) returns void
language plpgsql security definer set search_path = public as $$
begin
  perform fn_pend_exige_dono();
  update conector_tokens set revogado_em = now()
   where usuario_id = p_usuario_id and revogado_em is null and expira_em > now();
end $$;

-- Uma linha por pessoa que autorizou o conector e ainda tem algum selo válido (o de renovação mais recente dela).
create or replace function rpc_conector_autorizacoes() returns jsonb
language plpgsql stable security definer set search_path = public as $$
begin
  perform fn_pend_exige_dono();
  return coalesce((
    select jsonb_agg(jsonb_build_object(
             'usuario_id', t.usuario_id, 'nome', a.nome, 'emitido_em', t.emitido_em, 'expira_em', t.expira_em)
           order by a.nome nulls last, t.usuario_id)
      from (
        select distinct on (usuario_id) usuario_id, emitido_em, expira_em
          from conector_tokens
         where tipo = 'renovacao' and revogado_em is null and expira_em > now()
         order by usuario_id, expira_em desc
      ) t
      left join administradores a on a.user_id = t.usuario_id
  ), '[]'::jsonb);
end $$;

revoke all on function rpc_conector_selar_token(uuid, uuid, text, timestamptz) from public, anon, authenticated;
revoke all on function rpc_conector_selo_valido(uuid) from public, anon, authenticated;
revoke all on function rpc_conector_consumir_token(uuid) from public, anon, authenticated;
grant execute on function rpc_conector_selar_token(uuid, uuid, text, timestamptz) to authenticated;
grant execute on function rpc_conector_selo_valido(uuid) to authenticated;
grant execute on function rpc_conector_consumir_token(uuid) to authenticated;
grant execute on function rpc_conector_revogar(uuid) to authenticated;
grant execute on function rpc_conector_autorizacoes() to authenticated;

notify pgrst, 'reload schema';
