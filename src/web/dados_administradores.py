"""Fronteira de leitura da tela de usuários do sistema (administradores)."""

from src.domain.convites_administrador import formatar_codigo
from src.services import administradores


def administradores_e_convites() -> dict:
    """{"administradores": [...], "convites": [...]} — convites com o código já formatado ('XXXX-XXXX')."""
    convites = administradores.listar_convites()
    for convite in convites:
        convite["codigo_formatado"] = formatar_codigo(convite["codigo"])
    return {"administradores": administradores.listar(), "convites": convites}
