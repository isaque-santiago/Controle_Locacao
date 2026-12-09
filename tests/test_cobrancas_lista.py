"""Regras puras da página Cobranças (src/domain/cobrancas_lista.py)."""

from datetime import date

from src.domain import cobrancas_lista as regras

HOJE = date(2026, 10, 7)


def _c(id_, situacao, vencimento, **extra):
    return {"id": id_, "situacao": situacao, "vencimento": vencimento, **extra}


def test_aba_invalida_ou_ausente_abre_em_hoje():
    assert regras.aba_valida(None) == "hoje"
    assert regras.aba_valida("xyz") == "hoje"
    assert regras.aba_valida("pagas") == "pagas"


def test_classificar_separa_as_quatro_abas():
    linhas = [
        _c("hoje", "aberta", "2026-10-07"),
        _c("atraso", "atrasada", "2026-10-01"),
        _c("prox", "aberta", "2026-10-14"),
        _c("limite", "aberta", "2026-10-15"),
        _c("paga", "paga", "2026-09-01"),
        _c("cancelada", "cancelada", "2026-10-07"),
    ]
    abas = regras.classificar(linhas, HOJE)
    assert [c["id"] for c in abas["hoje"]] == ["hoje"]
    assert [c["id"] for c in abas["atrasadas"]] == ["atraso"]
    assert [c["id"] for c in abas["proximos"]] == ["prox"]  # 15/10 já passa de 7 dias
    assert [c["id"] for c in abas["pagas"]] == ["paga"]


def test_ordenar_pagas_pelo_pagamento_mais_recente_e_demais_pelo_vencimento():
    pagas = [_c("a", "paga", "2026-09-01", pago_em="2026-09-02"), _c("b", "paga", "2026-08-01", pago_em="2026-09-20"),
             _c("c", "paga", "2026-07-01", pago_em=None)]
    assert [c["id"] for c in regras.ordenar("pagas", pagas)] == ["b", "a", "c"]
    abertas = [_c("x", "atrasada", "2026-10-01"), _c("y", "atrasada", "2026-09-01")]
    assert [c["id"] for c in regras.ordenar("atrasadas", abertas)] == ["y", "x"]


def test_montar_pagina_limita_ao_intervalo_valido():
    linhas = [{"id": i} for i in range(23)]
    itens, recorte = regras.montar_pagina(linhas, 3)
    assert len(itens) == 3 and recorte.total == 23 and recorte.total_paginas == 3
    itens, recorte = regras.montar_pagina(linhas, 99)
    assert recorte.pagina == 3 and itens[0]["id"] == 20
    assert regras.montar_pagina([], 1)[1].total == 0


def test_filtrar_por_busca_acha_cliente_e_placa_com_ou_sem_hifen():
    linhas = [
        {"cliente": "Ana Souza", "placa": "BRA2E19"},
        {"cliente": "Bruno Lima", "placa": "QRS4T21"},
        {"cliente": None, "placa": None},
    ]
    assert regras.filtrar_por_busca(linhas, "bruno") == [linhas[1]]
    assert regras.filtrar_por_busca(linhas, "bra-2e") == [linhas[0]]
    assert regras.filtrar_por_busca(linhas, "  ") == linhas
    assert regras.filtrar_por_busca(linhas, None) == linhas
    assert regras.filtrar_por_busca(linhas, "nada") == []


def test_resumo_de_atrasadas_soma_original_encargos_e_total():
    linhas = [
        {"saldo": "100.00", "encargos": {"encargos": "10.00", "total": "110.00"}},
        {"saldo": "50.50", "encargos": {"encargos": "4.50", "total": "55.00"}},
    ]
    resumo = regras.resumo_da_aba("atrasadas", linhas)
    assert resumo == {
        "quantidade": 2,
        "original": regras.Decimal("150.50"),
        "encargos": regras.Decimal("14.50"),
        "total": regras.Decimal("165.00"),
    }


def test_resumo_de_hoje_soma_so_o_total_previsto():
    resumo = regras.resumo_da_aba("hoje", [{"saldo": "120.00"}, {"saldo": "30.00"}])
    assert resumo == {"quantidade": 2, "total": regras.Decimal("150.00")}


def test_resumo_vazio_e_outras_abas_sem_resumo():
    assert regras.resumo_da_aba("hoje", []) == {"quantidade": 0, "total": regras.Decimal("0.00")}
    assert regras.resumo_da_aba("proximos", [{"saldo": "10"}]) == {"quantidade": 1, "total": regras.Decimal("10")}
    assert regras.resumo_da_aba("pagas", []) is None


def test_links_de_contato_usam_numero_normalizado_e_caem_para_o_outro_campo():
    links = regras.links_de_contato("(11) 98888-7777", "")
    assert links == {"ligar": "tel:+5511988887777", "whatsapp": "https://wa.me/5511988887777"}
    # WhatsApp vazio: a conversa usa o telefone
    assert regras.links_de_contato("(21) 97777-0000", None)["whatsapp"] == "https://wa.me/5521977770000"
    # telefone fixo (não recebe WhatsApp) com WhatsApp válido: a ligação cai para o WhatsApp
    links = regras.links_de_contato("(11) 3333-4444", "(11) 98888-7777")
    assert links["ligar"] == "tel:+5511988887777"
    assert links["whatsapp"] == "https://wa.me/5511988887777"


def test_links_de_contato_sem_numero_valido_ficam_vazios():
    assert regras.links_de_contato("", None) == {"ligar": None, "whatsapp": None}
    assert regras.links_de_contato("123", "abc") == {"ligar": None, "whatsapp": None}


def test_janela_valida_aceita_7_14_30_e_cai_para_7():
    assert [regras.janela_valida(v) for v in ("7", "14", "30")] == [7, 14, 30]
    assert [regras.janela_valida(v) for v in (None, "", "9", "abc", "60")] == [7, 7, 7, 7, 7]


def test_proximas_na_janela_exclui_hoje_pagas_e_alem_da_janela():
    linhas = [
        _c("a", "aberta", "2026-10-07"),  # hoje: fora
        _c("b", "aberta", "2026-10-10"),  # 3 dias
        _c("c", "aberta", "2026-10-21"),  # 14 dias: só na janela de 14 e 30
        _c("d", "paga", "2026-10-12"),  # paga: fora
        _c("e", "aberta", "2026-11-06"),  # 30 dias: só na janela de 30
    ]
    assert [c["id"] for c in regras.proximas_na_janela(linhas, HOJE, 7)] == ["b"]
    assert [c["id"] for c in regras.proximas_na_janela(linhas, HOJE, 14)] == ["b", "c"]
    assert [c["id"] for c in regras.proximas_na_janela(linhas, HOJE, 30)] == ["b", "c", "e"]


def test_agrupar_por_dia_ordena_por_data_e_soma_cada_dia():
    linhas = [
        _c("x", "aberta", "2026-10-12", saldo="50.00"),
        _c("y", "aberta", "2026-10-10", saldo="100.00"),
        _c("z", "aberta", "2026-10-12", saldo="25.50"),
    ]
    grupos = regras.agrupar_por_dia(linhas)
    assert [g["id"] for g in grupos] == ["dia-2026-10-10", "dia-2026-10-12"]
    assert grupos[0]["total"] == regras.Decimal("100.00") and grupos[0]["dia_da_semana"] == "sábado"
    assert [c["id"] for c in grupos[1]["itens"]] == ["x", "z"] and grupos[1]["total"] == regras.Decimal("75.50")


def test_iniciais_usam_primeira_e_ultima_palavra_e_tratam_nome_vazio():
    assert regras.iniciais("João da Silva Ferreira") == "JF"
    assert regras.iniciais("maria") == "MA"
    assert regras.iniciais("  Ana   Souza ") == "AS"
    assert regras.iniciais(None) == "?" and regras.iniciais("") == "?"
    assert regras.iniciais("Cabeça (Júnior)") == "CJ"
    assert regras.iniciais("(11) 99999") == "?"


def test_data_por_extenso_no_padrao_pt_br():
    assert regras.data_por_extenso(date(2026, 10, 7)) == "quarta-feira, 7 de outubro de 2026"
    assert regras.data_por_extenso(date(2026, 12, 9)) == "quarta-feira, 9 de dezembro de 2026"
