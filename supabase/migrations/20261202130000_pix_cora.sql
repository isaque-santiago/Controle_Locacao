-- =====================================================================
-- 20261202130000_pix_cora.sql : verificação de Pix recebido pelo Cora, Etapa 2 (Projeto_Locação.md, seção 25)
--
-- O casamento (CPF + nome do pagador) e a alocação do valor contra as cobranças abertas (mais antiga primeiro,
-- inclusive em parte) são feitos em Python puro e testado (`src/domain/pix_cora.py`), não aqui: esta migration só
-- dá ao script agendado (`servico_cora`) uma leitura (`rpc_cora_dados`) e uma gravação (`rpc_cora_registrar_evento`,
-- transação única), no mesmo padrão de `servico_mensagens`/`rpc_whatsapp_dados` (seção 20).
--
--   * `eventos_pix_cora`: um por lançamento do extrato já processado (auditoria e idempotência por
--     `cora_entry_id` — o mesmo lançamento do extrato nunca gera dois pagamentos, mesmo se a rodada rodar duas
--     vezes ou o Cora repetir uma página);
--   * `servico_cora` / `is_servico_cora()`: usuário de serviço do script, sem acesso a tabela nenhuma;
--   * `rpc_cora_dados()`: clientes (id, cpf, nome) e cobranças abertas (id, cliente_id, saldo, vencimento), para
--     o script casar e alocar em Python;
--   * `rpc_cora_registrar_evento(payload)`: grava o evento e dá baixa (um `pagamentos` por alocação), tudo numa
--     transação só. O que não fechou com nenhuma cobrança (`valor_ignorado`) fica só registrado, sem pagamento
--     (decisão do dono, seção 25.2.5: presume-se de outro negócio do Alisson, já que a chave Pix é compartilhada).
--
-- Compatível com a versão anterior do app: só tabelas e funções novas.
--
-- Para criar o usuário de serviço (depois de criá-lo em Authentication > Users, com "Auto Confirm User"):
--   insert into servico_cora (user_id) select id from auth.users where email = 'robo-cora@exemplo.com';
-- =====================================================================

-- ---------- Usuário de serviço (mesmo padrão de `servico_mensagens`) ----------
create table if not exists servico_cora (
  user_id   uuid primary key,
  criado_em timestamptz not null default now()
);

alter table servico_cora enable row level security;
drop policy if exists "ver_o_proprio" on servico_cora;
create policy "ver_o_proprio" on servico_cora for select to authenticated using (user_id = auth.uid());
revoke all on servico_cora from anon, authenticated;
grant select on servico_cora to authenticated;

create or replace function is_servico_cora() returns boolean
language sql stable security definer set search_path = public as $$
  select exists (select 1 from servico_cora where user_id = auth.uid());
$$;

create or replace function fn_exige_gestao_cora() returns void
language plpgsql stable security definer set search_path = public as $$
begin
  if not (is_servico_cora() or is_dono()) then
    raise exception 'Sem permissão para gerir a verificação de Pix pelo Cora.' using errcode = '42501';
  end if;
end $$;

-- ---------- Eventos (auditoria e idempotência) ----------
create table if not exists eventos_pix_cora (
  id              uuid primary key default gen_random_uuid(),
  cora_entry_id   text not null unique,                 -- id do lançamento no extrato do Cora (idempotência)
  payload_bruto   jsonb not null,                       -- o lançamento como veio do extrato, para auditoria
  cpf_pagador     text not null,
  nome_pagador    text not null,
  valor           numeric(12,2) not null check (valor > 0),
  data_pagamento  date not null,
  cliente_id      uuid references clientes(id),          -- null: CPF+nome não bateram com nenhum locatário
  alocacoes       jsonb not null default '[]'::jsonb,     -- [{"cobranca_id", "valor"}], a mais antiga primeiro
  valor_ignorado  numeric(12,2) not null default 0 check (valor_ignorado >= 0),
  status          text not null check (status in ('baixado', 'baixado_parcial', 'ignorado')),
  processado_em   timestamptz not null default now()
);
create index if not exists ix_eventos_pix_cora_cliente on eventos_pix_cora (cliente_id, processado_em desc);

alter table eventos_pix_cora enable row level security;
drop policy if exists "dono_le" on eventos_pix_cora;
create policy "dono_le" on eventos_pix_cora for select to authenticated using (is_dono());

-- ---------- Estado da rodada (painel, como o WhatsApp na seção 20) ----------
alter table configuracoes
  add column if not exists pix_cora_ultima_consulta_ate date,
  add column if not exists pix_cora_ultima_rodada_em timestamptz,
  add column if not exists pix_cora_ultimo_estado text,
  add column if not exists pix_cora_ultimo_resumo jsonb;

create or replace function rpc_cora_registrar_rodada(p_estado text, p_consulta_ate date default null, p_resumo jsonb default null) returns void
language plpgsql security definer set search_path = public as $$
begin
  perform fn_exige_gestao_cora();
  if p_estado is null or btrim(p_estado) = '' then
    raise exception 'Informe o estado da rodada.';
  end if;
  update configuracoes
     set pix_cora_ultima_rodada_em = now(), pix_cora_ultimo_estado = left(p_estado, 40), pix_cora_ultimo_resumo = p_resumo,
         pix_cora_ultima_consulta_ate = coalesce(p_consulta_ate, pix_cora_ultima_consulta_ate)
   where id = 1;
end $$;

-- ---------- Leitura para o script casar e alocar em Python ----------
create or replace function rpc_cora_dados() returns jsonb
language plpgsql stable security definer set search_path = public as $$
declare
  v_clientes  jsonb;
  v_cobrancas jsonb;
  v_consulta_ate date;
begin
  perform fn_exige_gestao_cora();

  select coalesce(jsonb_agg(jsonb_build_object('id', c.id, 'cpf', c.cpf, 'nome', c.nome)), '[]'::jsonb)
    into v_clientes
    from clientes c
   where c.status <> 'inativo';

  select coalesce(jsonb_agg(jsonb_build_object(
           'id', v.id, 'cliente_id', v.cliente_id, 'saldo', v.saldo::text, 'vencimento', v.vencimento)
           order by v.vencimento), '[]'::jsonb)
    into v_cobrancas
    from vw_cobrancas v
   where v.situacao in ('aberta', 'atrasada') and v.saldo > 0;

  select pix_cora_ultima_consulta_ate into v_consulta_ate from configuracoes where id = 1;

  return jsonb_build_object('clientes', v_clientes, 'cobrancas', v_cobrancas, 'ultima_consulta_ate', v_consulta_ate);
end $$;

-- ---------- Gravação (idempotente, transação única) ----------
-- payload: {"cora_entry_id", "payload_bruto", "cpf_pagador", "nome_pagador", "valor", "data_pagamento",
--           "cliente_id" (ou null), "alocacoes": [{"cobranca_id", "valor"}], "valor_ignorado"}
-- A soma de alocacoes + valor_ignorado precisa bater com valor (conferência contra erro do script chamador;
-- quem decide a alocação em si é o Python, não esta RPC).
create or replace function rpc_cora_registrar_evento(payload jsonb) returns jsonb
language plpgsql security definer set search_path = public as $$
declare
  v_existente   eventos_pix_cora%rowtype;
  v_entry_id    text;
  v_cliente     uuid;
  v_valor       numeric;
  v_ignorado    numeric;
  v_alocacoes   jsonb;
  v_soma_aloc   numeric;
  v_status      text;
  v_item        jsonb;
  v_evento_id   uuid;
begin
  perform fn_exige_gestao_cora();

  v_entry_id := payload->>'cora_entry_id';
  if nullif(btrim(coalesce(v_entry_id, '')), '') is null then
    raise exception 'Informe o cora_entry_id.';
  end if;

  select * into v_existente from eventos_pix_cora where cora_entry_id = v_entry_id;
  if found then
    return jsonb_build_object('gravado', false, 'repetido', true, 'evento_id', v_existente.id, 'status', v_existente.status);
  end if;

  v_valor := (payload->>'valor')::numeric;
  v_ignorado := coalesce((payload->>'valor_ignorado')::numeric, 0);
  v_alocacoes := coalesce(payload->'alocacoes', '[]'::jsonb);
  if jsonb_typeof(v_alocacoes) is distinct from 'array' then
    raise exception 'alocacoes precisa ser uma lista.';
  end if;
  if v_valor is null or v_valor <= 0 then
    raise exception 'O valor do Pix precisa ser positivo.';
  end if;

  select coalesce(sum((item->>'valor')::numeric), 0) into v_soma_aloc from jsonb_array_elements(v_alocacoes) item;
  if round(v_soma_aloc + v_ignorado, 2) <> round(v_valor, 2) then
    raise exception 'A soma das alocações (%) e do valor ignorado (%) não bate com o valor do Pix (%).',
      v_soma_aloc, v_ignorado, v_valor;
  end if;

  v_cliente := nullif(payload->>'cliente_id', '')::uuid;
  if v_cliente is not null and not exists (select 1 from clientes where id = v_cliente) then
    raise exception 'Cliente % não encontrado.', v_cliente;
  end if;

  if jsonb_array_length(v_alocacoes) = 0 then
    v_status := 'ignorado';
  elsif v_ignorado > 0 then
    v_status := 'baixado_parcial';
  else
    v_status := 'baixado';
  end if;

  insert into eventos_pix_cora (
    cora_entry_id, payload_bruto, cpf_pagador, nome_pagador, valor, data_pagamento,
    cliente_id, alocacoes, valor_ignorado, status
  ) values (
    v_entry_id, coalesce(payload->'payload_bruto', '{}'::jsonb), payload->>'cpf_pagador', payload->>'nome_pagador',
    v_valor, (payload->>'data_pagamento')::date, v_cliente, v_alocacoes, v_ignorado, v_status
  ) returning id into v_evento_id;

  for v_item in select * from jsonb_array_elements(v_alocacoes) loop
    if not exists (select 1 from cobrancas where id = (v_item->>'cobranca_id')::uuid) then
      raise exception 'Cobrança % não encontrada.', v_item->>'cobranca_id';
    end if;
    insert into pagamentos (cobranca_id, data_pagamento, valor, forma, observacoes)
    values ((v_item->>'cobranca_id')::uuid, (payload->>'data_pagamento')::date, (v_item->>'valor')::numeric,
            'pix', 'Pix recebido via Cora (verificação automática, seção 25 do plano).');
  end loop;

  return jsonb_build_object('gravado', true, 'repetido', false, 'evento_id', v_evento_id, 'status', v_status);
end $$;

-- Só quem está autenticado chama as RPCs (a conferência de quem é fica dentro delas).
revoke all on function fn_exige_gestao_cora() from public, anon;
revoke all on function is_servico_cora() from public, anon;
revoke all on function rpc_cora_dados() from public, anon;
revoke all on function rpc_cora_registrar_evento(jsonb) from public, anon;
revoke all on function rpc_cora_registrar_rodada(text, date, jsonb) from public, anon;
grant execute on function is_servico_cora() to authenticated;
grant execute on function rpc_cora_dados() to authenticated;
grant execute on function rpc_cora_registrar_evento(jsonb) to authenticated;
grant execute on function rpc_cora_registrar_rodada(text, date, jsonb) to authenticated;

notify pgrst, 'reload schema';
