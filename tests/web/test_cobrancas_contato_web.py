"""Registrar contato e promessa de pagamento na tela de Cobranças (dono). Hoje, nos testes, é 07/10/2026."""

from datetime import date
from decimal import Decimal

from tests.web.conftest import csrf_da_sessao, entrar

HX = {"HX-Request": "true"}


def _dados(token, **extra):
    base = {"csrf_token": token, "tipo": "whatsapp", "resultado": "promessa", "promessa_para": "2026-10-12", "nota": "Pediu para pagar sexta"}
    return {**base, **extra}


def test_lista_oferece_contato_em_hoje_e_atrasadas_com_o_selo_da_promessa(cliente, base_cobrancas):
    entrar(cliente)
    assert 'hx-get="/cobrancas/h1/contato"' in cliente.get("/cobrancas?aba=hoje").text
    assert 'hx-get="/cobrancas/a1/contato"' in cliente.get("/cobrancas?aba=atrasadas").text
    assert "/contato" not in cliente.get("/cobrancas?aba=proximos").text


def test_promessa_vigente_aparece_como_selo_na_linha_do_contrato(cliente, base_cobrancas):
    entrar(cliente)
    base_cobrancas.promessas = [{
        "contrato_id": "k1", "resultado": "promessa", "promessa_para": date(2026, 10, 7),
        "criado_em": "2026-10-05T12:00:00+00:00",
    }]
    html = cliente.get("/cobrancas?aba=hoje").text
    assert "Promete pagar hoje" in html


def test_promessa_quebrada_aparece_como_selo_vermelho(cliente, base_cobrancas):
    entrar(cliente)
    base_cobrancas.promessas = [{
        "contrato_id": "k1", "resultado": "promessa", "promessa_para": date(2026, 10, 3),
        "criado_em": "2026-10-01T12:00:00+00:00",
    }]
    assert "Promessa quebrada" in cliente.get("/cobrancas?aba=hoje").text


def test_formulario_do_contato_abre_em_dialogo_e_em_pagina(cliente, base_cobrancas):
    entrar(cliente)
    dialogo = cliente.get("/cobrancas/h1/contato", headers=HX).text
    assert 'id="f-promessa-contato"' in dialogo and 'name="promessa_para"' in dialogo and "Prometeu pagar" in dialogo
    pagina = cliente.get("/cobrancas/h1/contato").text
    assert 'id="form-contato"' in pagina


def test_registrar_promessa_grava_e_volta_para_a_aba(cliente, base_cobrancas, acoes_cobrancas_falsas):
    entrar(cliente)
    resposta = cliente.post("/cobrancas/h1/contato", data=_dados(csrf_da_sessao(cliente)), headers=HX)
    assert resposta.headers["HX-Redirect"] == "/cobrancas?aba=hoje"
    cobranca_id, dados = acoes_cobrancas_falsas.contatos[0]
    assert cobranca_id == "h1"
    assert dados == {"tipo": "whatsapp", "resultado": "promessa", "promessa_para": date(2026, 10, 12), "nota": "Pediu para pagar sexta"}


def test_promessa_sem_data_ou_no_passado_mostra_o_erro_sem_gravar(cliente, base_cobrancas, acoes_cobrancas_falsas):
    entrar(cliente)
    token = csrf_da_sessao(cliente)
    sem_data = cliente.post("/cobrancas/h1/contato", data=_dados(token, promessa_para=""), headers=HX)
    assert sem_data.status_code == 422 and "Informe até quando" in sem_data.text
    passada = cliente.post("/cobrancas/h1/contato", data=_dados(token, promessa_para="2026-10-01"), headers=HX)
    assert passada.status_code == 422 and "não pode estar no passado" in passada.text
    assert acoes_cobrancas_falsas.contatos == []


def test_contato_sem_promessa_nao_leva_data(cliente, base_cobrancas, acoes_cobrancas_falsas):
    entrar(cliente)
    cliente.post("/cobrancas/h1/contato", data=_dados(csrf_da_sessao(cliente), resultado="sem_resposta"), headers=HX)
    assert acoes_cobrancas_falsas.contatos[0][1]["promessa_para"] is None


def test_cobranca_paga_ou_inexistente_nao_registra_contato(cliente, base_cobrancas):
    entrar(cliente)
    assert cliente.get("/cobrancas/g1/contato", headers=HX).status_code == 404  # paga
    assert cliente.get("/cobrancas/nao-existe/contato", headers=HX).status_code == 404
