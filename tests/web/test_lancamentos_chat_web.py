"""Tela "Lançamentos do chat" (dono): lista, e o formulário para desfazer um lançamento automático."""

from tests.web.conftest import csrf_da_sessao, entrar


def _dados(token, **extra):
    return {"csrf_token": token, "motivo": "Lançado por engano", **extra}


def test_lista_mostra_os_lancamentos_e_o_botao_desfazer_so_quando_pode(cliente, base_lancamentos_chat):
    entrar(cliente)
    html = cliente.get("/lancamentos-chat").text
    assert "Pagamento de Ana Souza: R$ 150,00" in html and "Despesa (ABC1D23): R$ 90,00" in html
    assert 'href="/lancamentos-chat/l1/desfazer"' in html and 'href="/lancamentos-chat/l2/desfazer"' in html
    assert 'href="/lancamentos-chat/l3/desfazer"' not in html  # mais de 7 dias
    assert 'href="/lancamentos-chat/l4/desfazer"' not in html  # já desfeito
    assert "Lançado em duplicidade" in html


def test_lista_vazia_mostra_estado_vazio(cliente, base_lancamentos_chat):
    base_lancamentos_chat.lancamentos.clear()
    entrar(cliente)
    assert "Nenhum lançamento do chat ainda" in cliente.get("/lancamentos-chat").text


def test_formulario_de_desfazer_mostra_o_resumo(cliente, base_lancamentos_chat):
    entrar(cliente)
    html = cliente.get("/lancamentos-chat/l1/desfazer").text
    assert "Pagamento de Ana Souza: R$ 150,00" in html and 'action="/lancamentos-chat/l1/desfazer"' in html


def test_desfazer_grava_o_motivo_e_volta_para_a_lista(cliente, base_lancamentos_chat, acoes_lancamentos_chat_falsas):
    entrar(cliente)
    resposta = cliente.post("/lancamentos-chat/l1/desfazer", data=_dados(csrf_da_sessao(cliente), motivo="  Lançamento em duplicidade  "))
    assert resposta.status_code == 303 and resposta.headers["location"] == "/lancamentos-chat"
    assert acoes_lancamentos_chat_falsas.desfeitos == [("l1", "Lançamento em duplicidade")]
    assert "desfeito" in cliente.get("/lancamentos-chat").text


def test_motivo_ausente_ou_curto_nao_grava(cliente, base_lancamentos_chat, acoes_lancamentos_chat_falsas):
    entrar(cliente)
    token = csrf_da_sessao(cliente)
    for motivo in ("", "  ", "ab"):
        resposta = cliente.post("/lancamentos-chat/l1/desfazer", data=_dados(token, motivo=motivo))
        assert resposta.status_code == 422 and "mínimo 3 letras" in resposta.text
    longo = cliente.post("/lancamentos-chat/l1/desfazer", data=_dados(token, motivo="x" * 301))
    assert longo.status_code == 422 and "no máximo 300" in longo.text
    assert acoes_lancamentos_chat_falsas.desfeitos == []


def test_lancamento_que_ja_passou_do_prazo_nao_desfaz(cliente, base_lancamentos_chat, acoes_lancamentos_chat_falsas):
    entrar(cliente)
    html = cliente.get("/lancamentos-chat/l3/desfazer").text
    assert "Passaram mais de 7 dias" in html
    resposta = cliente.post("/lancamentos-chat/l3/desfazer", data=_dados(csrf_da_sessao(cliente)))
    assert resposta.status_code == 422 and "Passaram mais de 7 dias" in resposta.text
    assert acoes_lancamentos_chat_falsas.desfeitos == []


def test_lancamento_ja_desfeito_nao_desfaz_de_novo(cliente, base_lancamentos_chat, acoes_lancamentos_chat_falsas):
    entrar(cliente)
    resposta = cliente.post("/lancamentos-chat/l4/desfazer", data=_dados(csrf_da_sessao(cliente)))
    assert resposta.status_code == 422 and "já foi desfeito" in resposta.text
    assert acoes_lancamentos_chat_falsas.desfeitos == []


def test_lancamento_inexistente_devolve_404(cliente, base_lancamentos_chat):
    entrar(cliente)
    token = csrf_da_sessao(cliente)
    assert cliente.get("/lancamentos-chat/naoexiste/desfazer").status_code == 404
    assert cliente.post("/lancamentos-chat/naoexiste/desfazer", data=_dados(token)).status_code == 404


def test_recusa_do_banco_aparece_na_pagina(cliente, base_lancamentos_chat, acoes_lancamentos_chat_falsas):
    entrar(cliente)
    acoes_lancamentos_chat_falsas.falhar_com = ValueError("Este registro já tem outros dados ligados: corrija pelo app.")
    resposta = cliente.post("/lancamentos-chat/l1/desfazer", data=_dados(csrf_da_sessao(cliente)))
    assert resposta.status_code == 422 and "já tem outros dados ligados" in resposta.text


def test_lista_e_desfazer_exigem_dono_e_csrf(cliente, base_lancamentos_chat, acoes_lancamentos_chat_falsas):
    assert cliente.get("/lancamentos-chat").status_code in (303, 401, 403)
    assert cliente.get("/lancamentos-chat/l1/desfazer").status_code in (303, 401, 403)
    assert cliente.post("/lancamentos-chat/l1/desfazer", data={"motivo": "Lançado por engano"}).status_code in (303, 401, 403)
    entrar(cliente)
    assert cliente.post("/lancamentos-chat/l1/desfazer", data={"motivo": "Lançado por engano"}).status_code == 403
    assert acoes_lancamentos_chat_falsas.desfeitos == []
