"""Testes de src/services/cora.py com transporte falso: nenhum teste chama o Cora de verdade."""

from datetime import date

import httpx
import pytest

from src.services.cora import ClienteCora, CoraConfiguracaoInvalida, CoraIndisponivel, CoraRecusou

URL_TOKEN = "https://matls-clients.api.stage.cora.com.br/token"
URL_EXTRATO = "https://matls-clients.api.stage.cora.com.br/bank-statement/statement"


def _cliente(manipulador):
    return ClienteCora(URL_TOKEN, URL_EXTRATO, "client-123", transporte=httpx.MockTransport(manipulador))


def _resposta_token(expira_em=86400):
    return httpx.Response(200, json={"access_token": "token-abc", "token_type": "Bearer", "expires_in": expira_em})


def test_consulta_pede_token_e_depois_consulta_o_extrato():
    chamadas = []

    def tratar(req):
        chamadas.append(req.url.path)
        if req.url.path.endswith("/token"):
            assert req.headers["content-type"] == "application/x-www-form-urlencoded"
            assert "client_id=client-123" in req.content.decode()
            return _resposta_token()
        assert req.headers["authorization"] == "Bearer token-abc"
        assert req.url.params["start"] == "2026-12-01" and req.url.params["end"] == "2026-12-02"
        return httpx.Response(200, json={"entries": []})

    r = _cliente(tratar).consultar_extrato(date(2026, 12, 1), date(2026, 12, 2))
    assert r == {"entries": []}
    assert chamadas == ["/token", "/bank-statement/statement"]


def test_token_e_reaproveitado_entre_consultas():
    pedidos_de_token = []

    def tratar(req):
        if req.url.path.endswith("/token"):
            pedidos_de_token.append(1)
            return _resposta_token()
        return httpx.Response(200, json={"entries": []})

    cliente = _cliente(tratar)
    cliente.consultar_extrato(date(2026, 12, 1), date(2026, 12, 2))
    cliente.consultar_extrato(date(2026, 12, 2), date(2026, 12, 3))
    assert len(pedidos_de_token) == 1


def test_token_expirado_e_pedido_de_novo():
    pedidos_de_token = []

    def tratar(req):
        if req.url.path.endswith("/token"):
            pedidos_de_token.append(1)
            return _resposta_token(expira_em=0)  # já nasce "vencido" (margem de 60s)
        return httpx.Response(200, json={"entries": []})

    cliente = _cliente(tratar)
    cliente.consultar_extrato(date(2026, 12, 1), date(2026, 12, 2))
    cliente.consultar_extrato(date(2026, 12, 2), date(2026, 12, 3))
    assert len(pedidos_de_token) == 2


def test_401_na_consulta_pede_novo_token_uma_vez():
    tokens_pedidos = []
    tentativas_de_consulta = []

    def tratar(req):
        if req.url.path.endswith("/token"):
            tokens_pedidos.append(1)
            return _resposta_token()
        tentativas_de_consulta.append(1)
        if len(tentativas_de_consulta) == 1:
            return httpx.Response(401)
        return httpx.Response(200, json={"entries": []})

    r = _cliente(tratar).consultar_extrato(date(2026, 12, 1), date(2026, 12, 2))
    assert r == {"entries": []}
    assert len(tokens_pedidos) == 2 and len(tentativas_de_consulta) == 2


def test_401_duas_vezes_seguidas_e_configuracao_invalida():
    def tratar(req):
        if req.url.path.endswith("/token"):
            return _resposta_token()
        return httpx.Response(401)

    with pytest.raises(CoraConfiguracaoInvalida):
        _cliente(tratar).consultar_extrato(date(2026, 12, 1), date(2026, 12, 2))


def test_token_recusado_e_configuracao_invalida():
    def tratar(req):
        assert req.url.path.endswith("/token")
        return httpx.Response(403)

    with pytest.raises(CoraConfiguracaoInvalida):
        _cliente(tratar).consultar_extrato(date(2026, 12, 1), date(2026, 12, 2))


@pytest.mark.parametrize("status", [500, 502, 503])
def test_erro_de_servidor_e_indisponibilidade(status):
    def tratar(req):
        if req.url.path.endswith("/token"):
            return _resposta_token()
        return httpx.Response(status)

    with pytest.raises(CoraIndisponivel):
        _cliente(tratar).consultar_extrato(date(2026, 12, 1), date(2026, 12, 2))


def test_429_e_indisponibilidade():
    def tratar(req):
        if req.url.path.endswith("/token"):
            return _resposta_token()
        return httpx.Response(429)

    with pytest.raises(CoraIndisponivel, match="mais devagar"):
        _cliente(tratar).consultar_extrato(date(2026, 12, 1), date(2026, 12, 2))


def test_400_e_recusa_da_consulta():
    def tratar(req):
        if req.url.path.endswith("/token"):
            return _resposta_token()
        return httpx.Response(400, json={"message": "day out of range"})

    with pytest.raises(CoraRecusou):
        _cliente(tratar).consultar_extrato(date(2026, 12, 1), date(2026, 12, 2))


def test_rede_fora_do_ar_e_indisponibilidade():
    def tratar(req):
        raise httpx.ConnectError("conexão recusada", request=req)

    with pytest.raises(CoraIndisponivel):
        _cliente(tratar).consultar_extrato(date(2026, 12, 1), date(2026, 12, 2))
