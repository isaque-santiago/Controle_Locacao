"""Testes de src/domain/extrato_cora.py (leitura do extrato do Cora, sem rede)."""

from datetime import date
from decimal import Decimal

import pytest

from src.domain.extrato_cora import PixRecebido, interpretar_extrato, interpretar_lancamento

PIX_RECEBIDO = {
    "id": "ent_abc123",
    "type": "CREDIT",
    "amount": 30000,
    "createdAt": "2026-12-01T09:00:00+00",
    "transaction": {
        "id": "trx_xyz789",
        "type": "PIX",
        "description": "Pix recebido",
        "counterParty": {"name": "Isaque Santiago Costa", "identity": "11122233344"},
    },
}


class TestInterpretarLancamento:
    def test_pix_recebido(self):
        r = interpretar_lancamento(PIX_RECEBIDO)
        assert r == PixRecebido(
            cora_entry_id="ent_abc123", cpf_pagador="11122233344", nome_pagador="Isaque Santiago Costa",
            valor=Decimal("300.00"), data=date(2026, 12, 1), bruto=PIX_RECEBIDO,
        )

    def test_debito_e_ignorado(self):
        lancamento = dict(PIX_RECEBIDO, type="DEBIT")
        assert interpretar_lancamento(lancamento) is None

    def test_transferencia_comum_e_ignorada(self):
        lancamento = dict(PIX_RECEBIDO, transaction=dict(PIX_RECEBIDO["transaction"], type="TRANSFER"))
        assert interpretar_lancamento(lancamento) is None

    def test_boleto_pago_e_ignorado(self):
        lancamento = dict(PIX_RECEBIDO, transaction=dict(PIX_RECEBIDO["transaction"], type="BOLETO"))
        assert interpretar_lancamento(lancamento) is None

    def test_cpf_com_pontuacao_vira_so_digitos(self):
        lancamento = dict(PIX_RECEBIDO, transaction=dict(
            PIX_RECEBIDO["transaction"],
            counterParty={"name": "Isaque Santiago Costa", "identity": "111.222.333-44"}))
        assert interpretar_lancamento(lancamento).cpf_pagador == "11122233344"

    def test_credito_pix_sem_contraparte_levanta_erro(self):
        lancamento = dict(PIX_RECEBIDO, transaction=dict(PIX_RECEBIDO["transaction"], counterParty=None))
        with pytest.raises(ValueError, match="CPF ou nome"):
            interpretar_lancamento(lancamento)

    def test_credito_pix_sem_valor_levanta_erro(self):
        lancamento = dict(PIX_RECEBIDO)
        del lancamento["amount"]
        with pytest.raises(ValueError, match="sem id, valor ou contraparte"):
            interpretar_lancamento(lancamento)

    def test_credito_pix_sem_id_levanta_erro(self):
        lancamento = dict(PIX_RECEBIDO)
        del lancamento["id"]
        with pytest.raises(ValueError, match="sem id, valor ou contraparte"):
            interpretar_lancamento(lancamento)

    def test_data_fora_do_formato_levanta_erro(self):
        lancamento = dict(PIX_RECEBIDO, createdAt="01/12/2026")
        with pytest.raises(ValueError, match="fora do formato"):
            interpretar_lancamento(lancamento)

    def test_nao_e_um_objeto(self):
        with pytest.raises(ValueError, match="não é um objeto"):
            interpretar_lancamento("não é um dict")


class TestInterpretarExtrato:
    def test_so_os_pix_recebidos_entram(self):
        resposta = {"entries": [
            PIX_RECEBIDO,
            dict(PIX_RECEBIDO, id="ent_debito", type="DEBIT"),
            dict(PIX_RECEBIDO, id="ent_pix2", amount=15050),
        ]}
        r = interpretar_extrato(resposta)
        assert [p.cora_entry_id for p in r] == ["ent_abc123", "ent_pix2"]
        assert r[1].valor == Decimal("150.50")

    def test_sem_entries_levanta_erro(self):
        with pytest.raises(ValueError, match="entries"):
            interpretar_extrato({})
