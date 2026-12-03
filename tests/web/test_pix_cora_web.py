"""Página Pix Cora: auditoria dos pagamentos confirmados pelo extrato do Cora, só leitura (seção 25, etapa 5)."""

from tests.web.conftest import entrar


def test_lista_mostra_pagador_cliente_e_cobrancas_com_baixa(cliente, base_pix_cora):
    entrar(cliente)
    html = cliente.get("/pix-cora").text
    assert "Pix Cora" in html and "Pagamentos por Pix confirmados pelo extrato do Cora" in html
    assert "Todos <b>3</b>" in html and "Baixados <b>1</b>" in html and "Baixados em parte <b>1</b>" in html and "Ignorados <b>1</b>" in html
    assert "Maria Souza" in html and "***.456.***-**" in html
    assert "Cobrança nº 12" in html and "venc. 10/11/2026" in html
    assert "Não identificado" in html  # evento ignorado, sem cliente


def test_filtro_por_situacao(cliente, base_pix_cora):
    entrar(cliente)
    baixados = cliente.get("/pix-cora?filtro=baixado").text
    assert "Cobrança nº 12" in baixados and "Cobrança nº 13" not in baixados
    parciais = cliente.get("/pix-cora?filtro=baixado_parcial").text
    assert "Cobrança nº 13" in parciais and "não bateu com nenhuma cobrança aqui" in parciais
    ignorados = cliente.get("/pix-cora?filtro=ignorado").text
    assert "Carlos Lima" in ignorados and "Maria Souza" not in ignorados
    assert cliente.get("/pix-cora?filtro=lixo").text.count("<tr data-recolhivel>") == 3  # filtro inválido volta ao padrão


def test_lista_vazia_orienta(cliente, base_pix_cora):
    base_pix_cora.eventos.clear()
    entrar(cliente)
    assert "Nenhum Pix verificado ainda" in cliente.get("/pix-cora").text


def test_locatario_nao_acessa(cliente, base_pix_cora):
    entrar(cliente, identificador="123.456.789-09", senha="senha-locatario")
    assert cliente.get("/pix-cora", follow_redirects=False).status_code in (302, 303, 403)


def test_sem_login_vai_para_o_login(cliente, base_pix_cora):
    assert cliente.get("/pix-cora", follow_redirects=False).status_code in (302, 303)
