"""Auditoria dos pagamentos Pix confirmados pelo Cora (seção 25 do plano, etapa 5): só leitura, sem ações."""

from src.domain import pix_cora_painel as regras
from src.repositories import pix_cora as repo


def listar(limite: int = 500) -> list[dict]:
    brutos = repo.listar_eventos(limite)
    ids_cobrancas = {alocacao["cobranca_id"] for registro in brutos for alocacao in (registro.get("alocacoes") or [])}
    cobrancas = repo.cobrancas_por_id(list(ids_cobrancas))
    return [regras.achatar(registro, cobrancas) for registro in brutos]
