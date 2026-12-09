"""Configurações: encargos por atraso, alertas e backup manual.

O formulário é uma página comum (sem diálogo): com erro volta a mesma página com a mensagem ao lado de cada campo; com
sucesso redireciona com o aviso. O backup é um POST (com CSRF) que responde com o ZIP para baixar, e a página continua
onde está. O arquivo traz dados pessoais, então só o dono o gera e a resposta nunca vai para cache."""

import logging

from fastapi import APIRouter, Depends, HTTPException, Request
from starlette.concurrency import run_in_threadpool
from starlette.responses import Response

from src.domain import erros as classificacao
from src.domain import formulario_configuracao as formulario, formulario_whatsapp, mensagens
from src.domain.formulario_moto import ErroDeCampos
from src.domain.whatsapp_painel import estado_da_instancia, tom_da_instancia
from src.domain.configuracoes import LIMITE_INTEIRO, campos_alterados
from src.domain.valores import hoje_br
from src.web import acoes_configuracoes, acoes_whatsapp, dados_configuracoes
from src.web.dependencias import exigir_dono, validar_csrf
from src.web.rotas.motos_formularios import _concluir, _devolver_formulario, _entrada
from src.web.sessao import Sessao
from src.web.templates import renderizar

router = APIRouter()
logger = logging.getLogger(__name__)
_PAGINA = "configuracoes/pagina.html"


def _contexto(config, valores, erros=None, erro_geral=None):
    return {
        "titulo": "Configurações", "v": valores, "erros": erros or {}, "erro_geral": erro_geral,
        "exemplo": dados_configuracoes.exemplo(config), "limite": LIMITE_INTEIRO,
        "w": formulario_whatsapp.valores_iniciais(config), "werros": {}, "werro_geral": None,
        "zap": {"estado": estado_da_instancia(config.get("whatsapp_ultimo_estado")),
                "tom": tom_da_instancia(config.get("whatsapp_ultimo_estado")),
                "ultima_rodada": config.get("whatsapp_ultima_rodada_em")},
    }


@router.get("/configuracoes")
def pagina(request: Request, _: Sessao = Depends(exigir_dono)):
    config = dados_configuracoes.obter()
    return renderizar(request, _PAGINA, _contexto(config, formulario.valores_iniciais(config)))


def _salvar(request, sessao, entrada):
    config = dados_configuracoes.obter()
    contexto = _contexto(config, formulario.texto_da_entrada(entrada))

    def gravar():
        dados = formulario.ler_configuracao(entrada)
        salvo = acoes_configuracoes.atualizar(dados)
        return _concluir(request, sessao, "/configuracoes", mensagens.configuracoes_salvas(campos_alterados(config, salvo)))

    return _devolver_formulario(request, _PAGINA, contexto, gravar)


@router.post("/configuracoes", dependencies=[Depends(validar_csrf)])
async def salvar(request: Request, sessao: Sessao = Depends(exigir_dono)):
    return await run_in_threadpool(_salvar, request, sessao, await _entrada(request))


@router.post("/configuracoes/backup", dependencies=[Depends(validar_csrf)])
async def backup(_: Sessao = Depends(exigir_dono)):
    arquivo = await run_in_threadpool(dados_configuracoes.gerar_backup)
    return Response(arquivo, media_type="application/zip",
                    headers={"Content-Disposition": f'attachment; filename="backup-{hoje_br().isoformat()}.zip"'})


@router.post("/configuracoes/historico-chats/planilha", dependencies=[Depends(validar_csrf)])
async def planilha_historico(_: Sessao = Depends(exigir_dono)):
    """Planilha de conferência do histórico dos chats. Só o dono; contém dados pessoais, então a resposta nunca vai para cache."""
    arquivo = await run_in_threadpool(dados_configuracoes.planilha_historico)
    return Response(arquivo, media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    headers={"Content-Disposition": f'attachment; filename="historico-chats-{hoje_br().isoformat()}.xlsx"'})


def _listar_historico_a_aplicar(request):
    """Mesma página, com a lista do que falta aplicar (nova/diverge, nos tipos que a ferramenta sabe gravar)."""
    config = dados_configuracoes.obter()
    contexto = _contexto(config, formulario.valores_iniciais(config))
    try:
        contexto["historico_a_aplicar"] = dados_configuracoes.historico_a_aplicar()
        status = 200
    except HTTPException:
        raise
    except Exception as erro:
        falha = classificacao.classificar_erro(erro)
        if falha.categoria == classificacao.SESSAO_EXPIRADA:
            raise
        logger.exception("Falha ao listar o histórico a aplicar")
        contexto["historico_erro"], status = falha.mensagem, (503 if falha.recuperavel else 500)
    return renderizar(request, _PAGINA, contexto, status=status)


@router.post("/configuracoes/historico-chats/listar", dependencies=[Depends(validar_csrf)])
async def listar_historico_a_aplicar(request: Request, _: Sessao = Depends(exigir_dono)):
    return await run_in_threadpool(_listar_historico_a_aplicar, request)


def _aplicar_historico(request, sessao, historico_id, ajustes_texto):
    """Aplica um registro do rascunho no financeiro. Fica sempre na mesma seção da página, com sucesso ou erro."""
    try:
        resultado = acoes_configuracoes.aplicar_historico(historico_id, ajustes_texto)
    except ValueError as erro:
        return _concluir(request, sessao, "/configuracoes#cfg-historico", tipo="erro", texto=str(erro))
    except HTTPException:
        raise
    except Exception as erro:
        falha = classificacao.classificar_erro(erro)
        if falha.categoria == classificacao.SESSAO_EXPIRADA:
            raise
        logger.exception("Falha ao aplicar o registro %s do histórico", historico_id)
        return _concluir(request, sessao, "/configuracoes#cfg-historico", tipo="erro", texto=falha.mensagem)
    return _concluir(request, sessao, "/configuracoes#cfg-historico", mensagens.historico_aplicado(resultado["resumo"]))


@router.post("/configuracoes/historico-chats/aplicar", dependencies=[Depends(validar_csrf)])
async def aplicar_historico(request: Request, sessao: Sessao = Depends(exigir_dono)):
    entrada = await _entrada(request)
    return await run_in_threadpool(_aplicar_historico, request, sessao, entrada.get("historico_id"), entrada.get("ajustes"))


def _procurar_orfaos(request):
    """Mesma página, com a lista dos arquivos órfãos para o dono conferir (formulário comum: funciona sem JavaScript)."""
    config = dados_configuracoes.obter()
    contexto = _contexto(config, formulario.valores_iniciais(config))
    try:
        contexto["orfaos"] = dados_configuracoes.procurar_arquivos_orfaos()
        status = 200
    except ValueError as erro:
        contexto["orfaos_erro"], status = str(erro), 422
    except HTTPException:
        raise
    except Exception as erro:
        falha = classificacao.classificar_erro(erro)
        if falha.categoria == classificacao.SESSAO_EXPIRADA:
            raise
        logger.exception("Falha ao procurar os arquivos órfãos")
        contexto["orfaos_erro"], status = falha.mensagem, (503 if falha.recuperavel else 500)
    return renderizar(request, _PAGINA, contexto, status=status)


@router.post("/configuracoes/arquivos-orfaos/procurar", dependencies=[Depends(validar_csrf)])
async def procurar_orfaos(request: Request, _: Sessao = Depends(exigir_dono)):
    return await run_in_threadpool(_procurar_orfaos, request)


def _apagar_orfaos(request, sessao):
    try:
        resultado = acoes_configuracoes.apagar_arquivos_orfaos()
    except ValueError as erro:
        return _concluir(request, sessao, "/configuracoes#cfg-orfaos", tipo="erro", texto=str(erro))
    except HTTPException:
        raise
    except Exception as erro:
        falha = classificacao.classificar_erro(erro)
        if falha.categoria == classificacao.SESSAO_EXPIRADA:
            raise
        logger.exception("Falha ao apagar os arquivos órfãos")
        return _concluir(request, sessao, "/configuracoes#cfg-orfaos", tipo="erro", texto=falha.mensagem)
    aviso = mensagens.arquivos_orfaos_apagados(resultado["apagados"], resultado["tamanho"], resultado["falhas"])
    return _concluir(request, sessao, "/configuracoes#cfg-orfaos", aviso)


@router.post("/configuracoes/arquivos-orfaos/apagar", dependencies=[Depends(validar_csrf)])
async def apagar_orfaos(request: Request, sessao: Sessao = Depends(exigir_dono)):
    """Não recebe lista nenhuma: apaga o que o banco aponta como órfão no momento do clique."""
    return await run_in_threadpool(_apagar_orfaos, request, sessao)


def _padronizar_acessos(request, sessao):
    try:
        resultado = acoes_configuracoes.padronizar_acessos_locatarios()
    except ValueError as erro:
        return _concluir(request, sessao, "/configuracoes#cfg-acessos", tipo="erro", texto=str(erro))
    except HTTPException:
        raise
    except Exception as erro:
        falha = classificacao.classificar_erro(erro)
        if falha.categoria == classificacao.SESSAO_EXPIRADA:
            raise
        logger.exception("Falha ao padronizar os acessos dos locatários")
        return _concluir(request, sessao, "/configuracoes#cfg-acessos", tipo="erro", texto=falha.mensagem)
    aviso = mensagens.acessos_padronizados(resultado["total"], len(resultado["falhas"]))
    return _concluir(request, sessao, "/configuracoes#cfg-acessos", aviso)


@router.post("/configuracoes/acessos-locatarios/padronizar", dependencies=[Depends(validar_csrf)])
async def padronizar_acessos(request: Request, sessao: Sessao = Depends(exigir_dono)):
    """Não recebe lista nenhuma: a Edge Function lê os acessos no banco e os padroniza."""
    return await run_in_threadpool(_padronizar_acessos, request, sessao)


def _listar_autorizacoes_conector(request):
    """Mesma página, com a lista de quem tem o conector autorizado hoje (etapa 2, lacuna 2)."""
    config = dados_configuracoes.obter()
    contexto = _contexto(config, formulario.valores_iniciais(config))
    try:
        contexto["autorizacoes_conector"] = dados_configuracoes.autorizacoes_conector()
        status = 200
    except HTTPException:
        raise
    except Exception as erro:
        falha = classificacao.classificar_erro(erro)
        if falha.categoria == classificacao.SESSAO_EXPIRADA:
            raise
        logger.exception("Falha ao listar quem autorizou o conector")
        contexto["conector_erro"], status = falha.mensagem, (503 if falha.recuperavel else 500)
    return renderizar(request, _PAGINA, contexto, status=status)


@router.post("/configuracoes/conector/listar", dependencies=[Depends(validar_csrf)])
async def listar_autorizacoes_conector(request: Request, _: Sessao = Depends(exigir_dono)):
    return await run_in_threadpool(_listar_autorizacoes_conector, request)


def _revogar_conector(request, sessao, usuario_id):
    try:
        nome = next((a["nome"] or "esse administrador" for a in dados_configuracoes.autorizacoes_conector()
                     if a["usuario_id"] == usuario_id), "esse administrador")
        acoes_configuracoes.revogar_conector(usuario_id)
    except HTTPException:
        raise
    except Exception as erro:
        falha = classificacao.classificar_erro(erro)
        if falha.categoria == classificacao.SESSAO_EXPIRADA:
            raise
        logger.exception("Falha ao revogar o acesso do conector para %s", usuario_id)
        return _concluir(request, sessao, "/configuracoes#cfg-conector", tipo="erro", texto=falha.mensagem)
    return _concluir(request, sessao, "/configuracoes#cfg-conector", mensagens.conector_revogado(nome))


@router.post("/configuracoes/conector/revogar", dependencies=[Depends(validar_csrf)])
async def revogar_conector(request: Request, sessao: Sessao = Depends(exigir_dono)):
    entrada = await _entrada(request)
    return await run_in_threadpool(_revogar_conector, request, sessao, entrada.get("usuario_id"))


def _salvar_whatsapp(request, sessao, entrada):
    """Controles do envio de WhatsApp: formulário próprio, com erros ao lado dos campos dele."""
    config = dados_configuracoes.obter()
    contexto = _contexto(config, formulario.valores_iniciais(config))
    contexto["w"] = formulario_whatsapp.texto_da_entrada(entrada)
    try:
        dados = formulario_whatsapp.ler_whatsapp(entrada)
        acoes_whatsapp.atualizar_controles(dados)
        return _concluir(request, sessao, "/configuracoes#cfg-whatsapp",
                         mensagens.whatsapp_controles_salvos(dados["whatsapp_ativo"], dados["whatsapp_modo_teste"]))
    except ErroDeCampos as erro:
        contexto.update(werros=erro.erros, werro_geral="Corrija os campos destacados.")
        status = 422
    except ValueError as erro:
        contexto.update(werro_geral=str(erro))
        status = 422
    except HTTPException:
        raise
    except Exception as erro:
        falha = classificacao.classificar_erro(erro)
        if falha.categoria == classificacao.SESSAO_EXPIRADA:
            raise
        logger.exception("Falha ao gravar os controles do WhatsApp")
        contexto.update(werro_geral=falha.mensagem)
        status = 503 if falha.recuperavel else 500
    return renderizar(request, _PAGINA, contexto, status=status)


@router.post("/configuracoes/whatsapp", dependencies=[Depends(validar_csrf)])
async def salvar_whatsapp(request: Request, sessao: Sessao = Depends(exigir_dono)):
    return await run_in_threadpool(_salvar_whatsapp, request, sessao, await _entrada(request))
