"""Fronteira de escrita da tela de usuários do sistema (administradores)."""

from src.domain.convites_administrador import gerar_codigo
from src.services import administradores


def gerar_convite(papel: str) -> dict:
    """Gera o código (tenta de novo se, por acaso, colidir com um já existente) e grava o convite."""
    for _ in range(5):
        try:
            return administradores.gerar_convite(gerar_codigo(), papel)
        except Exception as erro:
            if "duplicate key" not in str(erro).lower() and "unique" not in str(erro).lower():
                raise
    raise ValueError("Não foi possível gerar um código novo. Tente de novo.")


def cancelar_convite(convite_id: str) -> None:
    administradores.cancelar_convite(convite_id)


def atualizar_administrador(user_id: str, nome: str, papel: str) -> None:
    administradores.atualizar(user_id, nome, papel)


def remover_administrador(user_id: str) -> None:
    administradores.remover(user_id)
