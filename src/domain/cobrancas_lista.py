"""Regras puras da página Cobranças do frontend web: abas, ordem e página.

A classificação em abas reaproveita `painel_cobrancas.pertence_a_aba` (a mesma do Streamlit)."""

from datetime import date, timedelta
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
    ("proximos", "Próximas cobranças", "Próximos 7 dias"),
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
    "proximos": "Nenhuma cobrança vence nesta janela de dias.",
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
    """Números do topo das abas Hoje, Atrasadas e Próximas cobranças (quantidade e valores). Nas demais abas, None.

    Em Atrasadas, `encargos` é a soma dos encargos de hoje e `total` a soma do saldo com os encargos."""
    zero = Decimal("0.00")
    if aba == "atrasadas":
        return {
            "quantidade": len(linhas),
            "original": sum((Decimal(str(c["saldo"])) for c in linhas), zero),
            "encargos": sum((Decimal(str(c["encargos"]["encargos"])) for c in linhas), zero),
            "total": sum((Decimal(str(c["encargos"]["total"])) for c in linhas), zero),
        }
    if aba in ("hoje", "proximos"):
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


JANELAS_PROXIMAS = (7, 14, 30)
JANELA_PADRAO = 7
DIAS_DA_SEMANA = ("segunda-feira", "terça-feira", "quarta-feira", "quinta-feira", "sexta-feira", "sábado", "domingo")


def janela_valida(valor) -> int:
    """Janela de dias da aba Próximas cobranças; valor fora de 7, 14 ou 30 volta para 7."""
    try:
        dias = int(valor)
    except (TypeError, ValueError):
        return JANELA_PADRAO
    return dias if dias in JANELAS_PROXIMAS else JANELA_PADRAO


def proximas_na_janela(linhas: list[dict], hoje: date, dias: int) -> list[dict]:
    """Cobranças em aberto que vencem depois de hoje, até `dias` dias à frente (inclusive)."""
    limite = hoje + timedelta(days=dias)
    return [c for c in linhas if c["situacao"] in ("aberta", "atrasada") and hoje < _data(c["vencimento"]) <= limite]


def agrupar_por_dia(linhas: list[dict]) -> list[dict]:
    """Cobranças agrupadas pela data de vencimento, em ordem de data, com o total de cada dia."""
    grupos: dict[date, list[dict]] = {}
    for c in sorted(linhas, key=lambda c: str(c["vencimento"])):
        grupos.setdefault(_data(c["vencimento"]), []).append(c)
    return [
        {
            "data": dia,
            "id": f"dia-{dia.isoformat()}",
            "dia_da_semana": DIAS_DA_SEMANA[dia.weekday()],
            "itens": itens,
            "total": sum((Decimal(str(c["saldo"])) for c in itens), Decimal("0.00")),
        }
        for dia, itens in grupos.items()
    ]


def iniciais(nome: str | None) -> str:
    """Até duas iniciais do nome (primeira e última palavra com letras), para o avatar; vazio vira "?".
    Pontuação e parênteses não viram inicial: "Cabeça (Júnior)" dá "CJ"."""
    partes = [letras for letras in ("".join(ch for ch in palavra if ch.isalpha()) for palavra in (nome or "").split()) if letras]
    if not partes:
        return "?"
    if len(partes) == 1:
        return partes[0][:2].upper()
    return (partes[0][0] + partes[-1][0]).upper()

MESES = (
    "janeiro", "fevereiro", "março", "abril", "maio", "junho",
    "julho", "agosto", "setembro", "outubro", "novembro", "dezembro",
)


def data_por_extenso(dia: date) -> str:
    """Data por extenso no padrão do cabeçalho de Cobrar hoje: `quarta-feira, 9 de dezembro de 2026`."""
    return f"{DIAS_DA_SEMANA[dia.weekday()]}, {dia.day} de {MESES[dia.month - 1]} de {dia.year}"
