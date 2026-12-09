"""Regras puras de contato e promessa de pagamento (src/domain/contatos_cobranca.py)."""

from datetime import date, datetime

import pytest

from src.domain import contatos_cobranca as regras
from src.domain.formulario_moto import ErroDeCampos

HOJE = date(2026, 10, 7)


def _contato(contrato, resultado, quando, promessa=None):
    return {
        "contrato_id": contrato, "resultado": resultado, "promessa_para": promessa,
        "registrado_em": datetime.combine(quando, datetime.min.time()),
    }


def _pagamento(contrato, dia):
    return {"contrato_id": contrato, "data_pagamento": dia}


def test_promessa_futura_vale_como_pendente_e_a_de_hoje_como_hoje():
    contatos = [
        _contato("c1", "promessa", date(2026, 10, 5), date(2026, 10, 12)),
        _contato("c2", "promessa", date(2026, 10, 5), HOJE),
    ]
    estados = regras.promessas_em_aberto(contatos, [], HOJE)
    assert estados["c1"]["estado"] == regras.PENDENTE
    assert estados["c2"]["estado"] == regras.HOJE


def test_promessa_com_data_passada_e_sem_pagamento_fica_quebrada():
    contatos = [_contato("c1", "promessa", date(2026, 9, 30), date(2026, 10, 3))]
    assert regras.promessas_em_aberto(contatos, [], HOJE)["c1"]["estado"] == regras.QUEBRADA


def test_pagamento_do_contrato_depois_do_registro_cumpre_a_promessa_mesmo_em_outra_parcela():
    contatos = [_contato("c1", "promessa", date(2026, 10, 1), date(2026, 10, 3))]
    pagamentos = [_pagamento("c1", date(2026, 10, 2)), _pagamento("c1", date(2026, 10, 4))]
    assert regras.promessas_em_aberto(contatos, pagamentos, HOJE)["c1"]["estado"] == regras.CUMPRIDA


def test_pagamento_anterior_ao_registro_nao_cumpre_e_outro_contrato_nao_conta():
    contatos = [_contato("c1", "promessa", date(2026, 10, 5), date(2026, 10, 12))]
    pagamentos = [_pagamento("c1", date(2026, 10, 4)), _pagamento("c2", date(2026, 10, 6))]
    assert regras.promessas_em_aberto(contatos, pagamentos, HOJE)["c1"]["estado"] == regras.PENDENTE


def test_so_a_promessa_mais_recente_do_contrato_vale():
    contatos = [
        _contato("c1", "promessa", date(2026, 10, 1), date(2026, 10, 3)),  # quebrada, mas substituída
        _contato("c1", "promessa", date(2026, 10, 6), date(2026, 10, 20)),  # vale
    ]
    estado = regras.promessas_em_aberto(contatos, [], HOJE)["c1"]
    assert estado["estado"] == regras.PENDENTE and estado["promessa_para"] == date(2026, 10, 20)


def test_contato_sem_promessa_nao_gera_estado():
    contatos = [_contato("c1", "sem_resposta", date(2026, 10, 6)), _contato("c2", "contestou", date(2026, 10, 6))]
    assert regras.promessas_em_aberto(contatos, [], HOJE) == {}


def test_ler_contato_aceita_promessa_com_data_futura_e_limpa_a_data_quando_nao_e_promessa():
    dados = regras.ler_contato({"tipo": "whatsapp", "resultado": "promessa", "promessa_para": "2026-10-12", "nota": " pediu prazo "}, HOJE)
    assert dados == {"tipo": "whatsapp", "resultado": "promessa", "promessa_para": date(2026, 10, 12), "nota": "pediu prazo"}
    sem = regras.ler_contato({"tipo": "ligacao", "resultado": "sem_resposta", "promessa_para": "2026-10-12"}, HOJE)
    assert sem["promessa_para"] is None


def test_ler_contato_recusa_promessa_sem_data_ou_no_passado_e_tipo_invalido():
    with pytest.raises(ErroDeCampos) as erro:
        regras.ler_contato({"tipo": "tipo_que_nao_existe", "resultado": "promessa", "promessa_para": ""}, HOJE)
    assert set(erro.value.erros) == {"tipo", "promessa_para"}
    with pytest.raises(ErroDeCampos) as passada:
        regras.ler_contato({"tipo": "outro", "resultado": "promessa", "promessa_para": "2026-10-06"}, HOJE)
    assert "passado" in passada.value.erros["promessa_para"]


def test_ler_contato_recusa_anotacao_longa():
    with pytest.raises(ErroDeCampos) as erro:
        regras.ler_contato({"tipo": "outro", "resultado": "outro", "nota": "x" * 501}, HOJE)
    assert "nota" in erro.value.erros
