-- =====================================================================
-- 20261207150000_convites_administrador.sql
-- Tela de gestão de usuários do sistema (Dono e Financeiro): convite por código de uso único
-- (expira em 48 horas) e lista de administradores com edição/remoção. Até aqui `administradores`
-- só podia ser alterada pelo SQL Editor (README, "Administradores").
--
--   * `administradores.papel`: só um rótulo de exibição ("dono" ou "financeiro") — quem está na
--     tabela, com qualquer papel, continua com o mesmo acesso (`is_dono()` não muda: decisão do
--     dono foi dar ao Financeiro o mesmo acesso do Dono, só muda o rótulo no convite e no menu).
--   * `convites_administrador`: um código por convite gerado (`rpc_convite_administrador_gerar`),
--     que vale uma única vez e expira em 48 horas. Sem política de leitura para o app: só é lido
--     pelas RPCs (security definer) e pela Edge Function `aceitar-convite-administrador` (que usa a
--     service_role para criar o usuário no Auth e gravar o convite como usado, tudo de uma vez — a
--     pessoa convidada ainda não tem conta, então não há RLS que valha para ela).
--   * `rpc_administradores_listar()` ganha `papel` e `criado_em` (aditivo: quem já lia só `nome`
--     continua funcionando).
-- Compatível com a versão anterior do app: só colunas novas com padrão, uma tabela nova e funções novas.
-- =====================================================================

alter table administradores add column if not exists papel text not null default 'dono' check (papel in ('dono', 'financeiro'));

create table if not exists convites_administrador (
  id           uuid primary key default gen_random_uuid(),
  codigo       text not null unique,
  papel        text not null check (papel in ('dono', 'financeiro')),
  criado_por   uuid references administradores(user_id) on delete set null,
  criado_em    timestamptz not null default now(),
  expira_em    timestamptz not null,
  usado_em     timestamptz,
  usado_por    uuid references administradores(user_id) on delete set null,
  cancelado_em timestamptz
);

alter table convites_administrador enable row level security;
revoke all on convites_administrador from anon, authenticated;

-- ---------- Gerar convite (só o dono/financeiro atual) ----------
create or replace function rpc_convite_administrador_gerar(payload jsonb) returns jsonb
language plpgsql security definer set search_path = public as $$
declare
  v_codigo    text := upper(trim(payload->>'codigo'));
  v_papel     text := payload->>'papel';
  v_resultado jsonb;
begin
  if not is_dono() then
    raise exception 'Acesso negado.' using errcode = '42501';
  end if;
  if v_papel not in ('dono', 'financeiro') then
    raise exception 'Papel inválido.';
  end if;
  if v_codigo = '' then
    raise exception 'Código vazio.';
  end if;

  insert into convites_administrador (codigo, papel, criado_por, expira_em)
  values (v_codigo, v_papel, auth.uid(), now() + interval '48 hours')
  returning jsonb_build_object('codigo', codigo, 'papel', papel, 'expira_em', expira_em) into v_resultado;

  return v_resultado;
end $$;

-- ---------- Listar convites (histórico da tela, mais recente primeiro) ----------
create or replace function rpc_convite_administrador_listar() returns jsonb
language sql stable security definer set search_path = public as $$
  select coalesce(jsonb_agg(jsonb_build_object(
           'id', c.id, 'codigo', c.codigo, 'papel', c.papel, 'criado_em', c.criado_em, 'expira_em', c.expira_em,
           'usado_em', c.usado_em, 'cancelado_em', c.cancelado_em,
           'criado_por_nome', a1.nome, 'usado_por_nome', a2.nome
         ) order by c.criado_em desc), '[]'::jsonb)
  from convites_administrador c
  left join administradores a1 on a1.user_id = c.criado_por
  left join administradores a2 on a2.user_id = c.usado_por
  where is_dono();
$$;

-- ---------- Cancelar um convite ainda não usado ----------
create or replace function rpc_convite_administrador_cancelar(payload jsonb) returns void
language plpgsql security definer set search_path = public as $$
declare
  v_id uuid := (payload->>'id')::uuid;
begin
  if not is_dono() then
    raise exception 'Acesso negado.' using errcode = '42501';
  end if;
  update convites_administrador set cancelado_em = now()
  where id = v_id and usado_em is null and cancelado_em is null;
  if not found then
    raise exception 'Convite não encontrado, já usado ou já cancelado.';
  end if;
end $$;

-- ---------- Lista de administradores, agora com o papel e a data ----------
create or replace function rpc_administradores_listar() returns jsonb
language plpgsql stable security definer set search_path = public as $$
begin
  perform fn_pend_exige_dono();
  return coalesce((select jsonb_agg(jsonb_build_object('user_id', user_id, 'nome', nome, 'papel', papel, 'criado_em', criado_em)
                                     order by nome nulls last, user_id)
                      from administradores), '[]'::jsonb);
end $$;

-- ---------- Editar nome/papel de um administrador ----------
create or replace function rpc_administrador_atualizar(payload jsonb) returns void
language plpgsql security definer set search_path = public as $$
declare
  v_user_id uuid := (payload->>'user_id')::uuid;
  v_nome    text := nullif(trim(payload->>'nome'), '');
  v_papel   text := payload->>'papel';
begin
  if not is_dono() then
    raise exception 'Acesso negado.' using errcode = '42501';
  end if;
  if v_papel not in ('dono', 'financeiro') then
    raise exception 'Papel inválido.';
  end if;
  update administradores set nome = v_nome, papel = v_papel where user_id = v_user_id;
  if not found then
    raise exception 'Administrador não encontrado.';
  end if;
end $$;

-- ---------- Remover o acesso de um administrador (nunca o último) ----------
create or replace function rpc_administrador_remover(payload jsonb) returns void
language plpgsql security definer set search_path = public as $$
declare
  v_user_id uuid := (payload->>'user_id')::uuid;
begin
  if not is_dono() then
    raise exception 'Acesso negado.' using errcode = '42501';
  end if;
  if (select count(*) from administradores) <= 1 then
    raise exception 'Não é possível remover o último administrador do sistema.';
  end if;
  delete from administradores where user_id = v_user_id;
  if not found then
    raise exception 'Administrador não encontrado.';
  end if;
end $$;

-- ---------- Permissões ----------
revoke all on function rpc_convite_administrador_gerar(jsonb) from public, anon;
grant execute on function rpc_convite_administrador_gerar(jsonb) to authenticated;
revoke all on function rpc_convite_administrador_listar() from public, anon;
grant execute on function rpc_convite_administrador_listar() to authenticated;
revoke all on function rpc_convite_administrador_cancelar(jsonb) from public, anon;
grant execute on function rpc_convite_administrador_cancelar(jsonb) to authenticated;
revoke all on function rpc_administrador_atualizar(jsonb) from public, anon;
grant execute on function rpc_administrador_atualizar(jsonb) to authenticated;
revoke all on function rpc_administrador_remover(jsonb) from public, anon;
grant execute on function rpc_administrador_remover(jsonb) to authenticated;

notify pgrst, 'reload schema';
