"""Regras de exibição da auditoria de Pix verificados pelo Cora (seção 25, etapa 5): filtros, rótulos e o que
mostrar na lista. Um evento é um dicionário simples: `id, processado_em, data_pagamento, cpf_pagador, nome_pagador,
valor, cliente_id, cliente` (nome, ou `None` se o CPF+nome não bateu com nenhum locatário), `status`
(`baixado`, `baixado_parcial` ou `ignorado`), `valor_ignorado`, `alocacoes` (lista de `{cobranca_id, valor}`,
podendo vir com `numero` e `vencimento` da cobrança quando enriquecida pelo serviço).

Tela só de leitura (auditoria): nenhuma regra aqui grava nada."""

from src.domain.formatadores import mascarar_cpf

STATUS_ROTULO = {"baixado": "Baixado", "baixado_parcial": "Baixado em parte", "ignorado": "Ignorado"}
STATUS_TOM = {"baixado": "ok", "baixado_parcial": "atencao", "ignorado": "neutro"}

FILTROS = (("todos", "Todos"), ("baixado", "Baixados"), ("baixado_parcial", "Baixados em parte"), ("ignorado", "Ignorados"))
_STATUS_DO_FILTRO = {"baixado": ("baixado",), "baixado_parcial": ("baixado_parcial",), "ignorado": ("ignorado",)}


def filtro_valido(valor: str | None) -> str:
    return valor if valor in dict(FILTROS) else FILTROS[0][0]


def filtrar(eventos: list[dict], filtro: str) -> list[dict]:
    status = _STATUS_DO_FILTRO.get(filtro)
    return [e for e in eventos if status is None or e["status"] in status]


def contar_por_filtro(eventos: list[dict]) -> dict[str, int]:
    return {chave: len(filtrar(eventos, chave)) for chave, _ in FILTROS}


def achatar(registro: dict, cobrancas_por_id: dict[str, dict] | None = None) -> dict:
    """Evento como vem do banco (com `clientes` embutido) no formato desta página, com as alocações
    completadas pelos dados da cobrança (`numero`, `vencimento`) quando `cobrancas_por_id` os tem."""
    cobrancas_por_id = cobrancas_por_id or {}
    base = {k: v for k, v in registro.items() if k != "clientes"}
    cliente = registro.get("clientes") or {}
    base["cliente"] = cliente.get("nome") if isinstance(cliente, dict) else None
    base["cpf_mascarado"] = mascarar_cpf(registro.get("cpf_pagador") or "")
    base["alocacoes"] = [{**alocacao, **cobrancas_por_id.get(alocacao.get("cobranca_id"), {})} for alocacao in (registro.get("alocacoes") or [])]
    return base
