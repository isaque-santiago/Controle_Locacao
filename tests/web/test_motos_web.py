"""Lista de motos: acesso, filtro, busca, paginação e troca parcial pelo HTMX."""

import re

from tests.web.conftest import _moto, entrar

HTMX = {"HX-Request": "true", "HX-Target": "resultado"}


def test_lista_exige_login(cliente):
    resposta = cliente.get("/motos")
    assert resposta.status_code == 303
    assert resposta.headers["location"].startswith("/login")


def test_locatario_nao_acessa_a_lista(cliente):
    entrar(cliente, identificador="123.456.789-09", senha="senha-locatario")
    assert cliente.get("/motos").status_code == 403


def test_lista_mostra_motos_com_dados_formatados(cliente):
    entrar(cliente)
    html = cliente.get("/motos").text
    assert "<h1>Veículos</h1>" in html
    assert "3 veículos cadastrados" in html
    assert "ABC1D01" not in html and "ABC-1D01" in html  # placa formatada
    assert "Honda CG 101" in html and "1.000" in html
    assert "vencida há 120 km" in html
    assert 'class="c-man k-d text-perigo font-medium"' in html


def test_locatario_do_contrato_ativo_e_escapado(cliente):
    entrar(cliente)
    html = cliente.get("/motos").text
    assert "Joana &lt;b&gt;Prado&lt;/b&gt;" in html and "<b>Prado</b>" not in html
    assert "Sem locatário" in html


def test_chips_mostram_contagens_e_marcam_o_filtro_atual(cliente):
    entrar(cliente)
    html = cliente.get("/motos?situacao=alugada").text
    assert re.search(r'<a class="filtro-seg ativo" href="/motos\?situacao=alugada"[^>]*aria-current="true">Alugada <b>1</b>', html)
    assert re.search(r'<a class="filtro-seg" href="/motos"[^>]*>Todas <b>3</b></a>', html)
    assert "Honda CG 101" in html and "Factor" not in html


def test_situacao_invalida_vira_todas(cliente):
    entrar(cliente)
    html = cliente.get("/motos?situacao=xpto").text
    assert "Factor" in html and "Honda CG 101" in html


def test_busca_por_placa_com_hifen_e_por_locatario(cliente):
    entrar(cliente)
    assert "Factor" in cliente.get("/motos?q=abc-2d02").text
    html = cliente.get("/motos?q=joana").text
    assert "Honda CG 101" in html and "Factor" not in html


def test_busca_sem_resultado_mostra_o_estado_vazio(cliente):
    entrar(cliente)
    html = cliente.get("/motos?q=nao-existe").text
    assert "Nenhum veículo encontrado" in html
    assert "Limpar filtros" not in html and "aviso-filtro" not in html


def test_sem_motos_cadastradas_mostra_estado_vazio(cliente, base_motos):
    base_motos.motos.clear()
    entrar(cliente)
    html = cliente.get("/motos").text
    assert "Nenhum veículo cadastrado" in html and "<table" not in html


def test_termo_da_busca_e_escapado_no_campo(cliente):
    entrar(cliente)
    html = cliente.get('/motos?q="><script>alert(1)</script>').text
    assert "<script>alert(1)" not in html
    assert "&#34;&gt;&lt;script&gt;" in html


def test_paginacao_divide_a_lista_e_preserva_filtro_na_url(cliente, base_motos):
    base_motos.motos[:] = [_moto(i, "disponivel") for i in range(1, 26)]
    entrar(cliente)
    html = cliente.get("/motos").text
    assert "Mostrando 1 a 10 de 25" in html
    assert 'href="/motos?pagina=2"' in html
    pagina3 = cliente.get("/motos?pagina=3&situacao=disponivel").text
    assert "Mostrando 21 a 25 de 25" in pagina3
    assert 'href="/motos?situacao=disponivel&amp;pagina=2"' in pagina3
    assert 'rel="next"' not in pagina3 and 'href="/motos?situacao=disponivel&amp;pagina=4"' not in pagina3


def test_pagina_alem_do_fim_e_valor_invalido_nao_quebram(cliente, base_motos):
    base_motos.motos[:] = [_moto(i) for i in range(1, 13)]
    entrar(cliente)
    assert "Mostrando 11 a 12 de 12" in cliente.get("/motos?pagina=99").text
    assert "Mostrando 1 a 10 de 12" in cliente.get("/motos?pagina=abc").text
    assert "Mostrando 1 a 10 de 12" in cliente.get("/motos?por_pagina=7").text


def test_tamanho_da_pagina_e_escolhido_na_lista(cliente, base_motos):
    base_motos.motos[:] = [_moto(i) for i in range(1, 31)]
    entrar(cliente)
    html = cliente.get("/motos?por_pagina=25").text
    assert "Mostrando 1 a 25 de 30" in html
    assert re.search(r'<option value="25" selected>', html)
    assert 'href="/motos?por_pagina=25&amp;pagina=2"' in html


def test_htmx_devolve_so_o_resultado(cliente):
    entrar(cliente)
    html = cliente.get("/motos?situacao=alugada", headers=HTMX).text
    assert "<html" not in html and 'class="filtro-segmentado"' in html and "Honda CG 101" in html


def test_restaurar_o_historico_do_htmx_devolve_a_pagina_inteira(cliente):
    entrar(cliente)
    html = cliente.get("/motos", headers={**HTMX, "HX-History-Restore-Request": "true"}).text
    assert "<html" in html


def test_lista_nao_usa_estilo_nem_script_inline(cliente):
    entrar(cliente)
    html = cliente.get("/motos").text
    assert not re.search(r"\sstyle\s*=|<style[\s>]|\son[a-z]+\s*=", html)
    ids_com_rotulo = set(re.findall(r"<label[^>]*\sfor=\"([^\"]+)\"", html))
    for campo in re.findall(r"<(?:input|select|textarea)\b[^>]*>", html):
        if 'type="hidden"' not in campo:
            assert re.search(r'\sid="([^"]+)"', campo).group(1) in ids_com_rotulo


def _placas_na_ordem(html):
    return re.findall(r"ABC-1D0\d", html)


def test_cabecalhos_ordenaveis_e_ordem_pela_url(cliente):
    entrar(cliente)
    html = cliente.get("/motos?ordem=km").text
    assert 'aria-sort="ascending"' in html and 'id="ord-km"' in html
    assert 'href="/motos?ordem=-km"' in html  # próximo clique inverte
    assert 'name="ordem" value="km"' in html  # a busca digitada mantém a ordem
    crescente = _placas_na_ordem(html)
    decrescente = _placas_na_ordem(cliente.get("/motos?ordem=-km").text)
    assert crescente and decrescente == crescente[::-1]
    assert 'aria-sort="descending"' in cliente.get("/motos?ordem=-km").text


def test_ordem_invalida_volta_ao_padrao_e_paginacao_mantem_a_ordem(cliente):
    entrar(cliente)
    html = cliente.get("/motos?ordem=xpto").text
    assert 'aria-sort="ascending"' not in html and 'aria-sort="descending"' not in html
    assert 'name="ordem" value=""' in html
    assert "ordem=km" in cliente.get("/motos?ordem=km&situacao=disponivel", headers=HTMX).text  # chips preservam a ordem


def test_formulario_de_filtros_pede_para_lembrar_a_busca(cliente):
    entrar(cliente)
    assert '<form id="filtros" data-lembrar-filtros' in cliente.get("/motos").text


def test_botao_novo_e_busca_ficam_no_conteudo_para_os_atalhos(cliente):
    entrar(cliente)
    principal = cliente.get("/motos").text.split("<main", 1)[1]
    assert "data-atalho-novo" in principal and 'type="search"' in principal


def test_moto_vinculada_do_contrato_mostra_o_locatario_na_lista_e_na_busca(cliente, base_motos):
    """Contrato com várias motos: a parcela fica na principal, mas a vinculada também tem locatário."""
    base_motos.motos[1]["status"] = "alugada"
    base_motos.vinculos.append({"contrato_id": "k1", "moto_id": base_motos.motos[1]["id"]})
    entrar(cliente)
    html = cliente.get("/motos?q=joana").text
    assert "Honda CG 101" in html and "Factor" in html
    assert html.count("Joana &lt;b&gt;Prado&lt;/b&gt;") == 2


def test_vinculada_de_contrato_encerrado_volta_a_ficar_sem_locatario(cliente, base_motos):
    base_motos.vinculos.append({"contrato_id": "k0", "moto_id": base_motos.motos[1]["id"]})
    entrar(cliente)
    assert "Factor" not in cliente.get("/motos?q=joana").text


def test_lista_placa_e_locatario_levam_as_fichas(cliente, base_motos):
    entrar(cliente)
    html = cliente.get("/motos").text
    assert f'class="link-linha rc-so-larga" href="/motos/{base_motos.motos[0]["id"]}"><span class="placa">' in html
    assert 'class="linha-link"' in html
    assert '<a class="link-nome" href="/clientes/c1">Joana &lt;b&gt;Prado&lt;/b&gt;</a>' in html
