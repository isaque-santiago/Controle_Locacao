"""Acordo com o locatário (perdão de encargos e nova data) na tela de Cobranças. Hoje, nos testes, é 07/10/2026."""

from decimal import Decimal

from tests.web.conftest import csrf_da_sessao, entrar

HX = {"HX-Request": "true"}


def _cobranca(base, id_):
    return next(c for c in base.cobrancas if c["id"] == id_)


def _acordo(id_, cobranca_id, tipo, criado_em="2026-10-05T12:00:00+00:00", **extra):
    return {"id": id_, "cobranca_id": cobranca_id, "tipo": tipo, "criado_em": criado_em, "desfeito_em": None, **extra}


def test_linha_oferece_negociar_e_formulario_abre_em_dialogo_e_pagina(cliente, base_cobrancas):
    entrar(cliente)
    assert 'hx-get="/cobrancas/a1/negociar"' in cliente.get("/cobrancas?aba=atrasadas").text
    dialogo = cliente.get("/cobrancas/a1/negociar", headers=HX).text
    assert 'id="f-encargos-perdoados"' in dialogo and 'id="f-nova-data"' in dialogo
    assert 'id="form-negociar"' in cliente.get("/cobrancas/a1/negociar").text


def test_perdao_grava_o_valor_e_volta_para_a_aba(cliente, base_cobrancas, acoes_cobrancas_falsas):
    entrar(cliente)
    resposta = cliente.post("/cobrancas/a1/negociar", data={
        "csrf_token": csrf_da_sessao(cliente), "tipo": "perdao_encargos", "encargos_perdoados": "20,00", "nota": "Combinado",
    }, headers=HX)
    assert resposta.headers["HX-Redirect"] == "/cobrancas?aba=atrasadas"
    cobranca_id, dados = acoes_cobrancas_falsas.acordos[0]
    assert cobranca_id == "a1" and dados["tipo"] == "perdao_encargos" and dados["encargos_perdoados"] == Decimal("20.00")


def test_perdao_acima_do_encargo_de_hoje_nao_grava(cliente, base_cobrancas, acoes_cobrancas_falsas):
    entrar(cliente)
    # 01/10 -> 6 dias: encargos de hoje R$ 57,00
    resposta = cliente.post("/cobrancas/a1/negociar", data={
        "csrf_token": csrf_da_sessao(cliente), "tipo": "perdao_encargos", "encargos_perdoados": "999,00",
    }, headers=HX)
    assert resposta.status_code == 422 and "não pode passar de R$ 57,00" in resposta.text
    assert acoes_cobrancas_falsas.acordos == []


def test_nova_data_precisa_ser_depois_do_vencimento(cliente, base_cobrancas, acoes_cobrancas_falsas):
    entrar(cliente)
    resposta = cliente.post("/cobrancas/a1/negociar", data={
        "csrf_token": csrf_da_sessao(cliente), "tipo": "nova_data", "nova_data": "2026-09-01",
    }, headers=HX)
    assert resposta.status_code == 422 and "depois do vencimento atual" in resposta.text
    assert acoes_cobrancas_falsas.acordos == []


def test_perdao_abate_o_encargo_mostrado_na_tela(cliente, base_cobrancas):
    entrar(cliente)
    _cobranca(base_cobrancas, "a1")["encargos_perdoados"] = Decimal("20")
    base_cobrancas.acordos = [_acordo("ac1", "a1", "perdao_encargos", encargos_perdoados=Decimal("20"))]
    html = cliente.get("/cobrancas?aba=atrasadas").text
    # 01/10: encargos 57 - 20 = 37; total 337 - 20 = 317
    assert "R$ 37,00" in html and "R$ 317,00" in html
    assert "Perdão de R$ 20,00 dos encargos" in html
    assert "Desfazer acordo" in html


def test_desfazer_so_aparece_sem_pagamento_e_chama_a_acao(cliente, base_cobrancas, acoes_cobrancas_falsas):
    entrar(cliente)
    base_cobrancas.acordos = [_acordo("ac1", "a1", "perdao_encargos", encargos_perdoados=Decimal("20"))]
    _cobranca(base_cobrancas, "a1")["valor_pago"] = Decimal("50")
    assert "Desfazer acordo" not in cliente.get("/cobrancas?aba=atrasadas").text
    resposta = cliente.post("/cobrancas/acordos/ac1/desfazer", data={"csrf_token": csrf_da_sessao(cliente)})
    assert resposta.status_code in (200, 303)
    assert acoes_cobrancas_falsas.acordos_desfeitos == ["ac1"]


def test_acordo_desfeito_nao_aparece_mais(cliente, base_cobrancas):
    entrar(cliente)
    base_cobrancas.acordos = [_acordo("ac1", "a1", "perdao_encargos", encargos_perdoados=Decimal("20"), desfeito_em="2026-10-06T10:00:00+00:00")]
    html = cliente.get("/cobrancas?aba=atrasadas").text
    assert "Perdão de R$ 20,00" not in html and "R$ 57,00" in html


def test_nova_data_grava_a_data_e_volta_para_a_aba_certa(cliente, base_cobrancas, acoes_cobrancas_falsas):
    from datetime import date

    entrar(cliente)
    resposta = cliente.post("/cobrancas/a1/negociar", data={
        "csrf_token": csrf_da_sessao(cliente), "tipo": "nova_data", "nova_data": "2026-10-15",
    }, headers=HX)
    # a nova data é futura: a cobrança deixa de estar atrasada e volta para Próximas cobranças
    assert resposta.headers["HX-Redirect"] == "/cobrancas?aba=proximos"
    cobranca_id, dados = acoes_cobrancas_falsas.acordos[0]
    assert cobranca_id == "a1" and dados["nova_data"] == date(2026, 10, 15) and dados["encargos_perdoados"] is None
