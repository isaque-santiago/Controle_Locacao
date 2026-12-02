"""Rodada da verificação de Pix pelo Cora (seção 25 do plano): consulta o extrato desde o fim da última rodada,
casa o pagador com um locatário e dá baixa automática nas cobranças abertas dele.

Uma execução (`executar`) faz, nesta ordem:
1. lê clientes, cobranças abertas e o checkpoint da última consulta (`rpc_cora_dados`);
2. consulta o extrato do Cora, do dia seguinte ao checkpoint (ou dos últimos `DIAS_RETROATIVOS_SEM_CHECKPOINT`
   dias, na primeira rodada) até hoje, paginando enquanto a página vier cheia;
3. para cada Pix recebido (`src/domain/extrato_cora.py`), casa o pagador e aloca o valor contra as cobranças
   abertas dele (`src/domain/pix_cora.py`) — tudo em Python, puro e testado;
4. grava cada evento (`rpc_cora_registrar_evento`, idempotente por `cora_entry_id`: rodar duas vezes não duplica).

O que não fecha com nenhuma cobrança fica só registrado (`ignorado`), sem pagamento algum: presume-se de outro
negócio do Alisson, já que a chave Pix é compartilhada (decisão do dono, seção 25.2.5).
"""

from collections import defaultdict
from datetime import date, timedelta

from src.domain.extrato_cora import interpretar_extrato
from src.domain.pix_cora import processar_pix_cora
from src.repositories import pix_cora as repo

DIAS_RETROATIVOS_SEM_CHECKPOINT = 7  # primeira rodada: não varre o extrato inteiro, só a última semana
POR_PAGINA = 500
LIMITE_PAGINAS = 20  # trava contra um laço sem fim se o Cora nunca parar de devolver páginas cheias

_CHAVE_DO_RESUMO = {"baixado": "baixados", "baixado_parcial": "baixados_parcial", "ignorado": "ignorados"}


def _agrupar_cobrancas(cobrancas: list) -> dict:
    por_cliente = defaultdict(list)
    for c in cobrancas:
        por_cliente[str(c["cliente_id"])].append(c)
    return por_cliente


def _janela(bruto: dict, hoje: date) -> tuple[date, date]:
    checkpoint = bruto.get("ultima_consulta_ate")
    if checkpoint:
        inicio = date.fromisoformat(checkpoint) + timedelta(days=1)
    else:
        inicio = hoje - timedelta(days=DIAS_RETROATIVOS_SEM_CHECKPOINT)
    return min(inicio, hoje), hoje


def _consultar_todas_as_paginas(cora, inicio: date, fim: date) -> list:
    pix_recebidos = []
    for pagina in range(1, LIMITE_PAGINAS + 1):
        resposta = cora.consultar_extrato(inicio, fim, pagina=pagina, por_pagina=POR_PAGINA)
        pix_recebidos.extend(interpretar_extrato(resposta))
        if len(resposta.get("entries") or []) < POR_PAGINA:
            break
    return pix_recebidos


def executar(cora, hoje: date, *, bruto: dict | None = None) -> dict:
    bruto = bruto if bruto is not None else repo.dados()
    clientes = bruto["clientes"]
    cobrancas_por_cliente = _agrupar_cobrancas(bruto["cobrancas"])
    inicio, fim = _janela(bruto, hoje)

    resumo = {"processados": 0, "baixados": 0, "baixados_parcial": 0, "ignorados": 0, "repetidos": 0}
    for pix in _consultar_todas_as_paginas(cora, inicio, fim):
        resultado = processar_pix_cora(pix.cpf_pagador, pix.nome_pagador, pix.valor, clientes, cobrancas_por_cliente)
        resposta = repo.registrar_evento({
            "cora_entry_id": pix.cora_entry_id,
            "payload_bruto": pix.bruto,
            "cpf_pagador": pix.cpf_pagador,
            "nome_pagador": pix.nome_pagador,
            "valor": str(pix.valor),
            "data_pagamento": pix.data.isoformat(),
            "cliente_id": resultado.cliente_id,
            "alocacoes": [{"cobranca_id": a.cobranca_id, "valor": str(a.valor)} for a in resultado.alocacoes],
            "valor_ignorado": str(resultado.valor_ignorado),
        })
        resumo["processados"] += 1
        if resposta["repetido"]:
            resumo["repetidos"] += 1
        else:
            resumo[_CHAVE_DO_RESUMO[resposta["status"]]] += 1

    repo.registrar_rodada("ok", consulta_ate=fim, resumo=resumo)
    return resumo
