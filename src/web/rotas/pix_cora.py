"""Auditoria dos pagamentos Pix confirmados pelo Cora (seção 25 do plano, etapa 5): lista só de leitura, sem ações
de editar, apagar ou aprovar — quem dá baixa é só o script agendado, pela RPC `rpc_cora_registrar_evento`.

Só o dono vê (a RLS de `eventos_pix_cora` já exige `is_dono()`); os dados do pagador não vão para cache."""

from urllib.parse import urlencode

from fastapi import APIRouter, Depends, Request

from src.domain import pix_cora_painel as regras
from src.domain.paginacao import OPCOES_POR_PAGINA, calcular_pagina
from src.web import dados_pix_cora
from src.web.dependencias import exigir_dono
from src.web.sessao import Sessao
from src.web.templates import renderizar

router = APIRouter()


def _inteiro(valor, padrao):
    try:
        return int(valor) if valor is not None else padrao
    except ValueError:
        return padrao


def _url(filtro: str, pagina: int = 1) -> str:
    parametros = {}
    if filtro != regras.FILTROS[0][0]:
        parametros["filtro"] = filtro
    if pagina > 1:
        parametros["pagina"] = pagina
    return "/pix-cora" + (f"?{urlencode(parametros)}" if parametros else "")


def _so_resultado(request: Request) -> bool:
    return (request.headers.get("HX-Request") == "true" and request.headers.get("HX-Target") == "resultado"
            and not request.headers.get("HX-History-Restore-Request"))


@router.get("/pix-cora")
def lista(request: Request, filtro: str | None = None, pagina: str | None = None, _: Sessao = Depends(exigir_dono)):
    filtro = regras.filtro_valido(filtro)
    dados = dados_pix_cora.eventos(filtro)
    recorte = calcular_pagina(len(dados["itens"]), _inteiro(pagina, 1), OPCOES_POR_PAGINA[0])
    itens = dados["itens"][recorte.inicio:recorte.fim]
    contexto = {
        "titulo": "Pix Cora", "itens": itens, "pagina": recorte, "filtro": filtro, "contagem": dados["contagem"],
        "chips": [(chave, rotulo, dados["contagem"][chave], _url(chave)) for chave, rotulo in regras.FILTROS],
        "url_anterior": _url(filtro, recorte.pagina - 1) if recorte.tem_anterior else None,
        "url_proxima": _url(filtro, recorte.pagina + 1) if recorte.tem_proxima else None,
        "status_rotulo": regras.STATUS_ROTULO, "status_tom": regras.STATUS_TOM,
    }
    return renderizar(request, "pix_cora/_resultado.html" if _so_resultado(request) else "pix_cora/lista.html", contexto)
