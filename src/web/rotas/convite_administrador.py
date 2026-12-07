"""Aceitar um convite de administrador (tela pública, sem login): quem recebeu o código escolhe o
próprio e-mail e senha, e a Edge Function `aceitar-convite-administrador` cria o acesso. O CSRF usa
cookie próprio (double-submit, como em `/login/esqueci-senha`), e cada tentativa conta no limite por
IP, senão a tela serviria para testar códigos à força."""

import logging
import secrets

from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import RedirectResponse

from src.domain.convites_administrador import ErroDeCampos, ler_cadastro_convite
from src.services import administradores
from src.web.dependencias import FalhaCsrf, sessao_opcional
from src.web.seguranca import eh_https, tokens_iguais
from src.web.sessao import Sessao
from src.web.templates import renderizar

logger = logging.getLogger(__name__)
router = APIRouter()

COOKIE_CSRF_CONVITE = "csrf_convite"
_CAMINHO = "/convite-administrador"


def _minutos(segundos: int) -> int:
    return max(1, -(-segundos // 60))


async def validar_csrf_login(request: Request, csrf_token: str = Form("")) -> None:
    """Sem sessão ainda: compara o campo do formulário com o cookie (double submit), como em esqueci-senha."""
    if not tokens_iguais(request.cookies.get(COOKIE_CSRF_CONVITE), csrf_token):
        raise FalhaCsrf()


def _pagina(request, csrf_token, *, valores=None, erros_campos=None, erro="", concluido=False, status=200):
    valores = valores or {}
    resposta = renderizar(
        request, "convite_administrador.html",
        {"titulo": "Aceitar convite", "v": valores, "erros": erros_campos or {}, "erro": erro,
         "concluido": concluido, "csrf_convite": csrf_token},
        status=status,
    )
    resposta.set_cookie(COOKIE_CSRF_CONVITE, csrf_token, httponly=True, secure=eh_https(request), samesite="lax", path=_CAMINHO)
    return resposta


@router.get(_CAMINHO)
def formulario(request: Request, codigo: str = "", sessao: Sessao | None = Depends(sessao_opcional)):
    if sessao is not None:
        return RedirectResponse("/", status_code=303)
    return _pagina(request, request.cookies.get(COOKIE_CSRF_CONVITE) or secrets.token_urlsafe(32), valores={"codigo": codigo})


@router.post(_CAMINHO, dependencies=[Depends(validar_csrf_login)])
async def aceitar(
    request: Request, csrf_token: str = Form(""), codigo: str = Form(""), nome: str = Form(""),
    email: str = Form(""), senha: str = Form(""), confirmar_senha: str = Form(""),
):
    estado = request.app.state
    ip = request.client.host if request.client else "desconhecido"
    chave = f"convite:{ip}"
    espera = estado.limitador_ip.segundos_de_bloqueio(chave)
    valores = {"codigo": codigo, "nome": nome, "email": email}
    if espera:
        resposta = _pagina(
            request, csrf_token, valores=valores,
            erro=f"Muitas tentativas. Tente novamente em {_minutos(espera)} min.", status=429,
        )
        resposta.headers["Retry-After"] = str(espera)
        return resposta
    estado.limitador_ip.registrar_falha(chave)  # toda tentativa conta, o código sendo válido ou não

    try:
        dados = ler_cadastro_convite({
            "codigo": codigo, "nome": nome, "email": email, "senha": senha, "confirmar_senha": confirmar_senha,
        })
    except ErroDeCampos as erro:
        return _pagina(request, csrf_token, valores=valores, erros_campos=erro.erros, status=400)

    try:
        administradores.aceitar_convite(dados["codigo"], dados["nome"], dados["email"], dados["senha"])
    except ValueError as erro:
        return _pagina(request, csrf_token, valores=valores, erro=str(erro), status=400)
    except Exception:
        logger.exception("Falha ao aceitar o convite de administrador")
        return _pagina(request, csrf_token, valores=valores, erro="Não foi possível concluir agora. Tente novamente.", status=503)

    estado.limitador_ip.limpar(chave)
    return _pagina(request, csrf_token, concluido=True)
