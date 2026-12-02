"""Testes das variáveis de ambiente da verificação de Pix pelo Cora em src/config.py (seção 25 do plano)."""

import pytest

from src import config


def _ambiente(monkeypatch, valores):
    monkeypatch.setattr(config, "_ler", lambda nome: valores.get(nome))


def test_cora_completo(monkeypatch):
    _ambiente(monkeypatch, {
        "CORA_URL_TOKEN": "https://matls-clients.api.stage.cora.com.br/token/",
        "CORA_URL_EXTRATO": "https://matls-clients.api.stage.cora.com.br/bank-statement/statement",
        "CORA_CLIENT_ID": "client-123",
        "CORA_CERTIFICADO_PATH": "/segredos/certificate.pem",
        "CORA_CHAVE_PATH": "/segredos/private-key.key",
    })
    assert config.get_cora() == {
        "url_token": "https://matls-clients.api.stage.cora.com.br/token",
        "url_extrato": "https://matls-clients.api.stage.cora.com.br/bank-statement/statement",
        "client_id": "client-123",
        "certificado": "/segredos/certificate.pem",
        "chave": "/segredos/private-key.key",
    }


def test_cora_incompleto_diz_o_que_falta(monkeypatch):
    _ambiente(monkeypatch, {"CORA_URL_TOKEN": "https://t", "CORA_CLIENT_ID": "c"})
    with pytest.raises(RuntimeError, match="CORA_URL_EXTRATO, CORA_CERTIFICADO, CORA_CHAVE"):
        config.get_cora()


def test_usuario_de_servico_do_cora(monkeypatch):
    _ambiente(monkeypatch, {"SERVICO_CORA_EMAIL": "cora-robo@exemplo.com", "SERVICO_CORA_SENHA": "s"})
    assert config.get_servico_cora() == ("cora-robo@exemplo.com", "s")
    _ambiente(monkeypatch, {"SERVICO_CORA_EMAIL": "cora-robo@exemplo.com"})
    with pytest.raises(RuntimeError):
        config.get_servico_cora()
