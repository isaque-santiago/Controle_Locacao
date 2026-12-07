"""Tela de usuários do sistema (administradores): gerar convite, listar, cancelar, editar e remover."""

from tests.web.conftest import ADMINISTRADOR_DONO, ADMINISTRADOR_FINANCEIRO, CONVITE_PENDENTE, csrf_da_sessao, entrar


def test_pagina_lista_administradores_e_convites(cliente, base_administradores):
    entrar(cliente)
    html = cliente.get("/administradores").text
    assert "Usuários do sistema" in html and "Dono da Locadora" in html and "Fulano Financeiro" in html
    assert "Y36M-JC4M" in html and "Financeiro" in html


def test_locatario_nao_acessa_a_tela(cliente, base_administradores):
    entrar(cliente, identificador="123.456.789-09", senha="senha-locatario")
    assert cliente.get("/administradores").status_code == 403


def test_gera_convite_de_financeiro(cliente, base_administradores):
    entrar(cliente)
    resposta = cliente.post("/administradores/convites", data={"csrf_token": csrf_da_sessao(cliente), "papel": "financeiro"})
    assert resposta.status_code == 303 and resposta.headers["location"] == "/administradores"
    assert len(base_administradores.gerados) == 1 and base_administradores.gerados[0][1] == "financeiro"
    assert "Convite de Financeiro gerado" in cliente.get("/administradores").text


def test_papel_invalido_no_convite_mostra_erro_e_nao_grava(cliente, base_administradores):
    entrar(cliente)
    resposta = cliente.post("/administradores/convites", data={"csrf_token": csrf_da_sessao(cliente), "papel": "gerente"})
    assert resposta.status_code == 422 and "Escolha Dono ou Financeiro." in resposta.text
    assert base_administradores.gerados == []


def test_cancela_convite_pendente(cliente, base_administradores):
    entrar(cliente)
    resposta = cliente.post(f"/administradores/convites/{CONVITE_PENDENTE}/cancelar", data={"csrf_token": csrf_da_sessao(cliente)})
    assert resposta.status_code == 303
    assert base_administradores.cancelados == [CONVITE_PENDENTE]
    assert "Convite cancelado." in cliente.get("/administradores").text


def test_atualiza_nome_e_papel_do_administrador(cliente, base_administradores):
    entrar(cliente)
    resposta = cliente.post(
        f"/administradores/{ADMINISTRADOR_FINANCEIRO}",
        data={"csrf_token": csrf_da_sessao(cliente), "nome": "Maria Financeiro", "papel": "dono"},
    )
    assert resposta.status_code == 303
    assert base_administradores.atualizados == [(ADMINISTRADOR_FINANCEIRO, "Maria Financeiro", "dono")]
    assert "Dados de Maria Financeiro atualizados." in cliente.get("/administradores").text


def test_papel_invalido_ao_atualizar_nao_chama_o_servico(cliente, base_administradores):
    entrar(cliente)
    resposta = cliente.post(
        f"/administradores/{ADMINISTRADOR_FINANCEIRO}",
        data={"csrf_token": csrf_da_sessao(cliente), "nome": "Maria", "papel": "gerente"},
    )
    assert resposta.status_code == 303 and base_administradores.atualizados == []


def test_remove_administrador(cliente, base_administradores):
    entrar(cliente)
    resposta = cliente.post(
        f"/administradores/{ADMINISTRADOR_FINANCEIRO}/remover",
        data={"csrf_token": csrf_da_sessao(cliente), "nome": "Fulano Financeiro"},
    )
    assert resposta.status_code == 303
    assert base_administradores.removidos == [ADMINISTRADOR_FINANCEIRO]
    assert "Acesso de Fulano Financeiro removido." in cliente.get("/administradores").text


def test_falha_do_banco_ao_remover_o_ultimo_mostra_a_mensagem(cliente, base_administradores):
    entrar(cliente)
    base_administradores.falhar_com = ValueError("Não é possível remover o último administrador do sistema.")
    resposta = cliente.post(
        f"/administradores/{ADMINISTRADOR_DONO}/remover",
        data={"csrf_token": csrf_da_sessao(cliente), "nome": "Dono da Locadora"},
    )
    assert resposta.status_code == 303
    assert "Não é possível remover o último administrador do sistema." in cliente.get("/administradores").text


def test_sem_csrf_as_mutacoes_sao_recusadas(cliente, base_administradores):
    entrar(cliente)
    assert cliente.post("/administradores/convites", data={"papel": "dono"}).status_code in (400, 403)
    assert base_administradores.gerados == []
