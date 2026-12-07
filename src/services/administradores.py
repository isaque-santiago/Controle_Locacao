"""Administradores (Dono/Financeiro) e os convites de acesso: migration
`20261207150000_convites_administrador.sql`, Edge Function `aceitar-convite-administrador`."""

from src.repositories import administradores as repositorio


def listar() -> list[dict]:
    return repositorio.listar()


def atualizar(user_id: str, nome: str, papel: str) -> None:
    repositorio.atualizar(user_id, nome, papel)


def remover(user_id: str) -> None:
    repositorio.remover(user_id)


def gerar_convite(codigo: str, papel: str) -> dict:
    """Devolve {"codigo", "papel", "expira_em"}."""
    return repositorio.gerar_convite(codigo, papel)


def listar_convites() -> list[dict]:
    return repositorio.listar_convites()


def cancelar_convite(convite_id: str) -> None:
    repositorio.cancelar_convite(convite_id)


def aceitar_convite(codigo: str, nome: str, email: str, senha: str) -> None:
    """Cria o acesso de quem aceitou o convite. Levanta ValueError com a mensagem da Edge Function se não der."""
    resposta = repositorio.aceitar_convite(codigo, nome, email, senha)
    if not isinstance(resposta, dict) or not resposta.get("ok"):
        mensagem = resposta.get("erro") if isinstance(resposta, dict) else None
        raise ValueError(mensagem or "Não foi possível concluir. Tente novamente.")
