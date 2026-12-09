"""Regras puras do acordo sobre cobrança em atraso (src/domain/acordo_cobranca.py)."""

from datetime import date
from decimal import Decimal

import pytest

from src.domain import acordo_cobranca as regras
from src.domain.formulario_moto import ErroDeCampos

HOJE = date(2026, 10, 7)
COBRANCA = {"vencimento": "2026-10-01", "situacao": "atrasada"}


def _encargos(enc, total):
    return {"dias_atraso": 6, "multa": Decimal("15.00"), "adicional_diario": Decimal("42.00"), "encargos": Decimal(enc), "total": Decimal(total)}


def test_aplicar_perdao_abate_o_encargo_e_o_total_sem_deixar_negativo():
    base = _encargos("57.00", "337.00")
    parcial = regras.aplicar_perdao(base, "20.00")
    assert parcial["encargos"] == Decimal("37.00") and parcial["total"] == Decimal("317.00") and parcial["perdoado"] == Decimal("20.00")
    tudo = regras.aplicar_perdao(base, "999.00")  # passa do encargo: fica só zerado
    assert tudo["encargos"] == 0 and tudo["total"] == Decimal("280.00") and tudo["perdoado"] == Decimal("57.00")
    assert regras.aplicar_perdao(base, None)["encargos"] == Decimal("57.00")


def test_perdao_nao_pode_passar_do_encargo_de_hoje_e_precisa_ser_positivo():
    with pytest.raises(ErroDeCampos) as passou:
        regras.ler_negociacao({"tipo": "perdao_encargos", "encargos_perdoados": "60,00"}, COBRANCA, Decimal("57.00"), HOJE)
    assert "encargos_perdoados" in passou.value.erros
    with pytest.raises(ErroDeCampos) as zero:
        regras.ler_negociacao({"tipo": "perdao_encargos", "encargos_perdoados": "0"}, COBRANCA, Decimal("57.00"), HOJE)
    assert "encargos_perdoados" in zero.value.erros
    ok = regras.ler_negociacao({"tipo": "perdao_encargos", "encargos_perdoados": "1.234,50"}, COBRANCA, Decimal("2000.00"), HOJE)
    assert ok["encargos_perdoados"] == Decimal("1234.50")


def test_nova_data_precisa_ser_depois_do_vencimento_e_nao_estar_no_passado():
    depois = regras.ler_negociacao({"tipo": "nova_data", "nova_data": "2026-10-15"}, COBRANCA, Decimal("0"), HOJE)
    assert depois["nova_data"] == date(2026, 10, 15)
    with pytest.raises(ErroDeCampos) as antes:
        regras.ler_negociacao({"tipo": "nova_data", "nova_data": "2026-09-30"}, COBRANCA, Decimal("0"), HOJE)
    assert "depois do vencimento" in antes.value.erros["nova_data"]
    with pytest.raises(ErroDeCampos) as vazia:
        regras.ler_negociacao({"tipo": "nova_data", "nova_data": ""}, COBRANCA, Decimal("0"), HOJE)
    assert "nova_data" in vazia.value.erros


def test_tipo_invalido_e_anotacao_longa_sao_recusados():
    with pytest.raises(ErroDeCampos) as erro:
        regras.ler_negociacao({"tipo": "x", "nota": "y" * 201}, COBRANCA, Decimal("0"), HOJE)
    assert set(erro.value.erros) == {"tipo", "nota"}


def test_so_cobranca_em_aberto_ou_atrasada_aceita_acordo():
    assert regras.motivo_para_nao_negociar({"situacao": "atrasada"}) == ""
    assert regras.motivo_para_nao_negociar({"situacao": "aberta"}) == ""
    assert regras.motivo_para_nao_negociar({"situacao": "paga"}) != ""
    assert regras.motivo_para_nao_negociar({"situacao": "cancelada"}) != ""


def test_desfazer_so_sem_pagamento_e_sem_acordo_mais_novo():
    acordo = {"desfeito_em": None}
    assert regras.pode_desfazer(acordo, cobranca_tem_pagamento=False, tem_acordo_mais_novo=False)
    assert not regras.pode_desfazer(acordo, cobranca_tem_pagamento=True, tem_acordo_mais_novo=False)
    assert not regras.pode_desfazer(acordo, cobranca_tem_pagamento=False, tem_acordo_mais_novo=True)
    assert not regras.pode_desfazer({"desfeito_em": "2026-10-06"}, False, False)
