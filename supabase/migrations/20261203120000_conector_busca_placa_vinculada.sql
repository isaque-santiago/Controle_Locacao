-- =====================================================================
-- 20261203120000_conector_busca_placa_vinculada.sql
-- Corrige a busca de cobranças em aberto do conector do claude.ai (seção 24 do plano): ela só
-- achava a moto PRINCIPAL do contrato (`contratos.moto_id`), então a placa de uma moto VINCULADA
-- (`contrato_motos`, migration `20261103120000_contrato_varias_motos.sql`, ex.: Plano Conquista com
-- duas motos) não encontrava a cobrança. Mesmo padrão já usado nas RPCs do WhatsApp
-- (`20261106130000_whatsapp_leitura.sql`, `20261112130000_whatsapp_comprovante_enviado.sql`):
-- `ct.moto_id = x OR EXISTS (SELECT 1 FROM contrato_motos cm WHERE cm.contrato_id = ct.id AND cm.moto_id = x)`.
--
-- Quando a busca é por placa e ela é de uma moto vinculada, a placa devolvida ao chat passa a ser a
-- da moto encontrada (não a da principal), para o Claude mostrar a placa que o usuário de fato digitou.
-- Busca por nome ou CPF continua mostrando a placa da moto principal, como antes.
--
-- Compatível com a versão anterior do app: mesma assinatura e mesmo formato de resposta; só a
-- função é recriada.
-- =====================================================================

create or replace function rpc_conector_cobrancas_abertas(p_busca text, p_limite int default 20) returns jsonb
language plpgsql stable security definer set search_path = public as $$
declare
  v_busca  text := coalesce(btrim(p_busca), '');
  v_digitos text := regexp_replace(v_busca, '\D', '', 'g');
  v_placas text[];
  v_nome   text[];
  v_limite int := least(greatest(coalesce(p_limite, 20), 1), 50);
  v_res    jsonb;
begin
  perform fn_pend_exige_servico_ou_dono();
  if length(v_busca) < 3 then
    raise exception 'Informe ao menos 3 caracteres para buscar.';
  end if;
  select coalesce(array_agg(upper(m[1] || m[2])), '{}') into v_placas
    from regexp_matches(v_busca, '\y([A-Za-z]{3})-?(\d[A-Za-z0-9]\d{2})\y', 'g') as m;
  select coalesce(array_agg(t), '{}') into v_nome
    from unnest(string_to_array(btrim(regexp_replace(fn_pend_sem_acento(
           regexp_replace(regexp_replace(v_busca, '\y[A-Za-z]{3}-?\d[A-Za-z0-9]\d{2}\y', ' ', 'g'), '[0-9*.\-]+', ' ', 'g')), '\s+', ' ', 'g')), ' ')) as t
   where length(t) >= 2;

  select coalesce(jsonb_agg(linha order by (linha->>'vencimento'), (linha->>'cliente_nome')), '[]'::jsonb) into v_res
  from (
    select jsonb_build_object(
             'cobranca_id', c.id, 'contrato_id', ct.id, 'numero', c.numero, 'vencimento', c.vencimento, 'valor', c.valor,
             'saldo', c.valor - coalesce((select sum(p.valor) from pagamentos p where p.cobranca_id = c.id), 0),
             'cliente_nome', cl.nome, 'cpf_final', right(cl.cpf, 4), 'placa', coalesce(mv.placa, mp.placa)) as linha
      from cobrancas c
      join contratos ct on ct.id = c.contrato_id
      join clientes cl on cl.id = ct.cliente_id
      join motos mp on mp.id = ct.moto_id
      left join lateral (
        select m.placa from contrato_motos cm
          join motos m on m.id = cm.moto_id
         where cm.contrato_id = ct.id and cardinality(v_placas) > 0 and m.placa = any(v_placas)
         limit 1
      ) mv on true
     where c.status = 'aberta'
       and (
            (length(v_digitos) >= 4 and cl.cpf like '%' || v_digitos || '%')
         or (cardinality(v_placas) > 0 and (
               mp.placa = any(v_placas)
               or exists (select 1 from contrato_motos cm join motos m on m.id = cm.moto_id
                           where cm.contrato_id = ct.id and m.placa = any(v_placas))
             ))
         or (cardinality(v_nome) > 0 and not exists (
               select 1 from unnest(v_nome) t
                where not exists (select 1 from unnest(string_to_array(fn_pend_sem_acento(cl.nome), ' ')) w where w like t || '%')))
       )
     order by c.vencimento, cl.nome
     limit v_limite
  ) s;
  return v_res;
end $$;

notify pgrst, 'reload schema';
