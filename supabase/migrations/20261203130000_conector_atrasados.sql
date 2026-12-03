-- =====================================================================
-- 20261203130000_conector_atrasados.sql
-- Ferramenta de leitura "listar_atrasados" do conector do claude.ai (seção 24 do plano, lacuna 5 da
-- revisão de 03/12/2026): hoje o Claude só acha uma cobrança em atraso se já souber o nome, o CPF
-- parcial ou a placa do cliente (`consultar_cobrancas_abertas`), e não tem como ver os encargos
-- (multa + adicional diário) já calculados, tendo que perguntar ou calcular por conta própria.
--
--   rpc_conector_atrasados(busca?, limite?)   usuário de serviço ou dono: lista as cobranças vencidas e com
--                                              saldo (mesma regra de encargos de src/domain/encargos.py), com
--                                              busca OPCIONAL por nome, CPF parcial e/ou placa (mesmo critério de
--                                              rpc_conector_cobrancas_abertas, já considerando moto vinculada);
--                                              sem busca, lista todos os atrasados, do mais antigo para o mais recente.
--
-- Compatível com a versão anterior do app: só uma função nova.
-- =====================================================================

create or replace function rpc_conector_atrasados(p_busca text default null, p_limite int default 30) returns jsonb
language plpgsql stable security definer set search_path = public as $$
declare
  v_busca   text := coalesce(btrim(p_busca), '');
  v_digitos text := regexp_replace(v_busca, '\D', '', 'g');
  v_placas  text[] := '{}';
  v_nome    text[] := '{}';
  v_limite  int := least(greatest(coalesce(p_limite, 30), 1), 50);
  v_multa   numeric;
  v_diario  numeric;
  v_res     jsonb;
begin
  perform fn_pend_exige_servico_ou_dono();
  select multa_atraso_valor, encargo_diario_valor into v_multa, v_diario from configuracoes where id = 1;

  if v_busca <> '' then
    select coalesce(array_agg(upper(m[1] || m[2])), '{}') into v_placas
      from regexp_matches(v_busca, '\y([A-Za-z]{3})-?(\d[A-Za-z0-9]\d{2})\y', 'g') as m;
    select coalesce(array_agg(t), '{}') into v_nome
      from unnest(string_to_array(btrim(regexp_replace(fn_pend_sem_acento(
             regexp_replace(regexp_replace(v_busca, '\y[A-Za-z]{3}-?\d[A-Za-z0-9]\d{2}\y', ' ', 'g'), '[0-9*.\-]+', ' ', 'g')), '\s+', ' ', 'g')), ' ')) as t
     where length(t) >= 2;
  end if;

  select coalesce(jsonb_agg(linha order by (linha->>'dias_atraso')::int desc, (linha->>'cliente_nome')), '[]'::jsonb) into v_res
  from (
    select jsonb_build_object(
             'cobranca_id', c.id, 'contrato_id', ct.id, 'cliente_nome', cl.nome, 'cpf_final', right(cl.cpf, 4),
             'placa', coalesce(mv.placa, mp.placa), 'vencimento', c.vencimento, 'dias_atraso', (hoje_br() - c.vencimento),
             'saldo', (c.valor - coalesce(pg.pago, 0))::text,
             'multa', (case when c.tipo = 'locacao' then v_multa else 0 end)::text,
             'adicional_diario', (case when c.tipo = 'locacao' then v_diario * (hoje_br() - c.vencimento) else 0 end)::text,
             'encargos', (case when c.tipo = 'locacao' then v_multa + v_diario * (hoje_br() - c.vencimento) else 0 end)::text,
             'total', ((c.valor - coalesce(pg.pago, 0))
                       + case when c.tipo = 'locacao' then v_multa + v_diario * (hoje_br() - c.vencimento) else 0 end)::text
           ) as linha
      from cobrancas c
      join contratos ct on ct.id = c.contrato_id
      join clientes cl on cl.id = ct.cliente_id
      join motos mp on mp.id = ct.moto_id
      left join lateral (select sum(p.valor) as pago from pagamentos p where p.cobranca_id = c.id) pg on true
      left join lateral (
        select m.placa from contrato_motos cm
          join motos m on m.id = cm.moto_id
         where cm.contrato_id = ct.id and cardinality(v_placas) > 0 and m.placa = any(v_placas)
         limit 1
      ) mv on true
     where c.status = 'aberta' and c.vencimento < hoje_br() and (c.valor - coalesce(pg.pago, 0)) > 0
       and (
            v_busca = ''
         or (length(v_digitos) >= 4 and cl.cpf like '%' || v_digitos || '%')
         or (cardinality(v_placas) > 0 and (
               mp.placa = any(v_placas)
               or exists (select 1 from contrato_motos cm join motos m on m.id = cm.moto_id
                           where cm.contrato_id = ct.id and m.placa = any(v_placas))
             ))
         or (cardinality(v_nome) > 0 and not exists (
               select 1 from unnest(v_nome) t
                where not exists (select 1 from unnest(string_to_array(fn_pend_sem_acento(cl.nome), ' ')) w where w like t || '%')))
       )
     order by c.vencimento
     limit v_limite
  ) s;
  return v_res;
end $$;

revoke all on function rpc_conector_atrasados(text, int) from public, anon;
grant execute on function rpc_conector_atrasados(text, int) to authenticated;

notify pgrst, 'reload schema';
