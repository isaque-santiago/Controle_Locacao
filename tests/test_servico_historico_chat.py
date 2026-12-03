"""Serviço de aplicar o histórico no financeiro (src/services/historico_chat.py): normaliza os ajustes e chama a RPC.
Banco isolado por mock do repositório."""

from unittest.mock import patch

import pytest

from src.services import historico_chat as servico

REPO = "src.services.historico_chat.repositorio"


def _linha(**extra):
    return {"id": "r1", "fonte": "chat_financeiro", "tipo": "despesa", "situacao": "nova", "data": "2026-10-10", "resumo": "Despesa", **extra}


class TestAAplicar:
    def test_filtra_nova_e_diverge_dos_tipos_aplicaveis(self):
        linhas = [
            _linha(id="1", tipo="despesa", situacao="nova"),
            _linha(id="2", tipo="despesa", situacao="ja_existe"),
            _linha(id="3", tipo="multa", situacao="nova"),  # tipo sem RPC de aplicar
            _linha(id="4", tipo="cliente", situacao="diverge"),
            _linha(id="5", tipo="despesa", situacao="descartada"),
        ]
        with patch(REPO) as repo:
            repo.conferencia.return_value = {"linhas": linhas}
            resultado = servico.a_aplicar()
        assert {x["id"] for x in resultado} == {"1", "4"}

    def test_repassa_a_fonte(self):
        with patch(REPO) as repo:
            repo.conferencia.return_value = {"linhas": []}
            servico.a_aplicar("chat_financeiro")
        repo.conferencia.assert_called_once_with("chat_financeiro")

    def test_acrescenta_rotulos_para_a_tela(self):
        with patch(REPO) as repo:
            repo.conferencia.return_value = {"linhas": [_linha(tipo="cliente", situacao="diverge", data="2026-10-05")]}
            resultado = servico.a_aplicar()
        assert len(resultado) == 1
        linha = resultado[0]
        assert linha["fonte_nome"] == "Acompanhamento Financeiro" and linha["tipo_nome"] == "Cliente" and linha["situacao_nome"] == "Diverge"
        assert linha["data_br"] == "05/10/2026"


class TestAplicar:
    def test_sem_ajuste_chama_a_rpc_com_none(self):
        with patch(REPO) as repo:
            repo.aplicar.return_value = {"resumo": "Despesa aplicada"}
            resultado = servico.aplicar("r1", "")
        repo.aplicar.assert_called_once_with("r1", None)
        assert resultado == {"resumo": "Despesa aplicada"}

    def test_com_ajuste_normaliza_antes_de_chamar(self):
        with patch(REPO) as repo:
            repo.aplicar.return_value = {"resumo": "ok"}
            servico.aplicar("r1", '{"valor": "150.00", "placa": "abc-1d23"}')
        repo.aplicar.assert_called_once_with("r1", {"valor": "150.00", "placa": "ABC1D23"})

    def test_ajuste_invalido_nao_chama_a_rpc(self):
        with patch(REPO) as repo:
            with pytest.raises(ValueError, match="JSON de objeto"):
                servico.aplicar("r1", "{nao e json}")
        repo.aplicar.assert_not_called()
