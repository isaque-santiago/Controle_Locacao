"""Orquestra a tela "Lançamentos do chat": lista os lançamentos automáticos do conector e desfaz um deles."""

import logging
from datetime import datetime, timedelta, timezone

from postgrest.exceptions import APIError

from src.domain.lancamentos_chat import PRAZO_DESFAZER_DIAS, alerta_de_lancamentos
from src.domain.mensagens_banco import para_o_usuario
from src.repositories import lancamentos_chat

_CODIGO_REGRA_DE_NEGOCIO = "P0001"  # raise exception ... nas RPCs

log = logging.getLogger(__name__)


def listar() -> list[dict]:
    return lancamentos_chat.listar_automaticos()


def alertas(agora: datetime | None = None) -> list:
    """Item do Dashboard: quantos lançamentos o chat gravou direto nos últimos 7 dias."""
    agora = agora or datetime.now(timezone.utc)
    try:
        total = lancamentos_chat.contar_automaticos_desde((agora - timedelta(days=PRAZO_DESFAZER_DIAS)).isoformat())
    except Exception:
        log.exception("Não foi possível contar os lançamentos do chat para o Dashboard.")
        return []
    return alerta_de_lancamentos(total)


def desfazer(lancamento_id: str, motivo: str) -> dict:
    """Desfaz um lançamento automático; a regra (status, prazo de 7 dias) é conferida de novo no banco."""
    try:
        return lancamentos_chat.desfazer(lancamento_id, motivo)
    except APIError as erro:
        if erro.code == _CODIGO_REGRA_DE_NEGOCIO:
            raise ValueError(para_o_usuario(erro.message)) from erro
        raise
