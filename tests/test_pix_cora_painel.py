"""Testes de src/domain/pix_cora_painel.py: filtros e formatação da lista de auditoria do Pix Cora."""

from src.domain.pix_cora_painel import achatar, contar_por_filtro, filtrar, filtro_valido


def _evento(id, status="baixado", cliente_id="cli-1", cliente="Maria Souza", alocacoes=None, valor_ignorado="0.00"):
    return {
        "id": id, "cora_entry_id": f"entry-{id}", "processado_em": "2026-12-03T10:00:00+00:00",
        "data_pagamento": "2026-12-02", "cpf_pagador": "12345678909", "nome_pagador": "Maria Souza",
        "valor": "150.00", "cliente_id": cliente_id, "clientes": {"nome": cliente} if cliente_id else None,
        "status": status, "valor_ignorado": valor_ignorado, "alocacoes": alocacoes or [],
    }


def test_filtros():
    eventos = [_evento("1", "baixado"), _evento("2", "baixado_parcial"), _evento("3", "ignorado"), _evento("4", "baixado")]
    assert [e["id"] for e in filtrar(eventos, "baixado")] == ["1", "4"]
    assert [e["id"] for e in filtrar(eventos, "baixado_parcial")] == ["2"]
    assert [e["id"] for e in filtrar(eventos, "ignorado")] == ["3"]
    assert len(filtrar(eventos, "todos")) == 4
    assert contar_por_filtro(eventos) == {"todos": 4, "baixado": 2, "baixado_parcial": 1, "ignorado": 1}
    assert filtro_valido("xyz") == "todos" and filtro_valido("ignorado") == "ignorado"


def test_achatar_traz_nome_do_cliente_e_cpf_mascarado():
    evento = achatar(_evento("1"))
    assert evento["cliente"] == "Maria Souza" and "clientes" not in evento
    assert evento["cpf_mascarado"] == "***.456.***-**"


def test_achatar_sem_cliente_identificado():
    evento = achatar(_evento("1", cliente_id=None, cliente=None))
    assert evento["cliente"] is None


def test_achatar_completa_alocacoes_com_dados_da_cobranca():
    evento = achatar(
        _evento("1", alocacoes=[{"cobranca_id": "cob-1", "valor": "100.00"}, {"cobranca_id": "cob-2", "valor": "50.00"}]),
        cobrancas_por_id={"cob-1": {"numero": 12, "vencimento": "2026-11-10"}},
    )
    assert evento["alocacoes"][0] == {"cobranca_id": "cob-1", "valor": "100.00", "numero": 12, "vencimento": "2026-11-10"}
    assert evento["alocacoes"][1] == {"cobranca_id": "cob-2", "valor": "50.00"}  # sem dado extra: cobrança não veio no mapa
