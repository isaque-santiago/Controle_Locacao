"""Exportação das listas de Clientes, Contratos e Veículos: monta as linhas como aparecem na tela e devolve o arquivo.

Usa o mesmo caminho de dados da lista (mesmo filtro, mesma ordem), sem paginar, para exportar tudo o que a busca encontrou."""

from datetime import date

from fastapi import Response

from src.domain import clientes_lista, contratos_lista, motos_lista
from src.domain.mensagens import moeda
from src.services import exportacao
from src.web.apresentacao import formatar_placa

# Mais que qualquer frota: a lista inteira cabe numa só "página" para a exportação.
TAMANHO_TOTAL = 1_000_000


def _data(valor) -> str:
    if not valor:
        return ""
    return date.fromisoformat(str(valor)[:10]).strftime("%d/%m/%Y")


def _placa(placa) -> str:
    return formatar_placa(placa) if placa else ""


def linhas_clientes(itens: list[dict]) -> tuple[list[str], list[list[str]]]:
    cabecalho = ["Cliente", "Situação", "CPF", "WhatsApp", "CNH (validade)", "Veículo atual"]
    linhas = []
    for item in itens:
        cliente = item["cliente"]
        linhas.append([
            cliente.get("nome") or "",
            clientes_lista.STATUS_ROTULO.get(cliente.get("status"), cliente.get("status") or ""),
            cliente.get("cpf") or "",
            cliente.get("whatsapp") or cliente.get("telefone") or "",
            _data(cliente.get("cnh_validade")),
            _placa(item.get("placa")),
        ])
    return cabecalho, linhas


def linhas_contratos(itens: list[dict]) -> tuple[list[str], list[list[str]]]:
    cabecalho = ["Cliente", "Situação", "Veículo", "Início", "Periodicidade", "Valor / período"]
    linhas = []
    for item in itens:
        contrato = item["contrato"]
        linhas.append([
            item.get("cliente_nome") or "",
            contratos_lista.STATUS_ROTULO.get(contrato.get("status"), contrato.get("status") or ""),
            _placa(item.get("placa")),
            _data(contrato.get("data_inicio")),
            contratos_lista.PERIODOS_ROTULO.get(contrato.get("periodicidade"), contrato.get("periodicidade") or ""),
            moeda(contrato.get("valor_periodo") or 0),
        ])
    return cabecalho, linhas


def linhas_motos(itens: list[dict]) -> tuple[list[str], list[list[str]]]:
    cabecalho = ["Placa", "Veículo", "Situação", "Km", "Locatário", "Próxima manutenção"]
    linhas = []
    for item in itens:
        moto = item["moto"]
        linhas.append([
            _placa(moto.get("placa")),
            moto.get("modelo") or "",
            motos_lista.STATUS_ROTULO.get(moto.get("status"), moto.get("status") or ""),
            str(moto.get("km_atual") or 0),
            item.get("locatario") or "Sem locatário",
            item["proxima_manutencao"].texto,
        ])
    return cabecalho, linhas


def resposta(cabecalho_e_linhas: tuple[list[str], list[list[str]]], formato: str, nome: str) -> Response:
    """Arquivo para download: CSV ou Excel, conforme o formato pedido."""
    cabecalho, linhas = cabecalho_e_linhas
    formato = exportacao.formato_valido(formato)
    if formato == "xlsx":
        conteudo = exportacao.xlsx_bytes(nome, cabecalho, linhas)
    else:
        conteudo = exportacao.csv_bytes(cabecalho, linhas)
    return Response(
        content=conteudo,
        media_type=exportacao.MEDIA[formato],
        headers={"Content-Disposition": f'attachment; filename="{nome}.{formato}"', "Cache-Control": "no-store"},
    )
