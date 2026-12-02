"""Verificação de Pix recebido pelo Cora (seção 25 do plano). Funções puras.

O Pix é estático, na chave do Alisson; o Cora só avisa que um Pix chegou. A chave é compartilhada com outros
negócios do Alisson, então um evento do Cora pode não ser da locação. O casamento é por CPF e nome do pagador
(o Cora não informa telefone/WhatsApp); a baixa é automática e pode ser parcial, contra as cobranças abertas
mais antigas primeiro. O que não fecha com nenhuma cobrança aberta aqui é ignorado, sem pendência: presume-se
que é de outro negócio do Alisson (decisão do dono, 02/12/2026).

Dinheiro sempre em Decimal.
"""

import re
import unicodedata
from dataclasses import dataclass, field
from decimal import Decimal

from src.domain.entradas import apenas_digitos


def _simplificar(texto) -> str:
    sem_acento = unicodedata.normalize("NFKD", str(texto or "")).encode("ascii", "ignore").decode()
    return re.sub(r"\s+", " ", sem_acento.lower()).strip()


def _nomes_batem(nome_pagador: str, nome_cliente: str) -> bool:
    """Todas as palavras (2+ letras) do nome do pagador aparecem no nome do cliente, numa ordem qualquer.
    Tolera abreviação ao final ("Isaque Santiago Costa" casa com "Isaque Santiago"), mas não um nome bem diferente."""
    palavras_pagador = [p for p in _simplificar(nome_pagador).split() if len(p) >= 2]
    palavras_cliente = set(_simplificar(nome_cliente).split())
    return bool(palavras_pagador) and all(p in palavras_cliente for p in palavras_pagador)


def casar_cliente(cpf_pagador: str, nome_pagador: str, clientes: list) -> dict | None:
    """O cliente ({"id", "cpf", "nome", ...}) cujo CPF é igual ao do pagador e cujo nome bate — ou `None` se não
    houver nenhum cliente com esse CPF, ou o nome não bater (o CPF sozinho não basta: é a trava se o Cora mandar
    um CPF que não é de locatário nenhum, ou se algo saiu errado)."""
    cpf = apenas_digitos(cpf_pagador)
    if not cpf:
        return None
    for cliente in clientes:
        if apenas_digitos(cliente.get("cpf")) == cpf and _nomes_batem(nome_pagador, cliente.get("nome")):
            return cliente
    return None


@dataclass(frozen=True)
class Alocacao:
    cobranca_id: str
    valor: Decimal


@dataclass(frozen=True)
class ResultadoAlocacao:
    alocacoes: list = field(default_factory=list)
    valor_ignorado: Decimal = Decimal("0.00")


def alocar_pagamento(valor: Decimal, cobrancas: list) -> ResultadoAlocacao:
    """Aloca `valor` contra as `cobrancas` abertas (cada uma `{"id", "saldo", "vencimento"}`), a de vencimento
    mais antigo primeiro, inclusive em parte. O que sobrar sem cobrança para baixar é `valor_ignorado` (sem
    gerar pendência: seção 25.2.5 do plano)."""
    valor = Decimal(valor)
    if valor <= 0:
        return ResultadoAlocacao([], Decimal("0.00"))

    restante = valor
    alocacoes = []
    for cobranca in sorted(cobrancas, key=lambda c: c["vencimento"]):
        if restante <= 0:
            break
        saldo = Decimal(str(cobranca["saldo"]))
        if saldo <= 0:
            continue
        baixa = min(restante, saldo)
        alocacoes.append(Alocacao(cobranca_id=str(cobranca["id"]), valor=baixa))
        restante -= baixa
    return ResultadoAlocacao(alocacoes, restante)


@dataclass(frozen=True)
class ResultadoPixCora:
    cliente_id: str | None
    alocacoes: list
    valor_ignorado: Decimal


def processar_pix_cora(cpf_pagador: str, nome_pagador: str, valor: Decimal, clientes: list, cobrancas_por_cliente: dict) -> ResultadoPixCora:
    """Junta o casamento do pagador com a alocação do valor. `cobrancas_por_cliente` é `{cliente_id: [cobranças]}`.
    Sem cliente identificado, ou sem cobranças abertas dele, o valor inteiro é ignorado."""
    cliente = casar_cliente(cpf_pagador, nome_pagador, clientes)
    if cliente is None:
        return ResultadoPixCora(None, [], Decimal(valor))
    cobrancas = cobrancas_por_cliente.get(str(cliente["id"]), [])
    resultado = alocar_pagamento(valor, cobrancas)
    return ResultadoPixCora(str(cliente["id"]), resultado.alocacoes, resultado.valor_ignorado)
