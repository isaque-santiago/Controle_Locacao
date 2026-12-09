"""Acordo com o locatário sobre uma cobrança em atraso (dono): perdão de encargos ou nova data, em diálogo (HTMX) ou página.

A regra fica em `domain/acordo_cobranca.py`, e a gravação é a RPC (uma transação). Desfazer um acordo é um formulário na linha,
enquanto a cobrança não tiver pagamento e não houver acordo mais novo. Depois de salvar, a tela volta para a aba certa."""

from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Request
from starlette.concurrency import run_in_threadpool

from src.domain import acordo_cobranca as regras, formulario_pagamento, mensagens
from src.domain.mensagens import moeda
from src.domain.valores import hoje_br
from src.web import acoes_cobrancas, dados_cobrancas
from src.web.dependencias import exigir_dono, validar_csrf
from src.web.rotas.cobrancas_na_lista import concluir_na_lista
from src.web.rotas.motos_formularios import _concluir, _devolver_formulario, _entrada
from src.web.sessao import Sessao
from src.web.templates import renderizar

router = APIRouter()

_DIALOGO = "cobrancas/_form_negociar.html"
_PAGINA = "cobrancas/negociar.html"


def _htmx(request):
    return request.headers.get("HX-Request") == "true"


def _aberta_ou_404(cobranca_id):
    cobranca = dados_cobrancas.obter_para_pagamento(cobranca_id)
    if cobranca is None:
        raise HTTPException(status_code=404)
    return cobranca


def _contexto(c, entrada=None):
    entrada = entrada or {}
    encargos_hoje = dados_cobrancas.encargos_em(c, hoje_br())["encargos"]
    return {
        "titulo": "Negociar cobrança", "c": c, "acao": f"/cobrancas/{c['id']}/negociar",
        "tipos": tuple(regras.TIPOS.items()), "tipo": entrada.get("tipo") or regras.PERDAO,
        "encargos_perdoados": entrada.get("encargos_perdoados") or "", "nova_data": entrada.get("nova_data") or "",
        "nota": str(entrada.get("nota") or "").strip(), "encargos_hoje": encargos_hoje,
        "maximo": regras.NOTA_MAXIMA, "erros": {}, "erro_geral": None,
    }


@router.get("/cobrancas/{cobranca_id}/negociar")
def formulario_acordo(request: Request, cobranca_id: str, _: Sessao = Depends(exigir_dono)):
    c = _aberta_ou_404(cobranca_id)
    return renderizar(request, _DIALOGO if _htmx(request) else _PAGINA, _contexto(c))


def _descricao(dados):
    if dados["tipo"] == regras.PERDAO:
        return f"perdão de {moeda(dados['encargos_perdoados'])} dos encargos"
    return f"nova data de vencimento {dados['nova_data']:%d/%m/%Y}"


def _negociar(request, sessao, cobranca_id, entrada):
    c = _aberta_ou_404(cobranca_id)
    contexto = _contexto(c, entrada)

    def negociar():
        hoje = hoje_br()
        dados = regras.ler_negociacao(entrada, c, contexto["encargos_hoje"], hoje)
        acoes_cobrancas.negociar_cobranca(c["id"], dados)
        vencimento = dados["nova_data"] or c["vencimento"]
        situacao = "aberta" if dados["nova_data"] else c["situacao"]
        aba = formulario_pagamento.aba_da_cobranca(situacao, vencimento, hoje)
        aviso = mensagens.acordo_registrado(c.get("cliente") or "cliente", _descricao(dados))
        return concluir_na_lista(request, sessao, f"/cobrancas?aba={aba}", aviso)

    return _devolver_formulario(request, _DIALOGO if _htmx(request) else _PAGINA, contexto, negociar)


@router.post("/cobrancas/{cobranca_id}/negociar", dependencies=[Depends(validar_csrf)])
async def negociar(request: Request, cobranca_id: str, sessao: Sessao = Depends(exigir_dono)):
    return await run_in_threadpool(_negociar, request, sessao, cobranca_id, await _entrada(request))


@router.post("/cobrancas/acordos/{acordo_id}/desfazer", dependencies=[Depends(validar_csrf)])
async def desfazer_acordo(request: Request, acordo_id: str, sessao: Sessao = Depends(exigir_dono)):
    return await run_in_threadpool(_desfazer, request, sessao, acordo_id)


def _desfazer(request, sessao, acordo_id):
    acordo = dados_cobrancas.obter_acordo(acordo_id)
    if acordo is None:
        raise HTTPException(status_code=404)
    hoje = hoje_br()
    if acordo["tipo"] == regras.NOVA_DATA:
        vencimento = date.fromisoformat(str(acordo["vencimento_anterior"])[:10])
        situacao = "atrasada" if vencimento < hoje else "aberta"
    else:
        c = dados_cobrancas.obter_para_pagamento(acordo["cobranca_id"])
        vencimento, situacao = (c["vencimento"], c["situacao"]) if c else (hoje, "atrasada")
        vencimento = date.fromisoformat(str(vencimento)[:10])
    destino = f"/cobrancas?aba={formulario_pagamento.aba_da_cobranca(situacao, vencimento, hoje)}"
    try:
        acoes_cobrancas.desfazer_acordo(acordo_id)
    except ValueError as erro:
        return _concluir(request, sessao, destino, tipo="erro", texto=str(erro))
    return _concluir(request, sessao, destino, mensagens.acordo_desfeito())
