"""Fronteira de leitura da página web de Relatórios: monta a aba pedida e as linhas de exportação.

A tabela e a exportação saem da mesma montagem, então o arquivo baixado tem sempre os mesmos dados da tela.
Os indicadores (`kpis`) e o gráfico também saem daqui, já formatados. Os testes das rotas trocam este serviço por dados fictícios."""

from src.domain.formatadores import formatar_data, formatar_mes, formatar_moeda, formatar_placa
from src.domain.relatorios import agrupar_por_modelo, colunas_pareadas, destaques, proporcoes, somar
from src.services import relatorios


def periodo_texto(inicio, fim):
    if (inicio.year, inicio.month) == (fim.year, fim.month):
        return formatar_mes(inicio)
    return f"{formatar_data(inicio)} a {formatar_data(fim)}"


def _tom(valor):
    return "ok" if valor >= 0 else "perigo"


def _kpi(rotulo, valor, detalhe=None, atencao=False):
    """Indicador da faixa de KPIs: `valor` já vem como texto, para o template só imprimir."""
    return {"rotulo": rotulo, "valor": valor, "detalhe": detalhe, "atencao": atencao}


def _extremos(itens, rotulo_maior, rotulo_menor=None):
    """Os extremos da série, como KPIs (`itens`: (rótulo, valor) na ordem exibida). A faixa tem quatro indicadores:
    onde cabe só o maior, o menor fica para a tabela (que já vem ordenada)."""
    resumo = destaques(itens)
    if resumo is None:
        return []
    nome_maior, valor_maior = resumo["maior"]
    kpis = [_kpi(rotulo_maior, nome_maior, formatar_moeda(valor_maior))]
    if rotulo_menor:
        nome_menor, valor_menor = resumo["menor"]
        kpis.append(_kpi(rotulo_menor, nome_menor, formatar_moeda(valor_menor)))
    return kpis


def _resultado(dados):
    linhas = sorted(dados["resultado"], key=lambda r: (-r["resultado"], r["placa"]))
    larguras = proporcoes([r["resultado"] for r in linhas])
    resultado_total = somar(linhas, "resultado")
    custos = somar(linhas, "custo_manutencao") + somar(linhas, "custo_documentos")
    return {
        "chave": "resultado_por_moto",
        "linhas": [{**r, "largura": largura, "tom": _tom(r["resultado"])} for r, largura in zip(linhas, larguras)],
        "kpis": [
            _kpi("Resultado total", formatar_moeda(resultado_total), f"em {len(linhas)} veículo(s)", resultado_total < 0),
            _kpi("Receita recebida", formatar_moeda(somar(linhas, "receita_recebida"))),
            _kpi("Manutenção e documentos", formatar_moeda(custos)),
            *_extremos([(formatar_placa(r["placa"]), r["resultado"]) for r in linhas], "Melhor veículo"),
        ],
        "grafico": None,
        "exportacao": [
            {"Placa": formatar_placa(r["placa"]), "Modelo": r["modelo"], "Receita recebida": r["receita_recebida"],
             "Manutenção": r["custo_manutencao"], "Documentos": r["custo_documentos"], "Resultado": r["resultado"],
             "Km rodados": r["km_rodados"], "Custo por km": r["custo_por_km"]}
            for r in linhas
        ],
    }


def _custo(dados, visao):
    if visao == "modelo":
        grupos = agrupar_por_modelo(dados["resultado"])
        larguras = proporcoes([g["custo_total"] for g in grupos])
        total = somar(grupos, "custo_total")
        return {
            "chave": "custo_manutencao_modelo",
            "linhas": [{**g, "largura": largura, "tom": "neutro"} for g, largura in zip(grupos, larguras)],
            "kpis": [
                _kpi("Custo total", formatar_moeda(total), f"em {len(grupos)} modelo(s)"),
                _kpi("Veículos", str(sum(g["motos"] for g in grupos)), "com dados no período"),
                *_extremos([(g["modelo"], g["custo_total"]) for g in grupos], "Maior custo", "Menor custo"),
            ],
            "grafico": None,
            "exportacao": [
                {"Modelo": g["modelo"], "Veículos": g["motos"], "Custo total": g["custo_total"],
                 "Custo médio por veículo": g["custo_medio"]}
                for g in grupos
            ],
        }
    linhas = sorted(dados["resultado"], key=lambda r: (-r["custo_manutencao"], r["placa"]))
    larguras = proporcoes([r["custo_manutencao"] for r in linhas])
    total = somar(linhas, "custo_manutencao")
    return {
        "chave": "custo_manutencao_moto",
        "linhas": [{**r, "largura": largura, "tom": "neutro"} for r, largura in zip(linhas, larguras)],
        "kpis": [
            _kpi("Custo total", formatar_moeda(total), f"em {len(linhas)} veículo(s)"),
            _kpi("Veículos", str(len(linhas)), "com dados no período"),
            *_extremos([(formatar_placa(r["placa"]), r["custo_manutencao"]) for r in linhas],
                       "Maior custo", "Menor custo"),
        ],
        "grafico": None,
        "exportacao": [
            {"Placa": formatar_placa(r["placa"]), "Modelo": r["modelo"], "Custo de manutenção": r["custo_manutencao"],
             "Km rodados": r["km_rodados"], "Custo por km": r["custo_por_km"]}
            for r in linhas
        ],
    }


def _inadimplencia(hoje):
    dados = relatorios.inadimplencia(hoje)
    percentual = dados["percentual_carteira"]
    return {
        "chave": "inadimplencia",
        "linhas": dados["linhas"], "total_atraso": dados["total_atraso"], "clientes": dados["clientes"],
        "percentual": f"{percentual}%".replace(".", ",") if percentual is not None else "—",
        "exportacao": [
            {"Cliente": l["cliente"], "Placa": formatar_placa(l["placa"]) if l["placa"] else "",
             "Vencimento": formatar_data(l["vencimento"]), "Dias em atraso": l["dias_atraso"], "Saldo": l["saldo"],
             "Valor com encargos": l["total_com_encargos"]}
            for l in dados["linhas"]
        ],
    }


def _fluxo(dados, hoje):
    meses = dados["fluxo"]
    larguras = proporcoes([m["resultado"] for m in meses])
    mes_atual = hoje.isoformat()[:7]
    recebido = somar(meses, "receita_recebida")
    custos = somar(meses, "custo_manutencao") + somar(meses, "custo_documentos")
    grafico = colunas_pareadas([
        (f"{m['mes'][5:]}/{m['mes'][2:4]}", [m["receita_recebida"], m["custo_manutencao"] + m["custo_documentos"]])
        for m in meses
    ])
    return {
        "chave": "fluxo_de_caixa",
        "linhas": [{**m, "rotulo_mes": formatar_mes(m["mes"]), "parcial": m["mes"] == mes_atual, "largura": largura,
                    "tom": _tom(m["resultado"])} for m, largura in zip(meses, larguras)],
        "kpis": [
            _kpi("Líquido do período", formatar_moeda(somar(meses, "resultado")), f"em {len(meses)} mês(es)",
                 somar(meses, "resultado") < 0),
            _kpi("Recebido", formatar_moeda(recebido)),
            _kpi("Manutenção e documentos", formatar_moeda(custos)),
            *_extremos([(f"{m['mes'][5:]}/{m['mes'][:4]}", m["resultado"]) for m in meses], "Melhor mês"),
        ],
        "grafico": {"grupos": grafico, "legenda": ("Recebido", "Manutenção e documentos")},
        "exportacao": [
            {"Mês": formatar_mes(m["mes"]), "Recebido": m["receita_recebida"], "Manutenção": m["custo_manutencao"],
             "Documentos": m["custo_documentos"], "Líquido": m["resultado"]}
            for m in meses
        ],
    }


def carregar(aba, visao, inicio, fim, hoje):
    """Dados da aba pedida: `linhas` (tabela), `kpis` (indicadores já formatados), `grafico` (só no fluxo),
    `exportacao` (linhas do arquivo) e `chave` (nome do arquivo). A inadimplência é a posição de hoje e não depende
    do período."""
    if aba == "inadimplencia":
        return _inadimplencia(hoje)
    dados = relatorios.resultado_por_moto(inicio, fim)
    if aba == "custo":
        return _custo(dados, visao)
    if aba == "fluxo":
        return _fluxo(dados, hoje)
    return _resultado(dados)


def exportar(formato, linhas):
    return relatorios.exportar_csv(linhas) if formato == "csv" else relatorios.exportar_excel(linhas)
