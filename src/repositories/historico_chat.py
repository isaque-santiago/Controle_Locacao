"""Leitura do rascunho do histórico dos chats, só para o dono (a RLS barra os demais). Quem entrega os lotes é o conector, pelas
RPCs; quem aplica no financeiro é o dono, pela tela, também por RPC (`rpc_historico_aplicar`)."""

from src.db import get_client
from src.repositories.consultas import invalida_cache, todos


def conferencia(fonte: str | None = None, situacao: str | None = None) -> dict:
    """{"total", "linhas": [...]} com todos os registros (trecho, lote, motivo da comparação). Só o dono."""
    return get_client().rpc("rpc_historico_conferencia", {"p_fonte": fonte, "p_situacao": situacao}).execute().data or {"total": 0, "linhas": []}


def lotes() -> list[dict]:
    return todos("historico_chat_lotes", "periodo_inicio", usar_cache=False)


@invalida_cache
def aplicar(historico_id: str, ajustes: dict | None) -> dict:
    """Aplica um registro do rascunho no financeiro (RPC `rpc_historico_aplicar`, transação única). Descarta o cache das telas."""
    return get_client().rpc("rpc_historico_aplicar", {"p_id": historico_id, "p_ajustes": ajustes}).execute().data
