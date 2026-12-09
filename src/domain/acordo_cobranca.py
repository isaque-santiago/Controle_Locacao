"""Acordo com o locatário sobre uma cobrança em atraso (seção 26, Fase 4; desenho do cell-pag: `Acordo`/`aplicar_acordo`).

Regras:
* **Perdão de encargos**: um valor (não tudo ou nada) abatido dos encargos cobrados. O encargo dos dias seguintes continua
  correndo. Não pode passar do encargo que está sendo cobrado hoje.
* **Nova data**: a data de vencimento muda para uma data depois da atual e que não esteja no passado. O perdão acumulado
  volta a zero, porque o atraso recomeça a contar da nova data. A data antiga fica em `vencimento_original`.
* Um acordo pode ser **desfeito** enquanto a cobrança não tem pagamento e não há acordo mais novo por cima.
"""

from datetime import date
from decimal import Decimal

from src.domain.entradas import decimal_campo
from src.domain.formulario_moto import ErroDeCampos, _coletar, _data_iso, _texto
from src.domain.mensagens import moeda

PERDAO = "perdao_encargos"
NOVA_DATA = "nova_data"
TIPOS = {PERDAO: "Perdoar encargos", NOVA_DATA: "Nova data de vencimento"}
NOTA_MAXIMA = 200
_ZERO = Decimal("0.00")
_SITUACOES_NEGOCIAVEIS = ("aberta", "atrasada")


def motivo_para_nao_negociar(cobranca: dict) -> str:
    """Por que a cobrança não aceita acordo; vazio quando aceita."""
    if cobranca.get("situacao") not in _SITUACOES_NEGOCIAVEIS:
        return "Esta cobrança não pode ser negociada."
    return ""


def aplicar_perdao(encargos: dict, perdoado) -> dict:
    """Abate o perdão do encargo calculado. O perdão nunca deixa o encargo negativo; o total acompanha o abatimento."""
    perdoado = Decimal(str(perdoado or 0))
    if perdoado <= 0 or encargos["encargos"] <= 0:
        return {**encargos, "perdoado": _ZERO}
    abatido = min(perdoado, encargos["encargos"])
    return {**encargos, "encargos": encargos["encargos"] - abatido, "total": encargos["total"] - abatido, "perdoado": abatido}


def pode_desfazer(acordo: dict, cobranca_tem_pagamento: bool, tem_acordo_mais_novo: bool) -> bool:
    """O acordo ainda pode ser desfeito: ativo, sem pagamento na cobrança e sem acordo mais novo por cima."""
    return acordo.get("desfeito_em") is None and not cobranca_tem_pagamento and not tem_acordo_mais_novo


def ler_negociacao(entrada: dict, cobranca: dict, encargos_de_hoje: Decimal, hoje: date) -> dict:
    """Valida o formulário do acordo. `encargos_de_hoje` é o encargo que o perdão pode abater (já com perdão anterior descontado)."""
    erros: dict[str, str] = {}
    tipo = _texto(entrada, "tipo")
    if tipo not in TIPOS:
        erros["tipo"] = "Escolha o tipo de acordo."
    perdoado = None
    nova_data = None
    if tipo == PERDAO:
        perdoado = _coletar(erros, "encargos_perdoados", decimal_campo, entrada.get("encargos_perdoados"), "Encargos a perdoar", positivo=True)
        if perdoado is not None and perdoado > encargos_de_hoje:
            erros["encargos_perdoados"] = f"O perdão não pode passar de {moeda(encargos_de_hoje)}, que são os encargos de hoje."
    elif tipo == NOVA_DATA:
        nova_data = _coletar(erros, "nova_data", _data_iso_obrigatoria, _texto(entrada, "nova_data"))
        vencimento = cobranca["vencimento"]
        vencimento = vencimento if isinstance(vencimento, date) else date.fromisoformat(str(vencimento)[:10])
        if nova_data is not None:
            if nova_data <= vencimento:
                erros["nova_data"] = "A nova data precisa ser depois do vencimento atual."
            elif nova_data < hoje:
                erros["nova_data"] = "A nova data não pode estar no passado."
    nota = _texto(entrada, "nota")
    if len(nota) > NOTA_MAXIMA:
        erros["nota"] = f"Anotação: use no máximo {NOTA_MAXIMA} caracteres."
    if erros:
        raise ErroDeCampos(erros)
    return {"tipo": tipo, "encargos_perdoados": perdoado, "nova_data": nova_data, "nota": nota}


def _data_iso_obrigatoria(texto: str) -> date:
    return date.fromisoformat(_data_iso(texto, "Nova data", True))
