"""Fronteira de escrita da página Configurações."""

from src.services import arquivos_orfaos, conector, configuracoes, historico_chat, portal_locatario


def atualizar(dados):
    """Grava os parâmetros (o serviço valida de novo) e devolve a linha salva."""
    return configuracoes.atualizar(dados)


def apagar_arquivos_orfaos():
    """Apaga os arquivos órfãos do portal (a lista é recalculada no banco, não vem da tela). Devolve {apagados, tamanho, falhas}."""
    return arquivos_orfaos.apagar()


def padronizar_acessos_locatarios():
    """Redefine e-mail e senha de todos os acessos de locatário para o padrão. Devolve {total, itens, falhas}."""
    return portal_locatario.padronizar_todos_acessos()


def aplicar_historico(historico_id, ajustes_texto):
    """Aplica um registro do rascunho do histórico no financeiro (RPC `rpc_historico_aplicar`). Devolve {resumo, ...}."""
    return historico_chat.aplicar(historico_id, ajustes_texto)


def revogar_conector(usuario_id):
    """Revoga de uma vez todos os selos do conector daquele administrador (etapa 2, lacuna 2)."""
    conector.revogar(usuario_id)
