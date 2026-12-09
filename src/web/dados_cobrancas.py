"""Dados da página Cobranças: reúne os serviços e as regras de src/domain num dicionário.

Fronteira de leitura entre a rota e a camada de dados; os testes das rotas trocam estes serviços
por dados fictícios."""

from datetime import date, datetime
from decimal import Decimal
from zoneinfo import ZoneInfo

from src.domain import acordo_cobranca, cobrancas_lista, contatos_cobranca
from src.domain.cancelamento_cobranca import pode_cancelar
from src.domain.painel_cobrancas import resumo_atraso
from src.domain.valores import hoje_br
from src.services import clientes, cobrancas, motos

_ABERTAS = ("aberta", "atrasada")


def _linhas(hoje):
    """Todas as cobranças com cliente, placa e (se em aberto) os encargos de hoje."""
    placas = {m["id"]: m["placa"] for m in motos.listar()}
    cadastro = {c["id"]: c for c in clientes.listar()}
    config = cobrancas.configuracao_encargos()
    linhas = []
    for c in cobrancas.listar():
        cliente = cadastro.get(c["cliente_id"]) or {}
        linha = {
            **c, "placa": placas.get(c["moto_id"]), "cliente": cliente.get("nome"), "pode_cancelar": pode_cancelar(c),
            "iniciais": cobrancas_lista.iniciais(cliente.get("nome")),
            "contato": cobrancas_lista.links_de_contato(cliente.get("telefone"), cliente.get("whatsapp")),
        }
        if c["situacao"] in _ABERTAS:
            linha["encargos"] = cobrancas.calcular_encargos_cobranca(c, hoje, config)
        linhas.append(linha)
    return linhas


def _data_iso(valor) -> date:
    return valor if isinstance(valor, date) else date.fromisoformat(str(valor)[:10])


def _instante_local(valor) -> datetime:
    """Instante do banco (com fuso) no horário de São Paulo, sem fuso, para comparar com a data do pagamento."""
    instante = datetime.fromisoformat(str(valor).replace("Z", "+00:00"))
    return instante.astimezone(ZoneInfo("America/Sao_Paulo")).replace(tzinfo=None)


def _promessas(linhas, hoje):
    """Estado da promessa mais recente de cada contrato, com os pagamentos desse contrato (regra em src/domain)."""
    contatos = [
        {
            "contrato_id": c["contrato_id"], "resultado": c["resultado"],
            "promessa_para": _data_iso(c["promessa_para"]), "registrado_em": _instante_local(c["criado_em"]),
        }
        for c in cobrancas.listar_promessas()
    ]
    if not contatos:
        return {}
    contratos = {c["contrato_id"] for c in contatos}
    historicos = cobrancas.historicos_pagamentos([l["id"] for l in linhas if l["contrato_id"] in contratos])
    pagamentos = [
        {"contrato_id": l["contrato_id"], "data_pagamento": _data_iso(p["data_pagamento"])}
        for l in linhas if l["id"] in historicos for p in historicos[l["id"]]
    ]
    return contatos_cobranca.promessas_em_aberto(contatos, pagamentos, hoje)


def _grupos_com_prazo(itens, hoje):
    """Grupos por dia, com quantos dias faltam para cada um (0 = hoje)."""
    grupos = cobrancas_lista.agrupar_por_dia(itens)
    for grupo in grupos:
        grupo["dias_ate"] = (grupo["data"] - hoje).days
    return grupos


def _acordos_ativos(linhas):
    """Acordo ativo mais recente de cada cobrança, com a flag de poder desfazer (regra em src/domain)."""
    ativos = {}
    for acordo in sorted(cobrancas.listar_acordos(), key=lambda a: str(a["criado_em"])):
        if acordo.get("desfeito_em") is None:
            ativos[acordo["cobranca_id"]] = acordo  # o último gravado vence
    resultado = {}
    for linha in linhas:
        acordo = ativos.get(linha["id"])
        if acordo is not None:
            tem_pagamento = Decimal(str(linha.get("valor_pago") or 0)) > 0
            resultado[linha["id"]] = {**acordo, "pode_desfazer": acordo_cobranca.pode_desfazer(acordo, tem_pagamento, False)}
    return resultado


def obter_acordo(acordo_id):
    return next((a for a in cobrancas.listar_acordos() if a["id"] == acordo_id), None)


def _com_pagamento(pagas):
    """Data e forma do último pagamento de cada cobrança paga."""
    historicos = cobrancas.historicos_pagamentos([c["id"] for c in pagas])
    for c in pagas:
        pagamentos = historicos.get(c["id"]) or []
        c["pago_em"] = pagamentos[-1]["data_pagamento"] if pagamentos else None
        c["forma"] = pagamentos[-1]["forma"] if pagamentos else None
    return pagas


def carregar(aba, pagina, busca="", dias=cobrancas_lista.JANELA_PADRAO):
    """Contagem de cada aba, resumo de atraso e a página pedida da aba `aba`.

    `busca` (cliente ou placa) filtra as abas e as contagens; o resumo de atraso do cabeçalho segue sobre tudo.
    Em Próximas cobranças, `dias` (7, 14 ou 30) é a janela; a aba não tem paginação e vem agrupada por dia."""
    hoje = hoje_br()
    linhas = _linhas(hoje)
    promessas = _promessas(linhas, hoje)
    acordos = _acordos_ativos(linhas)
    for linha in linhas:
        linha["promessa"] = promessas.get(linha["contrato_id"])
        linha["acordo"] = acordos.get(linha["id"])
    total_atraso, clientes_atrasados = resumo_atraso(linhas)
    filtradas = cobrancas_lista.filtrar_por_busca(linhas, busca)
    por_aba = cobrancas_lista.classificar(filtradas, hoje)
    proximas = cobrancas_lista.proximas_na_janela(filtradas, hoje, dias)
    contagem = {chave: len(lista) for chave, lista in por_aba.items()}
    contagem["proximos"] = len(proximas)
    if aba == "proximos":
        selecionadas = proximas
    elif aba == "pagas":
        selecionadas = _com_pagamento(por_aba[aba])
    else:
        selecionadas = por_aba[aba]
    if aba == "proximos":
        itens, recorte = cobrancas_lista.montar_pagina(cobrancas_lista.ordenar(aba, selecionadas), 1, max(len(selecionadas), 1))
    else:
        itens, recorte = cobrancas_lista.montar_pagina(cobrancas_lista.ordenar(aba, selecionadas), pagina)
    return {
        "itens": itens, "pagina": recorte, "contagem": contagem,
        "resumo": cobrancas_lista.resumo_da_aba(aba, selecionadas),
        "grupos": _grupos_com_prazo(itens, hoje) if aba == "proximos" else None,
        "janela": dias,
        "hoje_extenso": cobrancas_lista.data_por_extenso(hoje),
        "contagem_janelas": {n: len(cobrancas_lista.proximas_na_janela(filtradas, hoje, n)) for n in cobrancas_lista.JANELAS_PROXIMAS},
        "total_atraso": total_atraso, "clientes_atrasados": clientes_atrasados,
    }


# -------------------------------------------------------------------- pagamento --

def obter_para_pagamento(cobranca_id):
    """Cobrança em aberto com cliente e placa; None se não existir ou já não estiver em aberto."""
    c = next((x for x in cobrancas.listar() if x["id"] == cobranca_id), None)
    if c is None or c["situacao"] not in _ABERTAS:
        return None
    cliente = clientes.obter(c["cliente_id"])
    moto = motos.obter(c["moto_id"])
    return {**c, "cliente": cliente["nome"] if cliente else None, "placa": moto["placa"] if moto else None}


def obter_para_cancelamento(cobranca_id):
    """Cobrança em aberto com cliente e placa (como no pagamento); None se não existir ou já estiver paga ou cancelada.
    Se já tiver pagamento, ainda volta: a tela explica por que não dá para cancelar."""
    return obter_para_pagamento(cobranca_id)


def encargos_em(cobranca, data):
    """Multa, adicional diário e total da cobrança na `data` (None: sem encargos, só o saldo)."""
    if data is None:
        return {"dias_atraso": 0, "multa": 0, "adicional_diario": 0, "encargos": 0, "total": cobranca["saldo"]}
    return cobrancas.calcular_encargos_cobranca(cobranca, data, cobrancas.configuracao_encargos())
