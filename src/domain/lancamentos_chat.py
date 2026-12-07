"""Tela "Lançamentos do chat" (seção 24 do plano, lacuna 1): o que o dono vê e pode desfazer. Funções puras.

Um lançamento é uma linha de `pendencias_lancamento` com `decisao_automatica = true` (o chat gravou direto, sem
fila de aprovação — ver supabase/migrations/20261124130000_escrita_direta_conector.sql). Só dá para desfazer um
lançamento `aprovada` dentro de 7 dias de `decidido_em`; a RPC `rpc_pendencia_desfazer` confere a mesma regra de
novo no banco antes de apagar o registro."""

from datetime import datetime, timedelta

from src.domain.formulario_moto import ErroDeCampos, _texto
from src.domain.painel import TOM_ATENCAO, ItemAlerta

PRAZO_DESFAZER_DIAS = 7
MOTIVO_MINIMO, MOTIVO_MAXIMO = 3, 300

TIPO_ROTULO = {"pagamento": "Pagamento", "despesa": "Despesa", "cliente": "Cliente cadastrado", "veiculo": "Veículo cadastrado",
               "contrato": "Contrato criado"}
ORIGEM_ROTULO = {"chat_financeiro": "Financeiro", "chat_contratos": "Contratos"}
STATUS_ROTULO = {"aprovada": "Gravado", "desfeita": "Desfeito"}
STATUS_TOM = {"aprovada": "ok", "desfeita": "neutro"}


def _como_data(valor) -> datetime:
    if isinstance(valor, datetime):
        return valor
    return datetime.fromisoformat(str(valor).replace("Z", "+00:00"))


def pode_desfazer(lancamento: dict, agora: datetime) -> bool:
    """`aprovada` + gravação automática, e ainda dentro do prazo de 7 dias de `decidido_em`."""
    if lancamento.get("status") != "aprovada" or not lancamento.get("decisao_automatica"):
        return False
    decidido_em = lancamento.get("decidido_em")
    if not decidido_em:
        return False
    return _como_data(decidido_em) >= agora - timedelta(days=PRAZO_DESFAZER_DIAS)


def motivo_da_recusa(lancamento: dict, agora: datetime) -> str:
    """Por que este lançamento não pode ser desfeito (a tela explica em vez de só esconder o botão)."""
    if lancamento.get("status") == "desfeita":
        return "Este lançamento já foi desfeito."
    if lancamento.get("status") != "aprovada" or not lancamento.get("decisao_automatica"):
        return "Só dá para desfazer lançamentos gravados direto pelo chat."
    decidido_em = lancamento.get("decidido_em")
    if decidido_em and _como_data(decidido_em) < agora - timedelta(days=PRAZO_DESFAZER_DIAS):
        return "Passaram mais de 7 dias: corrija pelo app."
    return ""


def ler_desfazimento(entrada: dict) -> str:
    """Motivo do desfazimento (3 a 300 caracteres), guardado junto com o lançamento."""
    motivo = _texto(entrada, "motivo")
    if len(motivo) < MOTIVO_MINIMO:
        raise ErroDeCampos({"motivo": f"Motivo: explique por que o lançamento é desfeito (mínimo {MOTIVO_MINIMO} letras)."})
    if len(motivo) > MOTIVO_MAXIMO:
        raise ErroDeCampos({"motivo": f"Motivo: use no máximo {MOTIVO_MAXIMO} caracteres."})
    return motivo


def alerta_de_lancamentos(total: int) -> list[ItemAlerta]:
    """Item do Dashboard: quantos lançamentos o chat gravou direto nos últimos 7 dias (leva para a tela)."""
    if not total:
        return []
    titulo = "1 lançamento do chat" if total == 1 else f"{total} lançamentos do chat"
    return [ItemAlerta(total, titulo, "gravados direto nos últimos 7 dias", TOM_ATENCAO, None, "/lancamentos-chat")]
