"""Testes de src/domain/lancamentos_chat.py: quando um lançamento do chat pode ser desfeito e o alerta do Dashboard."""

from datetime import datetime, timedelta, timezone

import pytest

from src.domain.formulario_moto import ErroDeCampos
from src.domain.lancamentos_chat import (
    MOTIVO_MAXIMO,
    alerta_de_lancamentos,
    ler_desfazimento,
    motivo_da_recusa,
    pode_desfazer,
)

AGORA = datetime(2026, 12, 3, 12, 0, tzinfo=timezone.utc)


def _lancamento(**extra):
    return {"status": "aprovada", "decisao_automatica": True, "decidido_em": AGORA.isoformat(), **extra}


def test_lancamento_automatico_recente_pode_ser_desfeito():
    assert pode_desfazer(_lancamento(), AGORA)
    assert pode_desfazer(_lancamento(decidido_em=(AGORA - timedelta(days=6)).isoformat()), AGORA)


def test_lancamento_manual_nao_pode_ser_desfeito():
    assert not pode_desfazer(_lancamento(decisao_automatica=False), AGORA)


@pytest.mark.parametrize("status", ["pendente", "recusada", "desfeita"])
def test_lancamento_que_nao_esta_aprovada_nao_pode_ser_desfeito(status):
    assert not pode_desfazer(_lancamento(status=status), AGORA)


def test_lancamento_com_mais_de_7_dias_nao_pode_ser_desfeito():
    assert not pode_desfazer(_lancamento(decidido_em=(AGORA - timedelta(days=8)).isoformat()), AGORA)


def test_motivo_da_recusa_explica_cada_caso():
    assert motivo_da_recusa(_lancamento(status="desfeita"), AGORA) == "Este lançamento já foi desfeito."
    assert "gravados direto pelo chat" in motivo_da_recusa(_lancamento(decisao_automatica=False), AGORA)
    assert "7 dias" in motivo_da_recusa(_lancamento(decidido_em=(AGORA - timedelta(days=8)).isoformat()), AGORA)
    assert motivo_da_recusa(_lancamento(), AGORA) == ""


def test_motivo_valido_perde_os_espacos_das_pontas():
    assert ler_desfazimento({"motivo": "  Lançado por engano  "}) == "Lançado por engano"
    assert ler_desfazimento({"motivo": "x" * MOTIVO_MAXIMO}) == "x" * MOTIVO_MAXIMO


def test_motivo_curto_ou_vazio_levanta_erro():
    with pytest.raises(ErroDeCampos):
        ler_desfazimento({"motivo": "ab"})
    with pytest.raises(ErroDeCampos):
        ler_desfazimento({"motivo": ""})


def test_motivo_longo_demais_levanta_erro():
    with pytest.raises(ErroDeCampos):
        ler_desfazimento({"motivo": "x" * (MOTIVO_MAXIMO + 1)})


def test_sem_lancamentos_nenhum_alerta():
    assert alerta_de_lancamentos(0) == []


def test_alerta_no_singular_e_no_plural():
    [item] = alerta_de_lancamentos(1)
    assert item.titulo == "1 lançamento do chat"
    assert item.destino == "/lancamentos-chat"

    [item] = alerta_de_lancamentos(3)
    assert item.titulo == "3 lançamentos do chat"
