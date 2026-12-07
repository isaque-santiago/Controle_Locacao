"""Tela de Ajuda: uma explicação de cada parte do sistema, com busca e os atalhos de teclado."""

from fastapi import APIRouter, Depends, Query, Request

from src.config import get_suporte_whatsapp
from src.web import dados_ajuda
from src.web.dependencias import exigir_dono
from src.web.sessao import Sessao
from src.web.templates import renderizar

router = APIRouter()


@router.get("/ajuda")
def ajuda(
    request: Request,
    busca: str | None = Query(default=None),
    cat: str | None = Query(default=None),
    _: Sessao = Depends(exigir_dono),
):
    busca = (busca or "").strip() or None
    categorias = dados_ajuda.buscar(busca) if busca else dados_ajuda.listar()
    selecionada = next((c for c in categorias if c.chave == cat), categorias[0] if categorias else None)
    return renderizar(request, "ajuda/pagina.html", {
        "titulo": "Ajuda",
        "categorias": categorias,
        "selecionada": selecionada,
        "busca": busca or "",
        "suporte_whatsapp": get_suporte_whatsapp(),
    })
