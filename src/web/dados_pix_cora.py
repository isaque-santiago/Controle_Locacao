"""Fronteira de leitura da tela de auditoria do Pix Cora. Os testes da rota trocam este serviço por dados fictícios."""

from src.domain import pix_cora_painel as regras
from src.services import pix_cora_painel


def eventos(filtro: str) -> dict:
    """Eventos do filtro e quantos há em cada filtro."""
    todos = pix_cora_painel.listar()
    return {"itens": regras.filtrar(todos, filtro), "contagem": regras.contar_por_filtro(todos)}
