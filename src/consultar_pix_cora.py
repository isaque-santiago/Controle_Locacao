"""Rodada da verificação de Pix pelo Cora, para a Tarefa Agendada do Coolify (seção 25 do plano).

    python -m src.consultar_pix_cora

Entra com o usuário de serviço (`SERVICO_CORA_EMAIL` e `SERVICO_CORA_SENHA`), que só executa as RPCs `rpc_cora_*`
(a `service_role` não é usada), e chama `src.services.pix_cora_verificacao.executar`. É seguro repetir: cada
lançamento do extrato só gera um evento (idempotência por `cora_entry_id`).

Saída: uma linha JSON com o resumo da rodada. Código de saída: 0 = rodada feita; 2 = configuração faltando ou
recusada (variável de ambiente, usuário de serviço, certificado/client_id do Cora); 1 = erro inesperado.
"""

import json
import logging
import sys
from datetime import date

from src import db
from src.config import get_cora, get_servico_cora
from src.services.autenticacao import CredenciaisInvalidas, ServicoAutenticacao
from src.services.cora import ClienteCora, CoraConfiguracaoInvalida
from src.services.pix_cora_verificacao import executar

log = logging.getLogger("locacao.pix_cora")


def _cliente_cora() -> ClienteCora:
    dados = get_cora()
    return ClienteCora(dados["url_token"], dados["url_extrato"], dados["client_id"],
                        certificado=dados["certificado"], chave=dados["chave"])


def principal() -> int:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    try:
        email, senha = get_servico_cora()
        tokens = ServicoAutenticacao().entrar(email, senha)
    except RuntimeError as erro:
        log.error("Configuração faltando: %s", erro)
        return 2
    except CredenciaisInvalidas:
        log.error("O Supabase recusou o usuário de serviço (SERVICO_CORA_EMAIL/SENHA).")
        return 2

    try:
        cora = _cliente_cora()
    except RuntimeError as erro:
        log.error("Configuração faltando: %s", erro)
        return 2

    try:
        with db.usar_cliente(db.criar_cliente_autenticado(tokens.access_token)):
            resumo = executar(cora, date.today())
    except CoraConfiguracaoInvalida as erro:
        log.error("%s", erro)
        return 2
    except Exception:
        log.exception("Erro inesperado na rodada da verificação de Pix pelo Cora.")
        return 1
    finally:
        cora.fechar()
    print(json.dumps(resumo, default=str, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(principal())
