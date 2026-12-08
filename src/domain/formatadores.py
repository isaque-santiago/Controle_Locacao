"""Formatação de moeda (R$), data (dd/mm/aaaa), placa e CPF mascarado."""


def formatar_moeda(valor) -> str:
    from decimal import Decimal

    numero = f"{Decimal(str(valor or 0)):,.2f}"
    return "R$ " + numero.replace(",", "X").replace(".", ",").replace("X", ".")


def formatar_moeda_compacta(valor) -> str:
    """R$ sem centavos, para leituras grandes tipo odômetro (painel do Dashboard)."""
    from decimal import Decimal, ROUND_HALF_UP

    numero = Decimal(str(valor or 0)).quantize(Decimal("1"), rounding=ROUND_HALF_UP)
    texto = f"{numero:,}".replace(",", ".")
    return "R$ " + texto


def formatar_data(data) -> str:
    from datetime import date, datetime

    if not data:
        return "—"
    if isinstance(data, (date, datetime)):
        return data.strftime("%d/%m/%Y")
    return date.fromisoformat(str(data)[:10]).strftime("%d/%m/%Y")


_MESES = (
    "Janeiro", "Fevereiro", "Março", "Abril", "Maio", "Junho",
    "Julho", "Agosto", "Setembro", "Outubro", "Novembro", "Dezembro",
)


def formatar_mes(ano_mes) -> str:
    """'2026-09' (ou uma data ISO) -> 'Setembro de 2026'."""
    ano, mes = str(ano_mes)[:7].split("-")
    return f"{_MESES[int(mes) - 1]} de {ano}"


def formatar_placa(placa: str) -> str:
    placa = placa.upper().replace("-", "")
    return placa[:3] + "-" + placa[3:] if len(placa) == 7 else placa


def mascarar_cpf(cpf: str) -> str:
    digitos = "".join(c for c in cpf if c.isdigit())
    return "***." + digitos[3:6] + ".***-**" if len(digitos) == 11 else "***"


def formatar_cpf(cpf: str) -> str:
    """CPF completo com pontuação (xxx.xxx.xxx-xx), para exibição sob demanda."""
    digitos = "".join(c for c in (cpf or "") if c.isdigit())
    if len(digitos) != 11:
        return cpf or ""
    return f"{digitos[:3]}.{digitos[3:6]}.{digitos[6:9]}-{digitos[9:]}"


def formatar_data_hora(momento) -> str:
    """Instante (texto ISO do banco ou datetime) no horário de Brasília: '06/11/2026 14:35'. Sem valor: '—'."""
    from datetime import datetime
    from zoneinfo import ZoneInfo

    if not momento:
        return "—"
    if not isinstance(momento, datetime):
        momento = datetime.fromisoformat(str(momento).replace("Z", "+00:00"))
    if momento.tzinfo is not None:
        momento = momento.astimezone(ZoneInfo("America/Sao_Paulo"))
    return momento.strftime("%d/%m/%Y %H:%M")


_ABREVIACOES_ENDERECO = (
    ("avenida", "Av."), ("alameda", "Al."), ("rodovia", "Rod."), ("travessa", "Tv."),
    ("estrada", "Estr."), ("praça", "Pç."), ("praca", "Pç."), ("loteamento", "Lot."),
    ("conjunto", "Conj."), ("residencial", "Res."), ("condomínio", "Cond."),
    ("condominio", "Cond."), ("sítio", "Sít."), ("fazenda", "Faz."), ("rua", "R."),
    ("bairro", "B."), ("apartamento", "Ap."), ("quadra", "Q."),
)


def abreviar_endereco(endereco: str | None) -> str:
    """Encurta o endereço para caber na ficha: tipos de via viram abreviações (Rua -> R.),
    'Cidade, CE' vira 'Cidade/CE' e os espaços sobrando somem. O endereço guardado não muda."""
    import re

    texto = re.sub(r"\s+", " ", endereco or "").strip()
    if not texto:
        return "—"
    for palavra, sigla in _ABREVIACOES_ENDERECO:
        texto = re.sub(rf"(?<![\wÀ-ÿ]){palavra}(?![\wÀ-ÿ])\.?", sigla, texto, flags=re.IGNORECASE)
    texto = re.sub(r",\s*([A-Za-z]{2})\s*$", r"/\1", texto)
    return texto
