"""Exportação de listas em CSV (abre no Excel em português) e em Excel (xlsx).

Só recebe o cabeçalho e as linhas já em texto, como aparecem na tela; a montagem das linhas fica em src/web/exportacao_listas.py."""

import csv
import io

from openpyxl import Workbook

FORMATOS = ("csv", "xlsx")
MEDIA = {
    "csv": "text/csv; charset=utf-8",
    "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
}


def formato_valido(valor: str | None) -> str:
    return valor if valor in FORMATOS else FORMATOS[0]


def csv_bytes(cabecalho: list[str], linhas: list[list[str]]) -> bytes:
    """CSV com ';' como separador e BOM UTF-8, para o Excel reconhecer os acentos."""
    buffer = io.StringIO()
    escritor = csv.writer(buffer, delimiter=";")
    escritor.writerow(cabecalho)
    escritor.writerows(linhas)
    return ("﻿" + buffer.getvalue()).encode("utf-8")


def xlsx_bytes(nome_aba: str, cabecalho: list[str], linhas: list[list[str]]) -> bytes:
    planilha = Workbook()
    aba = planilha.active
    aba.title = nome_aba[:31]
    aba.append(cabecalho)
    for linha in linhas:
        aba.append(linha)
    for coluna in aba.columns:
        largura = max((len(str(celula.value or "")) for celula in coluna), default=8)
        aba.column_dimensions[coluna[0].column_letter].width = min(max(largura + 2, 10), 48)
    saida = io.BytesIO()
    planilha.save(saida)
    return saida.getvalue()
