"""Leitura do extrato da conta do Alisson no Cora (seção 25 do plano). Funções puras.

A verificação do Pix não é por webhook (a documentação pública do Cora não tem um evento de "Pix recebido"; o
webhook do Cora, quando existe, não carrega nem CPF nem valor, só avisa para consultar a API). É por **consulta
periódica ao extrato** (`GET /bank-statement/statement` ou caminho equivalente da Integração Direta — a confirmar,
seção 25.3 do plano), do jeito que `src/services/cora.py` devolve.

Cada item de `entries` é um lançamento; só os de **entrada de Pix** interessam aqui. Pelo que a documentação do
Cora mostra hoje (sem confirmação explícita de que todo crédito Pix vem assim): `type == "CREDIT"` e
`transaction.type == "PIX"`; o pagador vem em `transaction.counterParty` (`name`, `identity` — só dígitos do
CPF/CNPJ). Qualquer outro lançamento (saída, boleto, transferência comum) é ignorado aqui, sem erro: não é Pix
de entrada e não interessa a esta verificação.
"""

from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal

from src.domain.entradas import apenas_digitos

TIPO_LANCAMENTO_CREDITO = "CREDIT"
TIPO_TRANSACAO_PIX = "PIX"
_CENTAVOS = Decimal("0.01")


@dataclass(frozen=True)
class PixRecebido:
    cora_entry_id: str
    cpf_pagador: str
    nome_pagador: str
    valor: Decimal
    data: date
    bruto: dict


def _data_do_lancamento(criado_em: str) -> date:
    # Formato observado na documentação: "2023-04-06T09:00:00+00" (offset sem minutos).
    texto = str(criado_em or "")
    if texto.endswith("+00"):
        texto += ":00"
    try:
        return datetime.fromisoformat(texto).date()
    except ValueError:
        raise ValueError(f"Data de lançamento do Cora fora do formato esperado: {criado_em!r}.")


def interpretar_lancamento(lancamento: dict) -> PixRecebido | None:
    """Um lançamento do extrato do Cora, ou `None` se não for entrada de Pix (não é desta verificação).

    Levanta `ValueError` só quando parece ser entrada de Pix mas falta algo essencial (`amount`, `id` ou o
    pagador) — isso é um problema de formato para investigar, não um lançamento para ignorar em silêncio."""
    if not isinstance(lancamento, dict):
        raise ValueError("Lançamento do extrato do Cora não é um objeto.")
    if lancamento.get("type") != TIPO_LANCAMENTO_CREDITO:
        return None
    transacao = lancamento.get("transaction") or {}
    if not isinstance(transacao, dict) or transacao.get("type") != TIPO_TRANSACAO_PIX:
        return None

    entry_id = lancamento.get("id")
    contraparte = transacao.get("counterParty") or {}
    amount = lancamento.get("amount")
    if not entry_id or not isinstance(contraparte, dict) or amount is None:
        raise ValueError(f"Lançamento de Pix do Cora sem id, valor ou contraparte: {lancamento!r}.")

    cpf = apenas_digitos(contraparte.get("identity"))
    nome = str(contraparte.get("name") or "").strip()
    if not cpf or not nome:
        raise ValueError(f"Lançamento de Pix do Cora sem CPF ou nome do pagador: {lancamento!r}.")

    return PixRecebido(
        cora_entry_id=str(entry_id),
        cpf_pagador=cpf,
        nome_pagador=nome,
        valor=(Decimal(amount) / 100).quantize(_CENTAVOS),
        data=_data_do_lancamento(lancamento.get("createdAt")),
        bruto=lancamento,
    )


def interpretar_extrato(resposta: dict) -> list[PixRecebido]:
    """Todos os Pix recebidos de uma página de resposta de `GET /bank-statement/statement` (chave `entries`)."""
    entradas = resposta.get("entries") if isinstance(resposta, dict) else None
    if not isinstance(entradas, list):
        raise ValueError("Resposta do extrato do Cora sem a lista 'entries'.")
    recebidos = []
    for lancamento in entradas:
        pix = interpretar_lancamento(lancamento)
        if pix is not None:
            recebidos.append(pix)
    return recebidos
