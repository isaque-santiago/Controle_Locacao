"""RPCs da verificação de Pix pelo Cora (usuário de serviço ou administrador; seção 25 do plano) e leitura de
`eventos_pix_cora` para a tela de auditoria (etapa 5; sessão do dono, pela RLS da tabela `dono_le`: `is_dono()`)."""

from datetime import date

from src.db import get_client

_TABELA = "eventos_pix_cora"
_SELECAO = "*, clientes(nome)"


def dados() -> dict:
    """Clientes, cobranças abertas e o checkpoint da última consulta (`rpc_cora_dados`)."""
    return get_client().rpc("rpc_cora_dados", {}).execute().data


def registrar_evento(payload: dict) -> dict:
    """Grava o evento e dá baixa, numa transação só (`rpc_cora_registrar_evento`)."""
    return get_client().rpc("rpc_cora_registrar_evento", {"payload": payload}).execute().data


def registrar_rodada(estado: str, consulta_ate: date | None = None, resumo: dict | None = None) -> None:
    """Grava o que a rodada viu, para o painel (`rpc_cora_registrar_rodada`)."""
    get_client().rpc("rpc_cora_registrar_rodada", {
        "p_estado": estado, "p_consulta_ate": consulta_ate.isoformat() if consulta_ate else None, "p_resumo": resumo,
    }).execute()


# ---------------------------------------------------------------- tela do dono (etapa 5: auditoria, só leitura) --

def listar_eventos(limite: int = 500) -> list[dict]:
    return get_client().table(_TABELA).select(_SELECAO).order("processado_em", desc=True).limit(limite).execute().data


def cobrancas_por_id(ids: list[str]) -> dict[str, dict]:
    """Número e vencimento das cobranças citadas nas alocações, para a lista não mostrar só o id."""
    if not ids:
        return {}
    linhas = get_client().table("cobrancas").select("id, numero, vencimento").in_("id", ids).execute().data
    return {linha["id"]: {"numero": linha["numero"], "vencimento": linha["vencimento"]} for linha in linhas}
