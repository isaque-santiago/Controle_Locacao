"""Leitura da tabela cobrancas (via vw_cobrancas, com saldo e situação) e RPCs."""

from src.db import get_client
from src.repositories.consultas import invalida_cache, limpar_cache, todos

TABELA = "cobrancas"
VIEW = "vw_cobrancas"


def listar():
    return todos(VIEW, ordem="vencimento")


def listar_por_contrato(contrato_id: str):
    return todos(VIEW, "vencimento", filtros={"contrato_id": contrato_id})


def obter(cobranca_id: str):
    resposta = (
        get_client()
        .table(VIEW)
        .select("*")
        .eq("id", cobranca_id)
        .maybe_single()
        .execute()
    )
    return resposta.data if resposta else None


@invalida_cache
def atualizar(cobranca_id: str, dados: dict):
    resposta = get_client().table(TABELA).update(dados).eq("id", cobranca_id).execute()
    return resposta.data[0]


@invalida_cache
def cancelar_via_rpc(cobranca_id: str, motivo: str) -> dict:
    """Cancela a cobrança (só o dono; em aberto e sem pagamento) na RPC, que valida e grava motivo e data."""
    resposta = (
        get_client()
        .rpc("rpc_cancelar_cobranca", {"p_cobranca": cobranca_id, "p_motivo": motivo})
        .execute()
    )
    return resposta.data


@invalida_cache
def registrar_contato_via_rpc(cobranca_id: str, dados: dict) -> dict:
    """Registra o contato com o locatário (e a promessa, se houver) na RPC, que valida e grava."""
    resposta = (
        get_client()
        .rpc("rpc_registrar_contato_cobranca", {
            "p_cobranca": cobranca_id,
            "p_tipo": dados["tipo"],
            "p_resultado": dados["resultado"],
            "p_promessa_para": dados["promessa_para"].isoformat() if dados["promessa_para"] else None,
            "p_nota": dados["nota"],
        })
        .execute()
    )
    return resposta.data


@invalida_cache
def negociar_via_rpc(cobranca_id: str, dados: dict) -> dict:
    """Registra o acordo na RPC (perdão de encargos ou nova data), que valida e grava numa transação só."""
    resposta = (
        get_client()
        .rpc("rpc_negociar_cobranca", {
            "p_cobranca": cobranca_id,
            "p_tipo": dados["tipo"],
            "p_encargos_perdoados": str(dados["encargos_perdoados"]) if dados.get("encargos_perdoados") is not None else None,
            "p_nova_data": dados["nova_data"].isoformat() if dados.get("nova_data") else None,
            "p_nota": dados["nota"],
        })
        .execute()
    )
    return resposta.data


@invalida_cache
def desfazer_acordo_via_rpc(acordo_id: str) -> dict:
    resposta = get_client().rpc("rpc_desfazer_acordo_cobranca", {"p_acordo": acordo_id}).execute()
    return resposta.data


def listar_acordos() -> list[dict]:
    """Todos os acordos (o dono vê todos pela RLS); a regra de qual está ativo fica no domínio."""
    return todos("acordos_cobranca", ordem="criado_em", usar_cache=False)


def listar_promessas() -> list[dict]:
    """Contatos com promessa de pagamento (todos os contratos); a regra de qual vale fica no domínio."""
    return todos("contatos_cobranca", ordem="criado_em", filtros={"resultado": "promessa"}, usar_cache=False)


def gerar_pendentes_via_rpc(horizonte_dias: int = 30) -> dict:
    resposta = (
        get_client()
        .rpc("rpc_gerar_cobrancas_pendentes", {"p_horizonte_dias": horizonte_dias})
        .execute()
    )
    # Só descarta o cache se algo foi de fato criado (o caso comum é não gerar nada).
    if (resposta.data or {}).get("cobrancas_geradas"):
        limpar_cache()
    return resposta.data
