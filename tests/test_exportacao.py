"""Exportação das listas: CSV, Excel e a montagem das linhas como aparecem na tela."""

import io
from datetime import date
from decimal import Decimal
from types import SimpleNamespace

from openpyxl import load_workbook

from src.services import exportacao
from src.web import exportacao_listas as ex


def test_csv_usa_ponto_e_virgula_e_bom_para_o_excel():
    conteudo = exportacao.csv_bytes(["Cliente", "Valor"], [["João; da Silva", "R$ 1.234,56"]])
    assert conteudo.startswith("﻿".encode("utf-8"))
    texto = conteudo.decode("utf-8-sig")
    assert texto.splitlines() == ["Cliente;Valor", '"João; da Silva";R$ 1.234,56']


def test_xlsx_abre_com_cabecalho_e_linhas():
    conteudo = exportacao.xlsx_bytes("clientes", ["Cliente", "Situação"], [["Ana", "Ativo"], ["Bruno", "Inativo"]])
    aba = load_workbook(io.BytesIO(conteudo)).active
    assert aba.title == "clientes"
    assert [c.value for c in aba[1]] == ["Cliente", "Situação"]
    assert [c.value for c in aba[3]] == ["Bruno", "Inativo"]


def test_formato_invalido_volta_para_csv():
    assert exportacao.formato_valido("xlsx") == "xlsx"
    assert exportacao.formato_valido("pdf") == "csv"
    assert exportacao.formato_valido(None) == "csv"


def test_linhas_de_clientes_com_validade_placa_e_contato():
    itens = [{
        "cliente": {"nome": "Ana Souza", "status": "ativo", "cpf": "12345678900", "whatsapp": "11988887777",
                    "telefone": None, "cnh_validade": "2027-03-15"},
        "placa": "ABC1D23",
    }]
    cabecalho, linhas = ex.linhas_clientes(itens)
    assert cabecalho == ["Cliente", "Situação", "CPF", "WhatsApp", "CNH (validade)", "Veículo atual"]
    assert linhas == [["Ana Souza", "Ativo", "12345678900", "11988887777", "15/03/2027", "ABC-1D23"]]


def test_linhas_de_contratos_com_valor_e_periodo_em_texto():
    itens = [{
        "contrato": {"status": "encerrado", "data_inicio": "2026-01-05", "periodicidade": "quinzenal", "valor_periodo": Decimal("250.00")},
        "cliente_nome": "Bruno Lima", "placa": "XYZ9K87",
    }]
    _, linhas = ex.linhas_contratos(itens)
    assert linhas == [["Bruno Lima", "Encerrado", "XYZ-9K87", "05/01/2026", "Quinzenal", "R$ 250,00"]]


def test_linhas_de_veiculos_sem_locatario_e_com_manutencao():
    proxima = SimpleNamespace(texto="Troca de óleo em 200 km")
    itens = [{"moto": {"placa": "ABC1D23", "modelo": "Factor", "status": "disponivel", "km_atual": 12000},
              "locatario": None, "proxima_manutencao": proxima}]
    cabecalho, linhas = ex.linhas_motos(itens)
    assert cabecalho[-1] == "Próxima manutenção"
    assert linhas[0][4] == "Sem locatário" and linhas[0][5] == "Troca de óleo em 200 km"
