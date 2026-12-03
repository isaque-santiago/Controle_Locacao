"""Dados da página "Lançamentos do chat": reúne o serviço e as regras de src/domain num dicionário.

Fronteira de leitura entre a rota e a camada de dados; os testes das rotas trocam o serviço por dados fictícios."""

from datetime import datetime, timezone

from src.domain.lancamentos_chat import pode_desfazer
from src.services import lancamentos_chat


def listar() -> list[dict]:
    """Todos os lançamentos automáticos, cada um com `pode_desfazer` já calculado para a tela."""
    agora = datetime.now(timezone.utc)
    return [{**l, "pode_desfazer": pode_desfazer(l, agora)} for l in lancamentos_chat.listar()]


def obter_para_desfazer(lancamento_id: str) -> dict | None:
    return next((l for l in lancamentos_chat.listar() if l["id"] == lancamento_id), None)
