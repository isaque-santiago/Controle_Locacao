"""Fronteira de leitura da página web de Configurações. Os testes das rotas trocam estes serviços por dados fictícios."""

from src.domain.configuracoes import exemplo_encargos
from src.services import arquivos_orfaos, conector, configuracoes, historico_chat


def obter():
    return configuracoes.obter()


def exemplo(config):
    """Cálculo de encargos com os valores hoje salvos (o formulário só grava ao salvar)."""
    return exemplo_encargos(config["multa_atraso_valor"], config["encargo_diario_valor"])


def gerar_backup():
    """ZIP com um CSV de cada tabela acessível, manifesto e LEIA-ME. Contém dados pessoais."""
    return configuracoes.backup()


def procurar_arquivos_orfaos():
    """Arquivos do portal sem nenhum registro (com mais de 24 h): quantidade, tamanho, por bucket e a lista."""
    return arquivos_orfaos.procurar()


def planilha_historico():
    """Planilha (xlsx) de conferência do histórico dos chats: todos os registros do rascunho, com a coluna Decisão. Contém dados pessoais."""
    return historico_chat.planilha_de_conferencia()


def historico_a_aplicar():
    """Registros `nova`/`diverge`, dos tipos que a ferramenta sabe aplicar, para o dono decidir na própria tela."""
    return historico_chat.a_aplicar()


def autorizacoes_conector():
    """Quem tem o conector do claude.ai autorizado hoje (etapa 2, lacuna 2)."""
    return conector.autorizacoes()
