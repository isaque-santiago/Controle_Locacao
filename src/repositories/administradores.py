"""RPCs de administradores (Dono/Financeiro) e dos convites de acesso (migration
`20261207150000_convites_administrador.sql`). Sem cache: a tela é pouco acessada e a lista é curta."""

from src.db import criar_cliente_anonimo, get_client

FUNCAO_ACEITAR_CONVITE = "aceitar-convite-administrador"


def listar() -> list[dict]:
    return get_client().rpc("rpc_administradores_listar").execute().data


def atualizar(user_id: str, nome: str, papel: str) -> None:
    get_client().rpc("rpc_administrador_atualizar", {"payload": {"user_id": user_id, "nome": nome, "papel": papel}}).execute()


def remover(user_id: str) -> None:
    get_client().rpc("rpc_administrador_remover", {"payload": {"user_id": user_id}}).execute()


def gerar_convite(codigo: str, papel: str) -> dict:
    return get_client().rpc("rpc_convite_administrador_gerar", {"payload": {"codigo": codigo, "papel": papel}}).execute().data


def listar_convites() -> list[dict]:
    return get_client().rpc("rpc_convite_administrador_listar").execute().data


def cancelar_convite(convite_id: str) -> None:
    get_client().rpc("rpc_convite_administrador_cancelar", {"payload": {"id": convite_id}}).execute()


def aceitar_convite(codigo: str, nome: str, email: str, senha: str) -> dict:
    """Chama a Edge Function aceitar-convite-administrador: quem aceita ainda não tem sessão
    (nem conta), então usa a anon key direto, sem Authorization. Resposta: {"ok": bool, "erro"?: str}."""
    return criar_cliente_anonimo().functions.invoke(
        FUNCAO_ACEITAR_CONVITE,
        invoke_options={"body": {"codigo": codigo, "nome": nome, "email": email, "senha": senha}, "responseType": "json"},
    )
