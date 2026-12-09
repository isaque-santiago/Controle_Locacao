-- =====================================================================
-- 20261210120000_acordo_cobranca.sql : acordo com o locatário sobre uma cobrança atrasada (Fase 4 da seção 26)
--
-- Desenho do cell-pag (Acordo): o efeito fica na própria cobrança, e cada negociação fica registrada para poder ser desfeita.
--   * Perdão de encargos: `cobrancas.encargos_perdoados` sobe em um valor (Decimal). O encargo cobrado é o do atraso
--     MENOS o perdoado; o encargo dos dias seguintes continua correndo. O perdão é um valor, não tudo ou nada.
--   * Nova data: `cobrancas.vencimento` muda; a data antiga fica em `vencimento_original` (só na primeira vez). O perdão
--     volta a zero, porque o atraso recomeça a contar da nova data.
-- Cada acordo guarda o estado anterior (para desfazer). Desfazer só vale enquanto a cobrança não tem pagamento e não há
-- acordo mais novo por cima.
-- Os encargos são calculados no app (src/domain/encargos.py); aqui o banco só grava e confere o que é estrutural.
-- Compatível com a versão anterior do app: colunas novas (com padrão), tabela e funções novas, e a view recriada só com
-- duas colunas a mais no fim.
-- =====================================================================

alter table cobrancas add column if not exists vencimento_original date;
alter table cobrancas add column if not exists encargos_perdoados numeric(12,2) not null default 0;
alter table cobrancas drop constraint if exists cobranca_encargos_perdoados_nao_negativo;
alter table cobrancas add constraint cobranca_encargos_perdoados_nao_negativo check (encargos_perdoados >= 0);

create table if not exists acordos_cobranca (
  id                         uuid primary key default gen_random_uuid(),
  cobranca_id                uuid not null references cobrancas(id) on delete cascade,
  tipo                       text not null check (tipo in ('perdao_encargos','nova_data')),
  encargos_perdoados         numeric(12,2) not null default 0 check (encargos_perdoados >= 0),
  vencimento_anterior        date,
  nova_data                  date,
  vencimento_original_anterior date,
  encargos_perdoados_anterior numeric(12,2) not null default 0,
  nota                       text not null default '' check (char_length(nota) <= 200),
  criado_por                 uuid default auth.uid(),
  criado_em                  timestamptz not null default now(),
  desfeito_em                timestamptz,
  desfeito_por               uuid,
  constraint acordo_nova_data_campos check ((tipo = 'nova_data') = (nova_data is not null and vencimento_anterior is not null)),
  constraint acordo_perdao_valor check ((tipo = 'perdao_encargos') = (encargos_perdoados > 0))
);
create index if not exists ix_acordos_cobranca_cobranca on acordos_cobranca (cobranca_id, criado_em desc);

alter table acordos_cobranca enable row level security;
drop policy if exists "dono_le" on acordos_cobranca;
create policy "dono_le" on acordos_cobranca for select to authenticated using (is_dono());
grant select on acordos_cobranca to authenticated;

-- A view ganha duas colunas no fim (create or replace aceita isso); o resto é igual à versão anterior.
create or replace view vw_cobrancas with (security_invoker = true) as
select
  c.id,
  c.contrato_id,
  ct.moto_id,
  ct.cliente_id,
  c.tipo,
  c.numero,
  c.vencimento,
  c.valor,
  coalesce(p.pago, 0)                          as valor_pago,
  greatest(c.valor - coalesce(p.pago, 0), 0)   as saldo,
  case
    when c.status = 'cancelada'          then 'cancelada'
    when c.status = 'paga'               then 'paga'
    when c.vencimento < hoje_br()        then 'atrasada'
    else 'aberta'
  end                                          as situacao,
  greatest(hoje_br() - c.vencimento, 0)        as dias_atraso,
  c.encargos_perdoados,
  c.vencimento_original
from cobrancas c
join contratos ct on ct.id = c.contrato_id
left join lateral (
  select sum(valor) as pago from pagamentos where cobranca_id = c.id
) p on true;

create or replace function rpc_negociar_cobranca(
  p_cobranca uuid, p_tipo text, p_encargos_perdoados numeric, p_nova_data date, p_nota text
) returns jsonb
language plpgsql security definer set search_path = public as $$
declare
  v_cobranca cobrancas%rowtype;
  v_hoje date := (now() at time zone 'America/Sao_Paulo')::date;
  v_nota text := btrim(coalesce(p_nota, ''));
  v_id uuid;
begin
  if not is_dono() then
    raise exception 'Acesso negado.' using errcode = '42501';
  end if;
  if char_length(v_nota) > 200 then
    raise exception 'A anotação do acordo deve ter no máximo 200 caracteres.';
  end if;

  select * into v_cobranca from cobrancas where id = p_cobranca for update;
  if not found then
    raise exception 'Cobrança não encontrada.';
  end if;
  if v_cobranca.status in ('paga', 'cancelada') then
    raise exception 'Esta cobrança não pode ser negociada.';
  end if;

  if p_tipo = 'perdao_encargos' then
    if p_encargos_perdoados is null or p_encargos_perdoados <= 0 then
      raise exception 'Informe um valor de encargos maior que zero.';
    end if;
    insert into acordos_cobranca (cobranca_id, tipo, encargos_perdoados, encargos_perdoados_anterior, nota)
    values (p_cobranca, 'perdao_encargos', round(p_encargos_perdoados, 2), v_cobranca.encargos_perdoados, v_nota)
    returning id into v_id;
    update cobrancas set encargos_perdoados = encargos_perdoados + round(p_encargos_perdoados, 2) where id = p_cobranca;

  elsif p_tipo = 'nova_data' then
    if p_nova_data is null then
      raise exception 'Informe a nova data de vencimento.';
    end if;
    if p_nova_data <= v_cobranca.vencimento then
      raise exception 'A nova data precisa ser depois do vencimento atual.';
    end if;
    if p_nova_data < v_hoje then
      raise exception 'A nova data não pode estar no passado.';
    end if;
    insert into acordos_cobranca (
      cobranca_id, tipo, nova_data, vencimento_anterior, vencimento_original_anterior, encargos_perdoados_anterior, nota
    ) values (
      p_cobranca, 'nova_data', p_nova_data, v_cobranca.vencimento, v_cobranca.vencimento_original, v_cobranca.encargos_perdoados, v_nota
    ) returning id into v_id;
    update cobrancas
       set vencimento = p_nova_data,
           vencimento_original = coalesce(vencimento_original, vencimento),
           encargos_perdoados = 0
     where id = p_cobranca;

  else
    raise exception 'Escolha o tipo de acordo.';
  end if;

  return jsonb_build_object('acordo_id', v_id, 'cobranca_id', p_cobranca, 'tipo', p_tipo);
end $$;

create or replace function rpc_desfazer_acordo_cobranca(p_acordo uuid) returns jsonb
language plpgsql security definer set search_path = public as $$
declare
  v_acordo acordos_cobranca%rowtype;
  v_cobranca cobrancas%rowtype;
begin
  if not is_dono() then
    raise exception 'Acesso negado.' using errcode = '42501';
  end if;
  select * into v_acordo from acordos_cobranca where id = p_acordo for update;
  if not found then
    raise exception 'Acordo não encontrado.';
  end if;
  if v_acordo.desfeito_em is not null then
    raise exception 'Este acordo já foi desfeito.';
  end if;

  select * into v_cobranca from cobrancas where id = v_acordo.cobranca_id for update;
  if exists (select 1 from pagamentos where cobranca_id = v_acordo.cobranca_id) then
    raise exception 'Não dá para desfazer: a cobrança já recebeu pagamento.';
  end if;
  if exists (
    select 1 from acordos_cobranca
     where cobranca_id = v_acordo.cobranca_id and desfeito_em is null and criado_em > v_acordo.criado_em
  ) then
    raise exception 'Desfaça primeiro o acordo mais recente desta cobrança.';
  end if;

  if v_acordo.tipo = 'nova_data' then
    if v_cobranca.vencimento <> v_acordo.nova_data then
      raise exception 'A data da cobrança mudou depois deste acordo; não dá para restaurar.';
    end if;
    update cobrancas
       set vencimento = v_acordo.vencimento_anterior,
           vencimento_original = v_acordo.vencimento_original_anterior,
           encargos_perdoados = v_acordo.encargos_perdoados_anterior
     where id = v_acordo.cobranca_id;
  else
    update cobrancas set encargos_perdoados = v_acordo.encargos_perdoados_anterior where id = v_acordo.cobranca_id;
  end if;

  update acordos_cobranca set desfeito_em = now(), desfeito_por = auth.uid() where id = p_acordo;
  return jsonb_build_object('acordo_id', p_acordo, 'cobranca_id', v_acordo.cobranca_id);
end $$;

revoke all on function rpc_negociar_cobranca(uuid, text, numeric, date, text) from public, anon;
grant execute on function rpc_negociar_cobranca(uuid, text, numeric, date, text) to authenticated;
revoke all on function rpc_desfazer_acordo_cobranca(uuid) from public, anon;
grant execute on function rpc_desfazer_acordo_cobranca(uuid) to authenticated;
