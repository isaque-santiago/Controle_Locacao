"""Testes de src/consultar_pix_cora.py: códigos de saída da rodada agendada."""

import json
from contextlib import contextmanager
from types import SimpleNamespace

import pytest

from src import consultar_pix_cora as script
from src.services.autenticacao import CredenciaisInvalidas
from src.services.cora import CoraConfiguracaoInvalida


@pytest.fixture
def ambiente(monkeypatch):
    chamadas = SimpleNamespace(executou=0)

    monkeypatch.setattr(script, "get_servico_cora", lambda: ("cora-robo@exemplo.com", "s"))
    monkeypatch.setattr(script, "get_cora", lambda: {
        "url_token": "https://t", "url_extrato": "https://e", "client_id": "c",
        "certificado": "/cert.pem", "chave": "/chave.key",
    })
    monkeypatch.setattr(script, "ServicoAutenticacao", lambda: SimpleNamespace(entrar=lambda e, s: SimpleNamespace(access_token="tok")))
    monkeypatch.setattr(script.db, "criar_cliente_autenticado", lambda token: object())

    @contextmanager
    def usar_cliente(cliente):
        yield cliente

    monkeypatch.setattr(script.db, "usar_cliente", usar_cliente)

    fechou = []
    cliente_falso = SimpleNamespace(fechar=lambda: fechou.append(True))
    monkeypatch.setattr(script, "ClienteCora", lambda *a, **k: cliente_falso)
    chamadas.fechou = fechou

    def executar(cora, hoje):
        chamadas.executou += 1
        return {"processados": 0, "baixados": 0, "baixados_parcial": 0, "ignorados": 0, "repetidos": 0}

    monkeypatch.setattr(script, "executar", executar)
    return chamadas


def test_rodada_ok_imprime_o_resumo_e_fecha_o_cliente(ambiente, capsys):
    assert script.principal() == 0
    assert json.loads(capsys.readouterr().out) == {
        "processados": 0, "baixados": 0, "baixados_parcial": 0, "ignorados": 0, "repetidos": 0}
    assert ambiente.executou == 1 and ambiente.fechou == [True]


def test_usuario_de_servico_sem_configuracao(ambiente, monkeypatch):
    def falta():
        raise RuntimeError("faltam SERVICO_CORA_EMAIL")
    monkeypatch.setattr(script, "get_servico_cora", falta)
    assert script.principal() == 2 and ambiente.executou == 0


def test_login_recusado(ambiente, monkeypatch):
    def recusa(e, s):
        raise CredenciaisInvalidas()
    monkeypatch.setattr(script, "ServicoAutenticacao", lambda: SimpleNamespace(entrar=recusa))
    assert script.principal() == 2 and ambiente.executou == 0


def test_cora_sem_configuracao(ambiente, monkeypatch):
    def falta():
        raise RuntimeError("faltam CORA_URL_EXTRATO")
    monkeypatch.setattr(script, "get_cora", falta)
    assert script.principal() == 2 and ambiente.executou == 0


def test_certificado_recusado(ambiente, monkeypatch):
    def executar(cora, hoje):
        raise CoraConfiguracaoInvalida("O Cora recusou o certificado/client_id ao pedir o token.")
    monkeypatch.setattr(script, "executar", executar)
    assert script.principal() == 2


def test_erro_inesperado_sai_com_1(ambiente, monkeypatch):
    def executar(cora, hoje):
        raise ValueError("boom")
    monkeypatch.setattr(script, "executar", executar)
    assert script.principal() == 1
