"""Tela de Ajuda: categorias, busca e os atalhos de teclado que vieram do antigo diálogo."""

from tests.web.conftest import entrar


def test_pagina_de_ajuda_abre_para_o_dono_logado(cliente):
    entrar(cliente)
    html = cliente.get("/ajuda").text
    assert "Como podemos ajudar?" in html and "Cobranças" in html


def test_menu_leva_a_ajuda(cliente):
    entrar(cliente)
    assert 'href="/ajuda"' in cliente.get("/").text


def test_ajuda_exige_login(cliente):
    resposta = cliente.get("/ajuda", follow_redirects=False)
    assert resposta.status_code in (303, 401)


def test_categoria_escolhida_pela_querystring_aparece_selecionada(cliente):
    entrar(cliente)
    html = cliente.get("/ajuda?cat=clientes").text
    assert 'aria-current="page"' in html and "O que fazer com cada cliente?" in html


def test_categoria_atalhos_lista_os_atalhos_de_teclado(cliente):
    entrar(cliente)
    html = cliente.get("/ajuda?cat=atalhos").text
    assert "Atalhos de teclado" in html and "<kbd>g</kbd>" in html and "Ctrl" in html


def test_busca_filtra_as_categorias(cliente):
    entrar(cliente)
    html = cliente.get("/ajuda?busca=caução").text
    assert "O que fazer com cada contrato?" in html and "recebidos pelo Cora" not in html


def test_busca_sem_resultado_mostra_estado_vazio(cliente):
    entrar(cliente)
    html = cliente.get("/ajuda?busca=xpto-impossivel").text
    assert "Nenhuma dúvida encontrada" in html
