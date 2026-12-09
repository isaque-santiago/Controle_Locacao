"""Fábrica do app FastAPI (Fase 1 da migração do frontend).

Rodar em desenvolvimento:  .venv\\Scripts\\python.exe executar_web.py
Rodar em produção:         uvicorn --factory src.web.app:criar_app --workers 1 --proxy-headers

Use SEMPRE um único worker: as sessões ficam na memória do processo (src/web/sessao.py).
"""

import logging
import os
from time import time

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from src.services.autenticacao import ServicoAutenticacao
from src.services.conector import servico_do_ambiente
from src.web.erros import registrar_tratadores
from src.web.lacre import CookiesDaSessao, lacre_do_ambiente
from src.web.selos_conector import conector_do_ambiente
from src.web.limitador import LimitadorTentativas
from src.web.rotas import autenticacao as rotas_autenticacao
from src.web.rotas import conector as rotas_conector
from src.web.rotas import lancamentos_chat as rotas_lancamentos_chat
from src.web.rotas import esqueci_senha as rotas_esqueci_senha
from src.web.rotas import componentes as rotas_componentes
from src.web.rotas import busca as rotas_busca
from src.web.rotas import previa as rotas_previa
from src.web.rotas import clientes as rotas_clientes
from src.web.rotas import cobrancas as rotas_cobrancas
from src.web.rotas import cobrancas_cancelamento as rotas_cobrancas_cancelamento
from src.web.rotas import cobrancas_acordo as rotas_cobrancas_acordo
from src.web.rotas import cobrancas_contato as rotas_cobrancas_contato
from src.web.rotas import cobrancas_mensagem as rotas_cobrancas_mensagem
from src.web.rotas import cobrancas_pagamento as rotas_cobrancas_pagamento
from src.web.rotas import clientes_formularios as rotas_clientes_formularios
from src.web.rotas import clientes_portal as rotas_clientes_portal
from src.web.rotas import clientes_whatsapp as rotas_clientes_whatsapp
from src.web.rotas import contratos as rotas_contratos
from src.web.rotas import contratos_encerramento as rotas_contratos_encerramento
from src.web.rotas import contratos_novo as rotas_contratos_novo
from src.web.rotas import mensagens as rotas_mensagens
from src.web.rotas import pix_cora as rotas_pix_cora
from src.web.rotas import motos as rotas_motos
from src.web.rotas import motos_formularios as rotas_motos_formularios
from src.web.rotas import manutencao as rotas_manutencao
from src.web.rotas import manutencao_registro as rotas_manutencao_registro
from src.web.rotas import manutencao_finalizacao as rotas_manutencao_finalizacao
from src.web.rotas import manutencao_catalogo as rotas_manutencao_catalogo
from src.web.rotas import dividas as rotas_dividas
from src.web.rotas import documentos as rotas_documentos
from src.web.rotas import configuracoes as rotas_configuracoes
from src.web.rotas import portal as rotas_portal
from src.web.rotas import portal_documentos as rotas_portal_documentos
from src.web.rotas import relatorios as rotas_relatorios
from src.web.rotas import documentos_comprovantes as rotas_documentos_comprovantes
from src.web.rotas import documentos_formularios as rotas_documentos_formularios
from src.web.rotas import documentos_regularizacao as rotas_documentos_regularizacao
from src.web.rotas import vistorias as rotas_vistorias
from src.web.rotas import vistorias_fotos as rotas_vistorias_fotos
from src.web.rotas import vistorias_registro as rotas_vistorias_registro
from src.web.rotas import paginas as rotas_paginas
from src.web.rotas import ajuda as rotas_ajuda
from src.web.rotas import administradores as rotas_administradores
from src.web.rotas import convite_administrador as rotas_convite_administrador
from src.web.seguranca import CabecalhosSeguranca, LimiteDeCorpo
from src.web.sessao import ArmazemSessoes
from src.web.templates import PASTA_ESTATICOS

logger = logging.getLogger(__name__)

# 10 falhas por e-mail/CPF e 20 por IP (IP de operadora pode ser compartilhado) em 15 min.
FALHAS_POR_IDENTIFICADOR = 10
FALHAS_POR_IP = 20
JANELA_LIMITE_SEGUNDOS = 900


def ambiente_de_desenvolvimento() -> bool:
    return os.getenv("LOCACAO_AMBIENTE", "").lower() == "dev"


def arquivo_de_sessoes(desenvolvimento: bool) -> str | None:
    """Arquivo onde o armazém espelha as sessões. Só existe em desenvolvimento e quando o `executar_web.py` (ou quem
    sobe o servidor) o pede por `LOCACAO_SESSOES_ARQUIVO`; em produção as sessões ficam só na memória."""
    return (os.getenv("LOCACAO_SESSOES_ARQUIVO") or None) if desenvolvimento else None


def criar_app(
    servico=None,
    armazem: ArmazemSessoes | None = None,
    relogio=time,
    desenvolvimento: bool | None = None,
    lacre=None,
    conector=None,
    servico_conector=None,
) -> FastAPI:
    """Monta o app. Os parâmetros existem para os testes injetarem fakes e um relógio."""
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)

    app.state.relogio = relogio
    app.state.servico = servico or ServicoAutenticacao()
    em_desenvolvimento = desenvolvimento if desenvolvimento is not None else ambiente_de_desenvolvimento()
    app.state.armazem = armazem or ArmazemSessoes(relogio=relogio, arquivo=arquivo_de_sessoes(em_desenvolvimento))
    app.state.lacre = lacre or lacre_do_ambiente(relogio)
    app.state.conector = conector or conector_do_ambiente(relogio)
    # As ferramentas do chat que falam com o banco; sem o usuário de serviço configurado (ou sem o conector ligado) só o ping funciona.
    app.state.conector_servico = servico_conector or (servico_do_ambiente() if app.state.conector.ativo else None)
    if conector is None and servico_conector is None and app.state.conector_servico is not None:
        # Revogação por pessoa (etapa 2, lacuna 2): só liga quando os dois lados são os de produção, que sabem
        # gravar e conferir conector_tokens pelas RPCs; um conector ou serviço injetado pelos testes, não.
        app.state.conector.usar_persistencia(app.state.conector_servico)
    app.state.limitador_conector = LimitadorTentativas(30, JANELA_LIMITE_SEGUNDOS, relogio)
    app.state.limitador_ip = LimitadorTentativas(
        FALHAS_POR_IP, JANELA_LIMITE_SEGUNDOS, relogio
    )
    app.state.limitador_identificador = LimitadorTentativas(
        FALHAS_POR_IDENTIFICADOR, JANELA_LIMITE_SEGUNDOS, relogio
    )

    app.add_middleware(CookiesDaSessao)
    app.add_middleware(LimiteDeCorpo)
    app.add_middleware(CabecalhosSeguranca)
    app.mount("/static", StaticFiles(directory=str(PASTA_ESTATICOS)), name="static")

    @app.get("/favicon.ico", include_in_schema=False)
    async def favicon():
        """Alguns navegadores (e leitores de feed, atalhos) pedem /favicon.ico direto, ignorando o <link rel="icon">; sem isto era 404 a cada página."""
        return FileResponse(PASTA_ESTATICOS / "icones" / "icone-192.png", media_type="image/png",
                            headers={"Cache-Control": "public, max-age=86400"})

    app.include_router(rotas_paginas.router)
    app.include_router(rotas_ajuda.router)
    app.include_router(rotas_administradores.router)
    app.include_router(rotas_convite_administrador.router)
    app.include_router(rotas_busca.router)
    app.include_router(rotas_previa.router)
    app.include_router(rotas_clientes_formularios.router)
    app.include_router(rotas_clientes_portal.router)
    app.include_router(rotas_clientes_whatsapp.router)
    app.include_router(rotas_clientes.router)
    # O assistente antes da ficha: /contratos/novo não pode cair em /contratos/{contrato_id}
    app.include_router(rotas_cobrancas_cancelamento.router)
    app.include_router(rotas_cobrancas_contato.router)
    app.include_router(rotas_cobrancas_acordo.router)
    app.include_router(rotas_cobrancas_mensagem.router)
    app.include_router(rotas_cobrancas_pagamento.router)
    app.include_router(rotas_cobrancas.router)
    app.include_router(rotas_contratos_novo.router)
    app.include_router(rotas_contratos_encerramento.router)
    app.include_router(rotas_contratos.router)
    app.include_router(rotas_manutencao_registro.router)
    app.include_router(rotas_manutencao_catalogo.router)
    app.include_router(rotas_manutencao.router)
    # As abas estáticas precisam vir antes de /manutencao/{id}/{acao}.
    app.include_router(rotas_manutencao_finalizacao.router)
    app.include_router(rotas_documentos_formularios.router)
    app.include_router(rotas_documentos_comprovantes.router)
    app.include_router(rotas_documentos_regularizacao.router)
    app.include_router(rotas_documentos.router)
    app.include_router(rotas_mensagens.router)
    app.include_router(rotas_pix_cora.router)
    app.include_router(rotas_dividas.router)
    app.include_router(rotas_relatorios.router)
    app.include_router(rotas_configuracoes.router)
    app.include_router(rotas_portal.router)
    app.include_router(rotas_portal_documentos.router)
    app.include_router(rotas_vistorias_registro.router)
    app.include_router(rotas_vistorias_fotos.router)
    app.include_router(rotas_vistorias.router)
    # Formulários antes da ficha: /motos/nova não pode cair em /motos/{moto_id}
    app.include_router(rotas_motos_formularios.router)
    app.include_router(rotas_motos.router)
    app.include_router(rotas_conector.router)
    app.include_router(rotas_lancamentos_chat.router)
    app.include_router(rotas_autenticacao.router)
    app.include_router(rotas_esqueci_senha.router)
    if desenvolvimento if desenvolvimento is not None else ambiente_de_desenvolvimento():
        app.include_router(rotas_componentes.router)

    registrar_tratadores(app)
    return app
