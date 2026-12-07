"""Usuários do sistema: administradores (Dono/Financeiro) e os convites de acesso.

Só o dono (ou o financeiro, que tem o mesmo acesso) chega aqui, pelo menu da conta — não é
uma seção do menu lateral. Gerar um convite cria um código de uso único, válido por 48 horas;
quem o recebe escolhe o próprio e-mail e senha na página pública `/convite-administrador`."""

import logging

from fastapi import APIRouter, Depends, HTTPException, Request
from starlette.concurrency import run_in_threadpool

from src.domain import erros, mensagens
from src.domain.convites_administrador import ErroDeCampos, PAPEIS, ler_papel, rotulo_papel
from src.web import acoes_administradores, dados_administradores
from src.web.dependencias import exigir_dono, validar_csrf
from src.web.rotas.motos_formularios import _concluir, _entrada
from src.web.sessao import Sessao
from src.web.templates import renderizar

logger = logging.getLogger(__name__)
router = APIRouter()
_PAGINA = "administradores/pagina.html"
_DESTINO = "/administradores"


def _contexto(erro_convite=None):
    dados = dados_administradores.administradores_e_convites()
    return {
        "titulo": "Usuários do sistema", "papeis_opcoes": [(p, rotulo_papel(p)) for p in PAPEIS], "rotulo_papel": rotulo_papel,
        "administradores": dados["administradores"], "convites": dados["convites"], "erro_convite": erro_convite,
    }


@router.get("/administradores")
def pagina(request: Request, _: Sessao = Depends(exigir_dono)):
    return renderizar(request, _PAGINA, _contexto())


def _gerar_convite(request, sessao, papel):
    try:
        papel = ler_papel({"papel": papel})
        acoes_administradores.gerar_convite(papel)
    except ErroDeCampos as erro:
        return renderizar(request, _PAGINA, _contexto(erro_convite=next(iter(erro.erros.values()))), status=422)
    except HTTPException:
        raise
    except Exception as erro:
        falha = erros.classificar_erro(erro)
        if falha.categoria == erros.SESSAO_EXPIRADA:
            raise
        logger.exception("Falha ao gerar o convite de administrador")
        return renderizar(request, _PAGINA, _contexto(erro_convite=falha.mensagem), status=503 if falha.recuperavel else 500)
    return _concluir(request, sessao, _DESTINO, mensagens.convite_administrador_gerado(rotulo_papel(papel)))


@router.post("/administradores/convites", dependencies=[Depends(validar_csrf)])
async def gerar_convite(request: Request, sessao: Sessao = Depends(exigir_dono)):
    entrada = await _entrada(request)
    return await run_in_threadpool(_gerar_convite, request, sessao, (entrada.get("papel") or "").strip().lower())


def _cancelar_convite(request, sessao, convite_id):
    try:
        acoes_administradores.cancelar_convite(convite_id)
    except HTTPException:
        raise
    except Exception as erro:
        falha = erros.classificar_erro(erro)
        if falha.categoria == erros.SESSAO_EXPIRADA:
            raise
        logger.exception("Falha ao cancelar o convite %s", convite_id)
        return _concluir(request, sessao, _DESTINO, tipo="erro", texto=falha.mensagem)
    return _concluir(request, sessao, _DESTINO, mensagens.convite_administrador_cancelado())


@router.post("/administradores/convites/{convite_id}/cancelar", dependencies=[Depends(validar_csrf)])
async def cancelar_convite(request: Request, convite_id: str, sessao: Sessao = Depends(exigir_dono)):
    return await run_in_threadpool(_cancelar_convite, request, sessao, convite_id)


def _atualizar_administrador(request, sessao, user_id, nome, papel):
    try:
        acoes_administradores.atualizar_administrador(user_id, nome, papel)
    except HTTPException:
        raise
    except Exception as erro:
        falha = erros.classificar_erro(erro)
        if falha.categoria == erros.SESSAO_EXPIRADA:
            raise
        logger.exception("Falha ao atualizar o administrador %s", user_id)
        return _concluir(request, sessao, _DESTINO, tipo="erro", texto=falha.mensagem)
    return _concluir(request, sessao, _DESTINO, mensagens.administrador_atualizado(nome))


@router.post("/administradores/{user_id}", dependencies=[Depends(validar_csrf)])
async def atualizar_administrador(request: Request, user_id: str, sessao: Sessao = Depends(exigir_dono)):
    entrada = await _entrada(request)
    nome = (entrada.get("nome") or "").strip()
    papel = (entrada.get("papel") or "").strip().lower()
    if papel not in PAPEIS:
        return _concluir(request, sessao, _DESTINO, tipo="erro", texto="Escolha Dono ou Financeiro.")
    return await run_in_threadpool(_atualizar_administrador, request, sessao, user_id, nome, papel)


def _remover_administrador(request, sessao, user_id, nome):
    try:
        acoes_administradores.remover_administrador(user_id)
    except HTTPException:
        raise
    except Exception as erro:
        falha = erros.classificar_erro(erro)
        if falha.categoria == erros.SESSAO_EXPIRADA:
            raise
        logger.exception("Falha ao remover o administrador %s", user_id)
        return _concluir(request, sessao, _DESTINO, tipo="erro", texto=falha.mensagem)
    return _concluir(request, sessao, _DESTINO, mensagens.administrador_removido(nome))


@router.post("/administradores/{user_id}/remover", dependencies=[Depends(validar_csrf)])
async def remover_administrador(request: Request, user_id: str, sessao: Sessao = Depends(exigir_dono)):
    entrada = await _entrada(request)
    return await run_in_threadpool(_remover_administrador, request, sessao, user_id, entrada.get("nome") or "esse administrador")
