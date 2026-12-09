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
    assert regras.resumo_da_aba("proximos", [{"saldo": "10"}]) is None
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
