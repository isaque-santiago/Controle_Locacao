"""Configurações: listar e aplicar registros do histórico dos chats no financeiro (só o dono; com CSRF)."""

from starlette.testclient import TestClient

from tests.web.conftest import CPF_LOCATARIO, csrf_da_sessao, entrar, extrair_csrf

URL_LISTAR = "/configuracoes/historico-chats/listar"
URL_APLICAR = "/configuracoes/historico-chats/aplicar"

_LINHA = {"id": "11111111-1111-1111-1111-111111111111", "fonte": "chat_financeiro", "tipo": "despesa", "situacao": "nova",
          "data": "2026-10-10", "resumo": "Despesa (ABC1D23): R$ 150,00 em 10/10/2026, manutencao", "detalhe": None,
          "fonte_nome": "Acompanhamento Financeiro", "tipo_nome": "Despesa", "situacao_nome": "Nova", "data_br": "10/10/2026"}
_LINHA_DIVERGE = {**_LINHA, "id": "22222222-2222-2222-2222-222222222222", "situacao": "diverge", "situacao_nome": "Diverge",
                  "detalhe": "No sistema, nesse dia e nesse veículo, há despesa de R$ 90,00."}


def test_pagina_oferece_so_o_botao_de_listar(cliente, base_configuracoes):
    entrar(cliente)
    html = cliente.get("/configuracoes").text
    assert f'action="{URL_LISTAR}"' in html and "Listar o que falta aplicar" in html
    assert f'action="{URL_APLICAR}"' not in html  # só aparece depois de listar


def test_listar_mostra_os_registros_e_o_ajuste_so_no_diverge(cliente, base_configuracoes, monkeypatch):
    from src.web import dados_configuracoes

    monkeypatch.setattr(dados_configuracoes.historico_chat, "a_aplicar", lambda: [_LINHA, _LINHA_DIVERGE])
    entrar(cliente)
    resposta = cliente.post(URL_LISTAR, data={"csrf_token": csrf_da_sessao(cliente)})
    html = resposta.text
    assert resposta.status_code == 200 and "2 registro(s)" in html
    assert "Despesa (ABC1D23)" in html and "No sistema, nesse dia e nesse veículo, há despesa de R$ 90,00." in html
    assert html.count(f'action="{URL_APLICAR}"') == 2
    assert html.count('name="ajustes"') == 1  # só a linha "diverge" pede ajuste
    assert f'value="{_LINHA["id"]}"' in html and f'value="{_LINHA_DIVERGE["id"]}"' in html


def test_listar_sem_registros_diz_que_nao_ha_nada(cliente, base_configuracoes, monkeypatch):
    from src.web import dados_configuracoes

    monkeypatch.setattr(dados_configuracoes.historico_chat, "a_aplicar", lambda: [])
    entrar(cliente)
    html = cliente.post(URL_LISTAR, data={"csrf_token": csrf_da_sessao(cliente)}).text
    assert "Nada a aplicar" in html and f'action="{URL_APLICAR}"' not in html


def test_erro_ao_listar_aparece_no_cartao_sem_derrubar_a_pagina(cliente, base_configuracoes, monkeypatch):
    from src.web import dados_configuracoes

    def falhar():
        raise RuntimeError("tabela inexistente")

    monkeypatch.setattr(dados_configuracoes.historico_chat, "a_aplicar", falhar)
    entrar(cliente)
    resposta = cliente.post(URL_LISTAR, data={"csrf_token": csrf_da_sessao(cliente)})
    assert resposta.status_code in (500, 503) and "tabela inexistente" not in resposta.text and "Backup manual" in resposta.text


def test_aplicar_grava_e_mostra_o_resumo(cliente, base_configuracoes, monkeypatch):
    from src.web import acoes_configuracoes

    chamadas = []
    monkeypatch.setattr(acoes_configuracoes.historico_chat, "aplicar",
                        lambda historico_id, ajustes: chamadas.append((historico_id, ajustes)) or {"resumo": "Despesa aplicada"})
    entrar(cliente)
    resposta = cliente.post(URL_APLICAR, data={"csrf_token": csrf_da_sessao(cliente), "historico_id": _LINHA["id"], "ajustes": ""},
                            follow_redirects=False)
    assert resposta.status_code == 303 and resposta.headers["location"] == "/configuracoes#cfg-historico"
    assert chamadas == [(_LINHA["id"], "")]
    assert "Aplicado: Despesa aplicada." in cliente.get("/configuracoes").text


def test_aplicar_com_ajuste_repassa_o_texto_digitado(cliente, base_configuracoes, monkeypatch):
    from src.web import acoes_configuracoes

    chamadas = []
    monkeypatch.setattr(acoes_configuracoes.historico_chat, "aplicar",
                        lambda historico_id, ajustes: chamadas.append((historico_id, ajustes)) or {"resumo": "ok"})
    entrar(cliente)
    cliente.post(URL_APLICAR, data={"csrf_token": csrf_da_sessao(cliente), "historico_id": _LINHA_DIVERGE["id"],
                                    "ajustes": '{"valor": "90.00"}'})
    assert chamadas == [(_LINHA_DIVERGE["id"], '{"valor": "90.00"}')]


def test_aplicar_erro_de_validacao_volta_com_a_mensagem(cliente, base_configuracoes, monkeypatch):
    from src.web import acoes_configuracoes

    def falhar(historico_id, ajustes):
        raise ValueError("Este registro diverge do sistema: informe os ajustes antes de aplicar.")

    monkeypatch.setattr(acoes_configuracoes.historico_chat, "aplicar", falhar)
    entrar(cliente)
    resposta = cliente.post(URL_APLICAR, data={"csrf_token": csrf_da_sessao(cliente), "historico_id": _LINHA_DIVERGE["id"], "ajustes": ""},
                            follow_redirects=False)
    assert resposta.status_code == 303
    assert "Este registro diverge do sistema" in cliente.get("/configuracoes").text


def test_exige_csrf_e_dono(cliente, base_configuracoes, monkeypatch):
    from src.web import acoes_configuracoes, dados_configuracoes

    chamadas = []
    monkeypatch.setattr(dados_configuracoes.historico_chat, "a_aplicar", lambda: chamadas.append("listar") or [])
    monkeypatch.setattr(acoes_configuracoes.historico_chat, "aplicar", lambda *a: chamadas.append("aplicar") or {"resumo": "x"})

    assert cliente.post(URL_LISTAR, data={"csrf_token": "x"}).status_code in (303, 401, 403)  # sem login
    assert cliente.post(URL_APLICAR, data={"csrf_token": "x", "historico_id": "1"}).status_code in (303, 401, 403)
    entrar(cliente)
    assert cliente.post(URL_LISTAR, data={"csrf_token": "errado"}).status_code == 403
    assert cliente.post(URL_APLICAR, data={"csrf_token": "errado", "historico_id": "1"}).status_code == 403
    assert chamadas == []

    locatario = TestClient(cliente.app, follow_redirects=False, raise_server_exceptions=False)  # outro navegador, no mesmo app
    entrar(locatario, identificador=CPF_LOCATARIO, senha="senha-locatario")
    token = extrair_csrf(locatario.get("/portal").text)
    assert locatario.post(URL_LISTAR, data={"csrf_token": token}).status_code == 403
    assert locatario.post(URL_APLICAR, data={"csrf_token": token, "historico_id": "1"}).status_code == 403
    assert chamadas == []
