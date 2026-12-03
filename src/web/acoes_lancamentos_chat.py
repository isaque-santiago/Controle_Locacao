"""Fronteira de escrita da página "Lançamentos do chat"."""

from src.services import lancamentos_chat


def desfazer(lancamento_id: str, motivo: str) -> dict:
    """Desfaz o lançamento automático (apaga o pagamento, a despesa, o cliente ou o veículo); o motivo fica registrado."""
    return lancamentos_chat.desfazer(lancamento_id, motivo)
