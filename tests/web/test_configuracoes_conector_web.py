"""Configurações: quem autorizou o conector do claude.ai e revogação por pessoa (etapa 2, lacuna 2)."""

from tests.web.conftest import csrf_da_sessao, entrar

AUTORIZACOES = [
    {"usuario_id": "u1", "nome": "Fulano Dono", "emitido_em": "2026-12-01T12:00:00+00:00", "expira_em": "2027-03-01T12:00:00+00:00"},
    {"usuario_id": "u2", "nome": None, "emitido_em": "2026-12-02T12:00:00+00:00", "expira_em": "2027-03-02T12:00:00+00:00"},
]


def test_pagina_oferece_so_o_botao_de_listar(cliente, base_configuracoes):
    entrar(cliente)
    html = cliente.get("/configuracoes").text
    assert "Conector do claude.ai" in html and 'action="/configuracoes/conector/listar"' in html
    assert "Ver quem autorizou o conector" in html and "/conector/revogar" not in html


def test_listar_mostra_quem_autorizou_com_nome_e_validade(cliente, base_configuracoes):
    base_configuracoes.autorizacoes_conector = AUTORIZACOES
    entrar(cliente)
    html = cliente.post("/configuracoes/conector/listar", data={"csrf_token": csrf_da_sessao(cliente)}).text
    assert "Fulano Dono" in html and "(sem nome)" in html
    assert "01/12/2026" in html and "01/03/2027" in html
    assert 'action="/configuracoes/conector/revogar"' in html and html.count("Revogar") >= 2
    assert 'name="usuario_id" value="u1"' in html
    assert 'data-confirmar="Revogar o acesso de Fulano Dono ao conector do claude.ai?' in html


def test_listar_sem_ninguem_diz_que_nao_ha_autorizacao(cliente, base_configuracoes):
    entrar(cliente)
    html = cliente.post("/configuracoes/conector/listar", data={"csrf_token": csrf_da_sessao(cliente)}).text
    assert "Nenhum administrador tem o conector autorizado agora." in html


def test_erro_ao_listar_aparece_no_cartao_sem_derrubar_a_pagina(cliente, base_configuracoes):
    base_configuracoes.erro_conector = RuntimeError("tabela inexistente")
    entrar(cliente)
    resposta = cliente.post("/configuracoes/conector/listar", data={"csrf_token": csrf_da_sessao(cliente)})
    assert resposta.status_code in (500, 503) and "tabela inexistente" not in resposta.text and "Backup manual" in resposta.text


def test_revogar_avisa_quem_e_volta_para_o_cartao(cliente, base_configuracoes):
    base_configuracoes.autorizacoes_conector = AUTORIZACOES
    entrar(cliente)
    resposta = cliente.post("/configuracoes/conector/revogar", data={"csrf_token": csrf_da_sessao(cliente), "usuario_id": "u1"})
    assert resposta.status_code == 303 and resposta.headers["location"] == "/configuracoes#cfg-conector"
    assert base_configuracoes.revogados_conector == ["u1"]
    assert "Acesso do conector revogado para Fulano Dono." in cliente.get("/configuracoes").text


def test_revogar_sem_nome_cadastrado_usa_rotulo_padrao(cliente, base_configuracoes):
    base_configuracoes.autorizacoes_conector = AUTORIZACOES
    entrar(cliente)
    cliente.post("/configuracoes/conector/revogar", data={"csrf_token": csrf_da_sessao(cliente), "usuario_id": "u2"})
    assert "Acesso do conector revogado para esse administrador." in cliente.get("/configuracoes").text


def test_erro_ao_revogar_mostra_a_mensagem_e_nao_revoga(cliente, base_configuracoes):
    base_configuracoes.erro_conector = RuntimeError("Supabase fora do ar")
    entrar(cliente)
    resposta = cliente.post("/configuracoes/conector/revogar", data={"csrf_token": csrf_da_sessao(cliente), "usuario_id": "u1"})
    assert resposta.status_code == 303 and base_configuracoes.revogados_conector == []
    assert "Supabase fora do ar" not in cliente.get("/configuracoes").text


def test_listar_e_revogar_exigem_dono_e_csrf(cliente, base_configuracoes):
    for caminho in ("listar", "revogar"):
        assert cliente.post(f"/configuracoes/conector/{caminho}", data={}).status_code in (303, 401, 403)
    entrar(cliente)
    for caminho in ("listar", "revogar"):
        assert cliente.post(f"/configuracoes/conector/{caminho}", data={}).status_code in (400, 403)
    assert base_configuracoes.revogados_conector == []
    cliente.post("/logout", data={"csrf_token": csrf_da_sessao(cliente)})
    entrar(cliente, identificador="123.456.789-09", senha="senha-locatario")
    assert cliente.post("/configuracoes/conector/revogar", data={}).status_code == 403
