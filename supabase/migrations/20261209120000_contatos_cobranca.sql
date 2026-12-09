-- =====================================================================
-- 20261209120000_contatos_cobranca.sql : registro de contato com o locatário e promessa de pagamento (Fase 3 da seção 26)
--
-- Desenho do cell-pag (ContatoDeCobranca): o dono anota que falou com o cliente (ligação, WhatsApp, pessoalmente ou outro) e o
-- resultado (prometeu pagar, não atendeu, contestou o valor ou outro). Só quando prometeu pagar há uma data (`promessa_para`).
-- A promessa é por CONTRATO, não por cobrança, e só a mais recente de cada contrato vale; ela fica cumprida quando entra um
-- pagamento do contrato depois do registro (a regra é calculada em src/domain/contatos_cobranca.py, não é gravada aqui).
--
-- Escrita só pela RPC `rpc_registrar_contato_cobranca` (regra de negócio no banco, como as demais). Leitura: o dono, pela RLS.
-- Compatível com a versão anterior do app: tabela e função novas, nada alterado.
-- =====================================================================

create table if not exists contatos_cobranca (
  id           uuid primary key default gen_random_uuid(),
  contrato_id  uuid not null references contratos(id) on delete cascade,
  tipo         text not null check (tipo in ('ligacao','whatsapp','pessoalmente','outro')),
  resultado    text not null check (resultado in ('promessa','sem_resposta','contestou','outro')),
  promessa_para date,
  nota         text not null default '' check (char_length(nota) <= 500),
  criado_por   uuid default auth.uid(),
  criado_em    timestamptz not null default now(),
  constraint contato_promessa_com_data check ((resultado = 'promessa') = (promessa_para is not null))
);
create index if not exists ix_contatos_cobranca_contrato on contatos_cobranca (contrato_id, criado_em desc);

alter table contatos_cobranca enable row level security;
drop policy if exists "dono_le" on contatos_cobranca;
create policy "dono_le" on contatos_cobranca for select to authenticated using (is_dono());
grant select on contatos_cobranca to authenticated;

create or replace function rpc_registrar_contato_cobranca(
  p_cobranca uuid, p_tipo text, p_resultado text, p_promessa_para date, p_nota text
) returns jsonb
language plpgsql security definer set search_path = public as $$
declare
  v_contrato uuid;
  v_hoje date := (now() at time zone 'America/Sao_Paulo')::date;
  v_promessa date := null;
  v_nota text := btrim(coalesce(p_nota, ''));
  v_id uuid;
begin
  if not is_dono() then
    raise exception 'Acesso negado.' using errcode = '42501';
  end if;
  select contrato_id into v_contrato from cobrancas where id = p_cobranca;
  if not found then
    raise exception 'Cobrança não encontrada.';
  end if;
  if p_tipo not in ('ligacao','whatsapp','pessoalmente','outro') then
    raise exception 'Escolha como foi o contato.';
  end if;
  if p_resultado not in ('promessa','sem_resposta','contestou','outro') then
    raise exception 'Escolha o resultado do contato.';
  end if;
  if p_resultado = 'promessa' then
    if p_promessa_para is null then
      raise exception 'Informe até quando o cliente prometeu pagar.';
    end if;
    if p_promessa_para < v_hoje then
      raise exception 'A data da promessa não pode estar no passado.';
    end if;
    v_promessa := p_promessa_para;
  end if;
  if char_length(v_nota) > 500 then
    raise exception 'A anotação deve ter no máximo 500 caracteres.';
  end if;

  insert into contatos_cobranca (contrato_id, tipo, resultado, promessa_para, nota)
  values (v_contrato, p_tipo, p_resultado, v_promessa, v_nota)
  returning id into v_id;

  return jsonb_build_object('contato_id', v_id, 'contrato_id', v_contrato);
end $$;

revoke all on function rpc_registrar_contato_cobranca(uuid, text, text, date, text) from public, anon;
grant execute on function rpc_registrar_contato_cobranca(uuid, text, text, date, text) to authenticated;
