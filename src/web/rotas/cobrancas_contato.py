"""Registrar contato com o locatário (dono): o mesmo formulário em diálogo (HTMX) e em página (sem JavaScript).

Serve para anotar que houve ligação, WhatsApp, conversa ou outro contato, e o resultado. Se o cliente prometeu pagar, a data
da promessa é obrigatória. A regra fica em `domain/contatos_cobranca.py`, e a RPC confere de novo no banco ao gravar.
Depois de salvar, a tela volta para a aba onde a cobrança estava."""

from fastapi import APIRouter, Depends, HTTPException, Request
from starlette.concurrency import run_in_threadpool

from src.domain import contatos_cobranca as regras, formulario_pagamento, mensagens
from src.domain.valores import hoje_br
from src.web import acoes_cobrancas, dados_cobrancas
from src.web.dependencias import exigir_dono, validar_csrf
from src.web.rotas.cobrancas_na_lista import concluir_na_lista
from src.web.rotas.motos_formularios import _devolver_formulario, _entrada
from src.web.sessao import Sessao
from src.web.templates import renderizar

router = APIRouter()

_DIALOGO = "cobrancas/_form_contato.html"
_PAGINA = "cobrancas/contato.html"


def _htmx(request):
    return request.headers.get("HX-Request") == "true"


def _aberta_ou_404(cobranca_id):
    cobranca = dados_cobrancas.obter_para_pagamento(cobranca_id)
    if cobranca is None:
        raise HTTPException(status_code=404)
    return cobranca


def _contexto(c, entrada=None):
    entrada = entrada or {}
    return {
        "titulo": "Registrar contato", "c": c, "acao": f"/cobrancas/{c['id']}/contato",
        "tipos": tuple(regras.TIPOS.items()), "resultados": tuple(regras.RESULTADOS.items()),
        "tipo": entrada.get("tipo") or "ligacao", "resultado": entrada.get("resultado") or regras.PROMESSA,
        "promessa_para": entrada.get("promessa_para") or "", "nota": str(entrada.get("nota") or "").strip(),
        "maximo": regras.NOTA_MAXIMA, "erros": {}, "erro_geral": None,
    }


@router.get("/cobrancas/{cobranca_id}/contato")
def formulario_contato(request: Request, cobranca_id: str, _: Sessao = Depends(exigir_dono)):
    c = _aberta_ou_404(cobranca_id)
    return renderizar(request, _DIALOGO if _htmx(request) else _PAGINA, _contexto(c))


def _registrar(request, sessao, cobranca_id, entrada):
    c = _aberta_ou_404(cobranca_id)
    contexto = _contexto(c, entrada)

    def registrar():
        dados = regras.ler_contato(entrada, hoje_br())
        acoes_cobrancas.registrar_contato(c["id"], dados)
        aba = formulario_pagamento.aba_da_cobranca(c["situacao"], c["vencimento"], hoje_br())
        aviso = mensagens.contato_registrado(c.get("cliente") or "cliente", regras.RESULTADOS[dados["resultado"]])
        return concluir_na_lista(request, sessao, f"/cobrancas?aba={aba}", aviso)

    return _devolver_formulario(request, _DIALOGO if _htmx(request) else _PAGINA, contexto, registrar)


@router.post("/cobrancas/{cobranca_id}/contato", dependencies=[Depends(validar_csrf)])
async def registrar_contato(request: Request, cobranca_id: str, sessao: Sessao = Depends(exigir_dono)):
    return await run_in_threadpool(_registrar, request, sessao, cobranca_id, await _entrada(request))
