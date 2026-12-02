"""Testes de src/services/pix_cora_verificacao.py: tudo em memória (sem rede nem banco)."""

from datetime import date
from decimal import Decimal

import pytest

from src.services import pix_cora_verificacao as servico

HOJE = date(2026, 12, 2)
CLIENTE = {"id": "a1", "cpf": "11122233344", "nome": "Isaque Santiago Costa"}
COBRANCA_ABERTA = {"id": "c1", "cliente_id": "a1", "saldo": "300.00", "vencimento": "2026-12-01"}


def _lancamento(entry_id, valor_centavos, cpf="11122233344", nome="Isaque Santiago Costa", tipo="PIX", tipo_lanc="CREDIT"):
    return {
        "id": entry_id, "type": tipo_lanc, "amount": valor_centavos, "createdAt": "2026-12-02T09:00:00+00",
        "transaction": {"id": f"trx_{entry_id}", "type": tipo, "description": "Pix",
                         "counterParty": {"name": nome, "identity": cpf}},
    }


class _CoraFalso:
    """Devolve uma lista fixa de páginas (cada uma uma resposta de /bank-statement/statement)."""

    def __init__(self, paginas: list):
        self._paginas = paginas
        self.chamadas = []

    def consultar_extrato(self, inicio, fim, *, pagina=1, por_pagina=500):
        self.chamadas.append((inicio, fim, pagina, por_pagina))
        indice = pagina - 1
        return self._paginas[indice] if indice < len(self._paginas) else {"entries": []}


class _RepoFalso:
    def __init__(self, bruto):
        self._bruto = bruto
        self.eventos_gravados = []
        self.rodadas = []
        self._por_entry_id = {}

    def dados(self):
        return self._bruto

    def registrar_evento(self, payload):
        entry_id = payload["cora_entry_id"]
        if entry_id in self._por_entry_id:
            existente = self._por_entry_id[entry_id]
            return {"gravado": False, "repetido": True, "evento_id": existente["evento_id"], "status": existente["status"]}
        status = "ignorado" if not payload["alocacoes"] else (
            "baixado_parcial" if Decimal(payload["valor_ignorado"]) > 0 else "baixado")
        resposta = {"gravado": True, "repetido": False, "evento_id": f"ev_{entry_id}", "status": status}
        self._por_entry_id[entry_id] = resposta
        self.eventos_gravados.append(payload)
        return resposta

    def registrar_rodada(self, estado, consulta_ate=None, resumo=None):
        self.rodadas.append({"estado": estado, "consulta_ate": consulta_ate, "resumo": resumo})


def _preparar(monkeypatch, bruto, cora_paginas):
    r = _RepoFalso(bruto)
    monkeypatch.setattr(servico, "repo", r)
    return r, _CoraFalso(cora_paginas)


class TestExecutar:
    def test_pix_que_fecha_com_a_cobranca_da_baixa(self, monkeypatch):
        bruto = {"clientes": [CLIENTE], "cobrancas": [COBRANCA_ABERTA], "ultima_consulta_ate": "2026-12-01"}
        r, cora = _preparar(monkeypatch, bruto, [{"entries": [_lancamento("ent1", 30000)]}])

        resumo = servico.executar(cora, HOJE, bruto=bruto)

        assert resumo == {"processados": 1, "baixados": 1, "baixados_parcial": 0, "ignorados": 0, "repetidos": 0}
        assert len(r.eventos_gravados) == 1
        evento = r.eventos_gravados[0]
        assert evento["cliente_id"] == "a1" and evento["alocacoes"] == [{"cobranca_id": "c1", "valor": "300.00"}]
        assert evento["valor_ignorado"] == "0.00"
        assert r.rodadas[-1]["estado"] == "ok" and r.rodadas[-1]["consulta_ate"] == HOJE

    def test_pix_sem_cliente_correspondente_e_ignorado(self, monkeypatch):
        bruto = {"clientes": [CLIENTE], "cobrancas": [COBRANCA_ABERTA], "ultima_consulta_ate": "2026-12-01"}
        r, cora = _preparar(monkeypatch, bruto, [{"entries": [_lancamento("ent1", 50000, cpf="99988877766", nome="Outra Pessoa")]}])

        resumo = servico.executar(cora, HOJE, bruto=bruto)

        assert resumo["ignorados"] == 1 and resumo["baixados"] == 0
        assert r.eventos_gravados[0]["cliente_id"] is None
        assert r.eventos_gravados[0]["valor_ignorado"] == "500.00"

    def test_pix_acima_do_saldo_da_baixa_parcial(self, monkeypatch):
        bruto = {"clientes": [CLIENTE], "cobrancas": [COBRANCA_ABERTA], "ultima_consulta_ate": "2026-12-01"}
        r, cora = _preparar(monkeypatch, bruto, [{"entries": [_lancamento("ent1", 50000)]}])  # R$ 500, cobrança de R$ 300

        resumo = servico.executar(cora, HOJE, bruto=bruto)

        assert resumo["baixados_parcial"] == 1
        assert r.eventos_gravados[0]["valor_ignorado"] == "200.00"

    def test_evento_repetido_nao_grava_de_novo(self, monkeypatch):
        bruto = {"clientes": [CLIENTE], "cobrancas": [COBRANCA_ABERTA], "ultima_consulta_ate": "2026-12-01"}
        r, cora = _preparar(monkeypatch, bruto, [{"entries": [_lancamento("ent1", 30000)]}])
        servico.executar(cora, HOJE, bruto=bruto)
        resumo2 = servico.executar(cora, HOJE, bruto=bruto)
        assert resumo2 == {"processados": 1, "baixados": 0, "baixados_parcial": 0, "ignorados": 0, "repetidos": 1}
        assert len(r.eventos_gravados) == 1  # só a primeira vez

    def test_pagina_cheia_busca_a_proxima(self, monkeypatch):
        bruto = {"clientes": [CLIENTE], "cobrancas": [COBRANCA_ABERTA], "ultima_consulta_ate": "2026-12-01"}
        pagina_1 = {"entries": [_lancamento(f"ent{i}", 1000) for i in range(servico.POR_PAGINA)]}
        pagina_2 = {"entries": [_lancamento("ent_ultimo", 1000)]}
        r, cora = _preparar(monkeypatch, bruto, [pagina_1, pagina_2])

        resumo = servico.executar(cora, HOJE, bruto=bruto)

        assert resumo["processados"] == servico.POR_PAGINA + 1
        assert len(cora.chamadas) == 2 and cora.chamadas[0][2] == 1 and cora.chamadas[1][2] == 2

    def test_janela_usa_o_dia_seguinte_ao_checkpoint(self, monkeypatch):
        bruto = {"clientes": [], "cobrancas": [], "ultima_consulta_ate": "2026-11-28"}
        r, cora = _preparar(monkeypatch, bruto, [{"entries": []}])
        servico.executar(cora, HOJE, bruto=bruto)
        assert cora.chamadas[0][0] == date(2026, 11, 29) and cora.chamadas[0][1] == HOJE

    def test_sem_checkpoint_usa_a_janela_retroativa_padrao(self, monkeypatch):
        bruto = {"clientes": [], "cobrancas": [], "ultima_consulta_ate": None}
        r, cora = _preparar(monkeypatch, bruto, [{"entries": []}])
        servico.executar(cora, HOJE, bruto=bruto)
        assert cora.chamadas[0][0] == HOJE - servico.timedelta(days=servico.DIAS_RETROATIVOS_SEM_CHECKPOINT)

    def test_transacao_que_nao_e_pix_nao_conta(self, monkeypatch):
        bruto = {"clientes": [CLIENTE], "cobrancas": [COBRANCA_ABERTA], "ultima_consulta_ate": "2026-12-01"}
        r, cora = _preparar(monkeypatch, bruto, [{"entries": [_lancamento("ent1", 30000, tipo="TRANSFER")]}])
        resumo = servico.executar(cora, HOJE, bruto=bruto)
        assert resumo["processados"] == 0
