"""Tela "Lançamentos do chat" (seção 24 do plano): o que o conector do claude.ai gravou direto, com o botão
para desfazer (só dono, até 7 dias). A fila de aprovação não existe mais (decisão de 24/11/2026); aqui fica o
histórico e a auditoria do que o chat gravou sem passar por ninguém."""

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Request
from starlette.concurrency import run_in_threadpool

from src.domain import mensagens
from src.domain.lancamentos_chat import ler_desfazimento, motivo_da_recusa
from src.web import acoes_lancamentos_chat, dados_lancamentos_chat
from src.web.dependencias import exigir_dono, validar_csrf
from src.web.rotas.motos_formularios import _concluir, _devolver_formulario, _entrada
from src.web.sessao import Sessao
from src.web.templates import renderizar

router = APIRouter()
_PAGINA = "lancamentos_chat/desfazer.html"


def _ou_404(lancamento_id: str) -> dict:
    lancamento = dados_lancamentos_chat.obter_para_desfazer(lancamento_id)
    if lancamento is None:
        raise HTTPException(status_code=404)
    return lancamento


@router.get("/lancamentos-chat")
def lista(request: Request, _: Sessao = Depends(exigir_dono)):
    return renderizar(request, "lancamentos_chat/lista.html", {
        "titulo": "Lançamentos do chat", "lancamentos": dados_lancamentos_chat.listar(),
    })


def _contexto(l, motivo="", erros=None, erro_geral=None):
    return {
        "titulo": "Desfazer lançamento", "l": l, "motivo": motivo, "erros": erros or {}, "erro_geral": erro_geral,
        "maximo": 300, "bloqueio": motivo_da_recusa(l, datetime.now(timezone.utc)),
    }


@router.get("/lancamentos-chat/{lancamento_id}/desfazer")
def formulario_desfazer(request: Request, lancamento_id: str, _: Sessao = Depends(exigir_dono)):
    return renderizar(request, _PAGINA, _contexto(_ou_404(lancamento_id)))


def _desfazer(request, sessao, lancamento_id, entrada):
    l = _ou_404(lancamento_id)
    contexto = _contexto(l, motivo=str(entrada.get("motivo") or "").strip())

    def acao():
        if contexto["bloqueio"]:
            raise ValueError(contexto["bloqueio"])
        motivo = ler_desfazimento(entrada)
        acoes_lancamentos_chat.desfazer(l["id"], motivo)
        return _concluir(request, sessao, "/lancamentos-chat", mensagens.lancamento_chat_desfeito(l["resumo"]))

    return _devolver_formulario(request, _PAGINA, contexto, acao)


@router.post("/lancamentos-chat/{lancamento_id}/desfazer", dependencies=[Depends(validar_csrf)])
async def desfazer(request: Request, lancamento_id: str, sessao: Sessao = Depends(exigir_dono)):
    return await run_in_threadpool(_desfazer, request, sessao, lancamento_id, await _entrada(request))
