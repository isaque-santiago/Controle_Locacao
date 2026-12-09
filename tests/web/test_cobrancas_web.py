"""Fase 3: lista de Cobranças (abas e paginação) no app FastAPI. Hoje, nos testes, é 07/10/2026."""

from decimal import Decimal

from tests.web.conftest import entrar


def test_abre_em_hoje_com_resumo_de_atraso_e_contagem_nas_abas(cliente, base_cobrancas):
    entrar(cliente)
    html = cliente.get("/cobrancas").text
    assert "R$ 580,00 em atraso · 2 clientes" in html
    for rotulo in ("Hoje · 1", "Atrasadas · 2", "Próximas cobranças · 2", "Pagas · 2"):
        assert rotulo in html
    assert "Ana &lt;b&gt;Souza&lt;/b&gt;" in html and "BRA-2E19" in html and "07/10/2026" in html and "R$ 204,00" in html
    assert "Bruno Lima" not in html  # só a cobrança de hoje é da Ana


def test_resumo_no_singular_e_sem_atraso(cliente, base_cobrancas):
    entrar(cliente)
    base_cobrancas.cobrancas = [c for c in base_cobrancas.cobrancas if c["id"] != "a2"]
    assert "R$ 280,00 em atraso · 1 cliente" in cliente.get("/cobrancas").text
    base_cobrancas.cobrancas = [c for c in base_cobrancas.cobrancas if c["situacao"] != "atrasada"]
    assert "Nenhuma cobrança em atraso" in cliente.get("/cobrancas").text


def test_atrasadas_mostram_dias_encargos_e_total_do_mais_antigo_ao_mais_novo(cliente, base_cobrancas):
    entrar(cliente)
    html = cliente.get("/cobrancas?aba=atrasadas").text
    assert html.index("20/09/2026") < html.index("01/10/2026")
    # 20/09 -> 17 dias: multa 15 + 7*17 = 134; saldo 300 -> total 434
    assert "17 dia(s)" in html and "R$ 134,00" in html and "R$ 434,00" in html
    # 01/10 -> 6 dias: 15 + 42 = 57; saldo 280 -> total 337
    assert "6 dia(s)" in html and "R$ 57,00" in html and "R$ 337,00" in html


def test_proximos_7_dias_marcam_a_primeira_parcela_e_excluem_hoje_e_o_distante(cliente, base_cobrancas):
    entrar(cliente)
    html = cliente.get("/cobrancas?aba=proximos").text
    assert "10/10/2026" in html and "14/10/2026" in html and "30/10/2026" not in html and "07/10/2026" not in html
    assert html.count("1ª parcela") == 2  # a única parcela 1 aparece no link do título (telas largas) e no botão (celular)


def test_pagas_mostram_pagamento_forma_e_o_mais_recente_primeiro(cliente, base_cobrancas):
    entrar(cliente)
    html = cliente.get("/cobrancas?aba=pagas").text
    assert html.index("09/09/2026") < html.index("02/09/2026")
    assert "Dinheiro" in html and "Pix" in html and "R$ 300,00" in html


def test_painel_parcial_traz_as_abas_fora_de_banda_sem_a_pagina(cliente, base_cobrancas):
    entrar(cliente)
    parcial = cliente.get("/cobrancas/abas/atrasadas", headers={"HX-Request": "true"}).text
    assert "<html" not in parcial and 'hx-swap-oob="true"' in parcial and 'id="painel-aba"' in parcial
    assert 'aria-selected="true"' in parcial and "Atrasadas · 2" in parcial
    assert cliente.get("/cobrancas/abas/inexistente").status_code == 404


def test_aba_invalida_cai_em_hoje(cliente, base_cobrancas):
    entrar(cliente)
    assert "Cobranças de hoje" in cliente.get("/cobrancas?aba=xyz").text


def test_aba_vazia_mostra_a_mensagem_da_aba(cliente, base_cobrancas):
    entrar(cliente)
    base_cobrancas.cobrancas = [c for c in base_cobrancas.cobrancas if c["situacao"] != "paga"]
    assert "Nenhuma cobrança paga." in cliente.get("/cobrancas?aba=pagas").text
    base_cobrancas.cobrancas = []
    vazio = cliente.get("/cobrancas").text
    assert "Nenhuma cobrança vence hoje." in vazio
    # Título do estado vazio é h2: depois do h1 da página um h3 pularia um nível (axe: heading-order).
    assert "<h2>Nenhuma cobrança vence hoje.</h2>" in vazio and "<h3>Nenhuma cobrança" not in vazio


def test_paginacao_de_dez_em_dez_com_url_e_painel_parcial(cliente, base_cobrancas):
    entrar(cliente)
    base_cobrancas.cobrancas = [
        {"id": f"a{i}", "contrato_id": "k1", "cliente_id": "cl1", "moto_id": "m1", "tipo": "locacao",
         "vencimento": f"2026-09-{(i % 27) + 1:02d}", "valor": Decimal("100"), "saldo": Decimal("100"), "situacao": "atrasada"}
        for i in range(23)
    ]
    primeira = cliente.get("/cobrancas?aba=atrasadas").text
    assert "Mostrando 1 a 10 de 23" in primeira and primeira.count("<tr data-recolhivel>") == 10
    assert 'hx-get="/cobrancas/abas/atrasadas?pagina=2"' in primeira and 'hx-push-url="/cobrancas?aba=atrasadas&amp;pagina=2"' in primeira
    ultima = cliente.get("/cobrancas/abas/atrasadas?pagina=99").text
    assert "Mostrando 21 a 23 de 23" in ultima and "pagina=2" in ultima and "pagina=4" not in ultima
    assert "Mostrando 1 a 10 de 23" in cliente.get("/cobrancas?aba=atrasadas&pagina=abc").text
    assert "Mostrando" not in cliente.get("/cobrancas").text  # outras abas curtas não paginam


def test_cobrancas_exigem_dono(cliente, base_cobrancas):
    assert cliente.get("/cobrancas").status_code == 303
    entrar(cliente, identificador="123.456.789-09", senha="senha-locatario")
    assert cliente.get("/cobrancas").status_code == 403
    assert cliente.get("/cobrancas/abas/hoje").status_code == 403


def test_nome_leva_a_ficha_do_cliente_e_placa_a_do_veiculo(cliente, base_cobrancas):
    entrar(cliente)
    for aba in ("hoje", "atrasadas", "proximos", "pagas"):
        html = cliente.get(f"/cobrancas?aba={aba}").text
        assert 'href="/clientes/cl1"' in html, aba
        assert '<a class="link-nome" href="/motos/m1"><span class="placa">BRA-2E19</span></a>' in html, aba


# ---------------------------------------------------------------- busca instantânea --

BUSCA = {"HX-Request": "true", "HX-Target": "painel-aba"}


def test_busca_por_cliente_filtra_a_aba_e_as_contagens(cliente, base_cobrancas):
    entrar(cliente)
    html = cliente.get("/cobrancas?aba=atrasadas&q=bruno", headers=BUSCA).text
    assert "<html" not in html and 'id="painel-aba"' in html and 'hx-swap-oob="true"' in html
    assert "Bruno Lima" in html and "Ana" not in html
    assert "Atrasadas · 1" in html and "Hoje · 0" in html


def test_busca_por_placa_com_ou_sem_hifen(cliente, base_cobrancas):
    entrar(cliente)
    for termo in ("qrs-4t21", "QRS4T"):
        html = cliente.get(f"/cobrancas?aba=atrasadas&q={termo}", headers=BUSCA).text
        assert "Bruno Lima" in html and "Ana" not in html


def test_busca_sem_resultado_mostra_estado_vazio_com_o_termo(cliente, base_cobrancas):
    entrar(cliente)
    html = cliente.get("/cobrancas?aba=hoje&q=zzz", headers=BUSCA).text
    assert "Nenhuma cobrança encontrada" in html and "zzz" in html


def test_busca_mantem_a_aba_e_o_termo_nas_abas_e_na_pagina_inteira(cliente, base_cobrancas):
    entrar(cliente)
    pagina = cliente.get("/cobrancas?aba=atrasadas&q=bruno").text
    assert "<html" in pagina and 'value="bruno"' in pagina and 'name="aba" value="atrasadas"' in pagina
    assert 'hx-push-url="/cobrancas?aba=hoje&amp;q=bruno"' in pagina
    assert 'hx-get="/cobrancas/abas/hoje?q=bruno"' in pagina


def test_busca_e_o_resumo_de_atraso_do_cabecalho_independem_do_filtro(cliente, base_cobrancas):
    entrar(cliente)
    assert "2 clientes" in cliente.get("/cobrancas?q=bruno").text


def test_atrasadas_mostram_resumo_no_topo_com_original_encargos_e_total(cliente, base_cobrancas):
    entrar(cliente)
    html = cliente.get("/cobrancas?aba=atrasadas").text
    # saldos 300 + 280 = 580; encargos 134 + 57 = 191; total 434 + 337 = 771
    assert "Cobranças em atraso" in html and "Total a receber" in html
    assert "+ R$ 191,00 de encargos" in html and "R$ 771,00" in html


def test_hoje_mostra_total_previsto_e_contato_direto_com_o_numero_do_cliente(cliente, base_cobrancas):
    entrar(cliente)
    base_cobrancas.clientes[0] = {**base_cobrancas.clientes[0], "telefone": "(11) 98888-7777", "whatsapp": ""}
    html = cliente.get("/cobrancas?aba=hoje").text
    assert "Para cobrar" in html and "Total previsto" in html and "R$ 204,00" in html
    assert 'href="tel:+5511988887777"' in html and 'href="https://wa.me/5511988887777"' in html


def test_cliente_sem_numero_valido_nao_mostra_botoes_de_contato(cliente, base_cobrancas):
    entrar(cliente)
    html = cliente.get("/cobrancas?aba=hoje").text
    assert "tel:+" not in html and "wa.me/" not in html


def test_proximas_cobranças_agrupam_por_dia_e_a_janela_muda_o_conteudo(cliente, base_cobrancas):
    entrar(cliente)
    padrao = cliente.get("/cobrancas?aba=proximos").text
    assert 'id="dia-2026-10-10"' in padrao and 'id="dia-2026-10-14"' in padrao and "30/10/2026" not in padrao
    assert "Período: <b>Próximos 7 dias</b>" in padrao and 'class="filtro-col"' in padrao
    trinta = cliente.get("/cobrancas?aba=proximos&dias=30").text
    assert 'id="dia-2026-10-30"' in trinta and "30/10/2026" in trinta
    assert cliente.get("/cobrancas?aba=proximos&dias=9").text == padrao  # janela inválida volta para 7


def test_proximas_cobrancas_no_desenho_do_cell_pag_com_faixa_de_dias_e_cartoes(cliente, base_cobrancas):
    entrar(cliente)
    html = cliente.get("/cobrancas?aba=proximos&dias=14").text
    # janela como pílulas, três cartões de resumo, faixa de dias com o total de cada dia
    assert 'aria-current="true"' in html and "Período: <b>Próximos 14 dias</b>" in html
    assert "Cobranças previstas" in html and "Valor total" in html and "Dias com cobrança" in html
    assert 'data-faixa-dias' in html and 'data-dia="dia-2026-10-10"' in html and 'data-dia="todos"' in html
    assert 'class="dia-cabecalho"' in html and "em 3 dias" in html
    # linha com avatar de iniciais e botão Negociar, além de Cancelar
    assert 'class="avatar" aria-hidden="true">' in html
    assert 'href="/cobrancas/p1/negociar"' in html and 'href="/cobrancas/p1/cancelar"' in html
    assert "proximas_cobrancas.js" in html


def test_hoje_no_desenho_do_cell_pag_com_data_por_extenso_kpis_e_cartoes(cliente, base_cobrancas):
    entrar(cliente)
    html = cliente.get("/cobrancas?aba=hoje").text
    assert "quarta-feira, 7 de outubro de 2026" in html and 'class="cobrar-data"' in html
    assert "Atrasados" in html and 'class="cobrar-cartao"' in html
    assert "vence <span class=\"mono\">07/10/2026</span>" in html
    assert 'class="cobrar-acoes"' in html and "Registrar pagamento" in html and 'href="/cobrancas/h1/pagar"' in html
