"""Ambiente Jinja2 e função de renderização comum a todas as rotas."""

from pathlib import Path

from fastapi import Request
from fastapi.templating import Jinja2Templates

from src.web import navegacao
from src.web.apresentacao import (
    TOM_STATUS_MOTO,
    formatar_data,
    formatar_milhar,
    formatar_moeda,
    formatar_moeda_compacta,
    formatar_placa,
    nome_de_exibicao,
    rotulo_tipo_cobranca,
    tema_do_cookie,
)
from src.domain.acesso_locatario import eh_email_de_locatario
from src.domain.grupo_whatsapp import opcoes_de_grupos
from src.domain.sessao_longa import limite_do_aviso
from src.domain.entradas import formatar_telefone
from src.domain.formatadores import abreviar_endereco, formatar_cpf, formatar_data_hora, mascarar_cpf
from src.domain.numero_whatsapp import formatar_numero
from src.domain.whatsapp_painel import STATUS_ROTULO, STATUS_TOM, TIPO_ROTULO
from src.domain.lancamentos_chat import ORIGEM_ROTULO as ORIGEM_ROTULO_CHAT
from src.domain.lancamentos_chat import STATUS_ROTULO as STATUS_ROTULO_CHAT
from src.domain.lancamentos_chat import STATUS_TOM as STATUS_TOM_CHAT

RAIZ = Path(__file__).resolve().parents[2]
PASTA_ESTATICOS = RAIZ / "static"

templates = Jinja2Templates(directory=str(Path(__file__).parent / "templates"))


def url_estatico(caminho: str) -> str:
    """URL de um arquivo de /static com a data de modificação, para o navegador não usar cópia velha."""
    try:
        versao = int((PASTA_ESTATICOS / caminho).stat().st_mtime)
    except OSError:
        versao = 0
    return f"/static/{caminho}?v={versao}"


templates.env.globals.update(
    url_estatico=url_estatico,
    grupos_nav=navegacao.GRUPOS,
    barra_inferior=navegacao.BARRA_INFERIOR,
    atalhos_ir=navegacao.ATALHOS_IR,
    folha_mais=navegacao.FOLHA_MAIS,
    item_ativo=navegacao.item_ativo,
    mais_esta_ativo=navegacao.mais_esta_ativo,
)
templates.env.filters["moeda"] = formatar_moeda
templates.env.filters["tipo_cobranca"] = rotulo_tipo_cobranca
templates.env.filters["data_br"] = formatar_data
templates.env.filters["moeda_compacta"] = formatar_moeda_compacta
templates.env.filters["placa_br"] = formatar_placa
templates.env.filters["milhar"] = formatar_milhar
templates.env.filters["cpf_mascarado"] = mascarar_cpf
templates.env.filters["cpf_br"] = formatar_cpf
templates.env.filters["endereco_curto"] = abreviar_endereco
templates.env.filters["telefone_br"] = formatar_telefone
templates.env.filters["data_hora_br"] = formatar_data_hora
templates.env.filters["numero_br"] = formatar_numero
templates.env.filters["opcoes_de_grupos"] = opcoes_de_grupos
templates.env.filters["rotulo_assunto"] = lambda tipo: TIPO_ROTULO.get(tipo, tipo)
templates.env.filters["rotulo_status_zap"] = lambda status: STATUS_ROTULO.get(status, status)
templates.env.filters["tom_status_zap"] = lambda status: STATUS_TOM.get(status, "neutro")
templates.env.filters["rotulo_origem_chat"] = lambda origem: ORIGEM_ROTULO_CHAT.get(origem, origem)
templates.env.filters["rotulo_status_chat"] = lambda status: STATUS_ROTULO_CHAT.get(status, status)
templates.env.filters["tom_status_chat"] = lambda status: STATUS_TOM_CHAT.get(status, "neutro")
templates.env.globals["tom_status_moto"] = TOM_STATUS_MOTO


def _consumir_avisos(sessao, nome_do_modelo: str) -> list:
    """Avisos guardados na sessão, entregues uma única vez e só a páginas inteiras (não a trechos HTMX)."""
    if sessao is None or nome_do_modelo.rsplit("/", 1)[-1].startswith("_"):
        return []
    avisos, sessao.avisos[:] = list(sessao.avisos), []
    return avisos


def renderizar(
    request: Request,
    nome: str,
    contexto: dict | None = None,
    status: int = 200,
):
    """Renderiza um template com o contexto comum (usuário, CSRF, tema, caminho atual)."""
    sessao = getattr(request.state, "sessao", None)
    comum = {
        "sessao": sessao,
        "usuario_nome": nome_de_exibicao(sessao.email) if sessao else "",
        # O e-mail interno do locatário é o CPF: nunca aparece na tela.
        "usuario_email": sessao.email if sessao and not eh_email_de_locatario(sessao.email) else "",
        "csrf_token": sessao.csrf_token if sessao else "",
        "tema": tema_do_cookie(request.cookies.get("tema")),
        "caminho_atual": request.url.path,
        "sessao_limite_segundos": limite_do_aviso(request.app.state.armazem.limite_inatividade) if sessao else 0,
    }
    comum["avisos"] = _consumir_avisos(sessao, nome)
    comum.update(contexto or {})
    return templates.TemplateResponse(request, nome, comum, status_code=status)
