"""Orquestra geração de cobranças e registro de pagamentos."""

from datetime import date
from decimal import Decimal
from threading import Lock
from time import monotonic
from typing import Optional

from postgrest.exceptions import APIError

from src.db import usuario_id_atual
from src.domain import acordo_cobranca
from src.domain.encargos import calcular_encargos
from src.domain.mensagens_banco import para_o_usuario
from src.repositories import cobrancas, configuracoes, pagamentos

_CODIGO_REGRA_DE_NEGOCIO = "P0001"  # raise exception ... nas RPCs
_INTERVALO_GERACAO_SEGUNDOS = 3600
# Última geração por usuário (vale para o Streamlit e para o app web).
_ULTIMA_GERACAO: dict[str | None, float] = {}
_TRAVA_GERACAO = Lock()


def listar():
    return cobrancas.listar()


def configuracao_encargos() -> dict:
    return configuracoes.obter()


def listar_por_contrato(contrato_id: str):
    return cobrancas.listar_por_contrato(contrato_id)


def calcular_encargos_cobranca(
    cobranca: dict, data_referencia: date, config: Optional[dict] = None
) -> dict:
    """Encargos fixos (multa + adicional diário) de uma cobrança em aberto, para exibir na tela
    antes do pagamento. Só cobranças de locação têm encargos.

    Passe `config` para calcular várias cobranças sem reler as configurações."""
    config = config or configuracoes.obter()
    encargos = calcular_encargos(
        tipo=cobranca["tipo"],
        saldo=Decimal(str(cobranca["saldo"])),
        vencimento=date.fromisoformat(cobranca["vencimento"]),
        data_referencia=data_referencia,
        multa_valor=Decimal(str(config["multa_atraso_valor"])),
        adicional_diario_valor=Decimal(str(config["encargo_diario_valor"])),
    )
    # Encargo perdoado em acordo (seção 26, Fase 4) é abatido do que se cobra.
    return acordo_cobranca.aplicar_perdao(encargos, cobranca.get("encargos_perdoados"))


def registrar_pagamento(
    cobranca_id: str,
    data_pagamento: date,
    valor: Decimal,
    multa_juros: Decimal = Decimal("0"),
    forma: str = "pix",
    observacoes: Optional[str] = None,
    chave_operacao: Optional[str] = None,
) -> dict:
    """Registra o pagamento. `chave_operacao` torna o reenvio idempotente: repetir o mesmo envio
    devolve o pagamento já gravado em vez de lançar outro."""
    if valor <= 0 or multa_juros < 0:
        raise ValueError(
            "O principal deve ser positivo e os encargos não podem ser negativos."
        )
    dados = {
        "cobranca_id": cobranca_id,
        "data_pagamento": data_pagamento.isoformat(),
        "valor": str(valor),
        "multa_juros": str(multa_juros),
        "forma": forma,
        "observacoes": observacoes,
    }
    return pagamentos.criar(dados, chave_operacao)


def negociar_cobranca(cobranca_id: str, dados: dict) -> dict:
    """Registra o acordo (perdão de encargos ou nova data) na RPC; quando ela recusa, a mensagem vira um erro para a tela."""
    try:
        return cobrancas.negociar_via_rpc(cobranca_id, dados)
    except APIError as erro:
        if erro.code == _CODIGO_REGRA_DE_NEGOCIO:
            raise ValueError(para_o_usuario(erro.message)) from erro
        raise


def desfazer_acordo(acordo_id: str) -> dict:
    """Desfaz um acordo ativo, se a cobrança ainda não tiver pagamento e não houver acordo mais novo."""
    try:
        return cobrancas.desfazer_acordo_via_rpc(acordo_id)
    except APIError as erro:
        if erro.code == _CODIGO_REGRA_DE_NEGOCIO:
            raise ValueError(para_o_usuario(erro.message)) from erro
        raise


def listar_acordos() -> list[dict]:
    return cobrancas.listar_acordos()


def cancelar_cobranca(cobranca_id: str, motivo: str) -> dict:
    """Cancela uma cobrança em aberto e sem pagamento, guardando o motivo. A regra é conferida de novo no banco;
    quando ele recusa (já paga, cancelada ou com pagamento), a mensagem da RPC vira um erro para a tela."""
    try:
        return cobrancas.cancelar_via_rpc(cobranca_id, motivo)
    except APIError as erro:
        if erro.code == _CODIGO_REGRA_DE_NEGOCIO:
            raise ValueError(para_o_usuario(erro.message)) from erro
        raise


def registrar_contato(cobranca_id: str, dados: dict) -> dict:
    """Grava o contato com o locatário da cobrança (e a promessa de pagamento, se houver). A RPC confere a regra no banco;
    quando ela recusa, a mensagem vira um erro para a tela."""
    try:
        return cobrancas.registrar_contato_via_rpc(cobranca_id, dados)
    except APIError as erro:
        if erro.code == _CODIGO_REGRA_DE_NEGOCIO:
            raise ValueError(para_o_usuario(erro.message)) from erro
        raise


def listar_promessas() -> list[dict]:
    return cobrancas.listar_promessas()


def gerar_cobrancas_pendentes(horizonte_dias: int = 30) -> dict:
    """Gera as cobranças pendentes, no máximo uma vez por hora para cada usuário.

    A RPC é idempotente e atua nos contratos ativos por prazo indeterminado (a regra da
    operação), gerando as cobranças da janela móvel; rodá-la a cada abertura do Dashboard
    era uma escrita a mais no banco por página."""
    agora = monotonic()
    usuario = usuario_id_atual()
    with _TRAVA_GERACAO:
        ultima = _ULTIMA_GERACAO.get(usuario)
        if ultima is not None and agora - ultima < _INTERVALO_GERACAO_SEGUNDOS:
            return {"cobrancas_geradas": 0}
        # Marca antes de chamar: requisições simultâneas não disparam a RPC duas vezes.
        _ULTIMA_GERACAO[usuario] = agora
    try:
        return cobrancas.gerar_pendentes_via_rpc(horizonte_dias)
    except Exception:
        with _TRAVA_GERACAO:
            _ULTIMA_GERACAO.pop(usuario, None)
        raise


def historico_pagamentos(cobranca_id):
    return pagamentos.listar_por_cobranca(cobranca_id)


def historicos_pagamentos(cobranca_ids):
    """Agrupa em memória os pagamentos carregados em lote por cobrança."""
    ids = list(dict.fromkeys(cobranca_ids))
    historicos = {cobranca_id: [] for cobranca_id in ids}
    for pagamento in pagamentos.listar_por_cobrancas(ids):
        historicos.setdefault(pagamento["cobranca_id"], []).append(pagamento)
    return historicos
