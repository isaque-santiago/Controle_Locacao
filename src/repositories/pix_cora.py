"""RPCs da verificação de Pix pelo Cora (usuário de serviço ou administrador; seção 25 do plano)."""

from datetime import date

from src.db import get_client


def dados() -> dict:
    """Clientes, cobranças abertas e o checkpoint da última consulta (`rpc_cora_dados`)."""
    return get_client().rpc("rpc_cora_dados", {}).execute().data


def registrar_evento(payload: dict) -> dict:
    """Grava o evento e dá baixa, numa transação só (`rpc_cora_registrar_evento`)."""
    return get_client().rpc("rpc_cora_registrar_evento", {"payload": payload}).execute().data


def registrar_rodada(estado: str, consulta_ate: date | None = None, resumo: dict | None = None) -> None:
    """Grava o que a rodada viu, para o painel (`rpc_cora_registrar_rodada`)."""
    get_client().rpc("rpc_cora_registrar_rodada", {
        "p_estado": estado, "p_consulta_ate": consulta_ate.isoformat() if consulta_ate else None, "p_resumo": resumo,
    }).execute()
