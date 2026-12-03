"""Lançamentos automáticos do conector do claude.ai (`pendencias_lancamento`), do lado do dono.

A RLS só deixa o dono ler a tabela (política `dono_le`, migration 20261124120000_pendencias_lancamento.sql); quem
desfaz é a RPC `rpc_pendencia_desfazer` (migration 20261124130000_escrita_direta_conector.sql), que apaga o
registro gravado (pagamento, despesa, cliente ou veículo) e marca a pendência como `desfeita`."""

from src.db import get_client

TABELA = "pendencias_lancamento"
LIMITE_LISTA = 100


def listar_automaticos() -> list[dict]:
    """Os lançamentos gravados direto pelo chat, do mais recente para o mais antigo."""
    return (
        get_client().table(TABELA).select("*").eq("decisao_automatica", True)
        .order("criado_em", desc=True).limit(LIMITE_LISTA).execute().data
    )


def contar_automaticos_desde(desde_iso: str) -> int:
    resposta = (
        get_client().table(TABELA).select("id", count="exact").eq("decisao_automatica", True)
        .gte("criado_em", desde_iso).execute()
    )
    return resposta.count or 0


def desfazer(lancamento_id: str, motivo: str) -> dict:
    return get_client().rpc("rpc_pendencia_desfazer", {"p_id": lancamento_id, "p_motivo": motivo}).execute().data
