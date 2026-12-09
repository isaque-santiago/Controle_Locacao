"""Regras puras da página Cobranças do frontend web: abas, ordem e página.

A classificação em abas reaproveita `painel_cobrancas.pertence_a_aba` (a mesma do Streamlit)."""

from datetime import date
from decimal import Decimal

from src.domain.numero_whatsapp import normalizar_numero
from src.domain.paginacao import calcular_pagina
from src.domain.painel_cobrancas import pertence_a_aba

POR_PAGINA = 10
ABA_PADRAO = "hoje"
# (chave na URL, rótulo, nome usado em `pertence_a_aba`)
_ABAS = (
    ("hoje", "Hoje", "Hoje"),
    ("atrasadas", "Atrasadas", "Atrasadas"),
    ("proximos", "Próximos 7 dias", "Próximos 7 dias"),
    ("pagas", "Pagas", "Pagas"),
)
ABAS = tuple((chave, rotulo) for chave, rotulo, _ in _ABAS)
FORMAS_ROTULO = {
    "pix": "Pix",
    "dinheiro": "Dinheiro",
    "cartao": "Cartão",
    "transferencia": "Transferência",
    "outro": "Outro",
}
VAZIO = {
    "hoje": "Nenhuma cobrança vence hoje.",
    "atrasadas": "Nenhuma cobrança em atraso.",
    "proximos": "Nenhuma cobrança vence nos próximos 7 dias.",
    "pagas": "Nenhuma cobrança paga.",
}


def aba_valida(valor: str | None) -> str:
    return valor if valor in dict(ABAS) else ABA_PADRAO


def _data(valor) -> date:
    return valor if isinstance(valor, date) else date.fromisoformat(str(valor)[:10])


def classificar(linhas: list[dict], hoje: date) -> dict[str, list[dict]]:
    """Cobranças de cada aba (chave -> lista), na ordem em que chegaram."""
    return {
        chave: [c for c in linhas if pertence_a_aba(c["situacao"], _data(c["vencimento"]), nome, hoje)]
        for chave, _, nome in _ABAS
    }


def filtrar_por_busca(linhas: list[dict], busca: str | None) -> list[dict]:
    """Mantém as cobranças cujo cliente ou placa (com ou sem hífen) contém o texto; sem texto, devolve tudo."""
    termo = " ".join((busca or "").split()).casefold()
    if not termo:
        return linhas
    placa = termo.replace("-", "").replace(" ", "")
    return [
        c for c in linhas
        if termo in (c.get("cliente") or "").casefold() or (placa and placa in (c.get("placa") or "").casefold())
    ]


def ordenar(aba: str, linhas: list[dict]) -> list[dict]:
    """Pagas: pagamento mais recente primeiro. Demais abas: o vencimento mais antigo primeiro."""
    if aba == "pagas":
        return sorted(linhas, key=lambda c: str(c.get("pago_em") or ""), reverse=True)
    return sorted(linhas, key=lambda c: str(c["vencimento"]))


def montar_pagina(linhas: list[dict], pagina: int, por_pagina: int = POR_PAGINA):
    recorte = calcular_pagina(len(linhas), pagina, por_pagina)
    return linhas[recorte.inicio:recorte.fim], recorte


def resumo_da_aba(aba: str, linhas: list[dict]) -> dict | None:
    """Números do topo das abas Hoje e Atrasadas (quantidade e valores). Nas demais abas, None.

    Em Atrasadas, `encargos` é a soma dos encargos de hoje e `total` a soma do saldo com os encargos."""
    zero = Decimal("0.00")
    if aba == "atrasadas":
        return {
            "quantidade": len(linhas),
            "original": sum((Decimal(str(c["saldo"])) for c in linhas), zero),
            "encargos": sum((Decimal(str(c["encargos"]["encargos"])) for c in linhas), zero),
            "total": sum((Decimal(str(c["encargos"]["total"])) for c in linhas), zero),
        }
    if aba == "hoje":
        return {"quantidade": len(linhas), "total": sum((Decimal(str(c["saldo"])) for c in linhas), zero)}
    return None


def links_de_contato(telefone, whatsapp) -> dict:
    """Ligação (`tel:`) e WhatsApp (`wa.me`) do cliente, com o número normalizado. Quem não tem número válido fica None.

    Prefere o telefone para ligar e o WhatsApp para a conversa; cai para o outro campo quando o preferido não serve."""
    numero_ligacao = normalizar_numero(telefone) or normalizar_numero(whatsapp)
    numero_whatsapp = normalizar_numero(whatsapp) or normalizar_numero(telefone)
    return {
        "ligar": f"tel:+{numero_ligacao}" if numero_ligacao else None,
        "whatsapp": f"https://wa.me/{numero_whatsapp}" if numero_whatsapp else None,
    }
