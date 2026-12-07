"""Aceitar convite de administrador (tela pública): quem recebeu o código escolhe o próprio e-mail e senha."""

from tests.web.conftest import extrair_csrf


def _abrir(cliente, codigo=""):
    pagina = cliente.get("/convite-administrador", params={"codigo": codigo} if codigo else None)
    assert pagina.status_code == 200
    return extrair_csrf(pagina.text)


def _dados(token, **extra):
    return {"csrf_token": token, "codigo": "Y36M-JC4M", "nome": "Maria Financeiro", "email": "maria@exemplo.com",
            "senha": "senha12345", "confirmar_senha": "senha12345", **extra}


def test_tela_pede_codigo_nome_email_e_senha(cliente):
    html = cliente.get("/convite-administrador").text
    assert "Aceitar convite" in html and 'name="codigo"' in html and 'name="nome"' in html
    assert 'name="email"' in html and 'name="senha"' in html and 'name="confirmar_senha"' in html


def test_codigo_da_querystring_vem_preenchido(cliente):
    html = cliente.get("/convite-administrador", params={"codigo": "Y36M-JC4M"}).text
    assert 'value="Y36M-JC4M"' in html


def test_convite_aceito_cria_o_acesso_e_confirma(cliente, base_administradores):
    token = _abrir(cliente)
    resposta = cliente.post("/convite-administrador", data=_dados(token))
    assert resposta.status_code == 200 and "Acesso criado" in resposta.text
    assert base_administradores.aceitos == [("Y36MJC4M", "Maria Financeiro", "maria@exemplo.com", "senha12345")]


def test_campos_invalidos_voltam_com_erro_e_nao_chamam_o_servico(cliente, base_administradores):
    token = _abrir(cliente)
    resposta = cliente.post("/convite-administrador", data=_dados(token, codigo="123", nome="", email="nao-e-email"))
    assert resposta.status_code == 400
    assert "informe seu nome" in resposta.text.lower() or "Nome" in resposta.text
    assert base_administradores.aceitos == []


def test_senhas_diferentes_voltam_com_erro(cliente, base_administradores):
    token = _abrir(cliente)
    resposta = cliente.post("/convite-administrador", data=_dados(token, confirmar_senha="outra12345"))
    assert resposta.status_code == 400 and base_administradores.aceitos == []


def test_codigo_invalido_mostra_a_mensagem_da_edge_function(cliente, base_administradores):
    base_administradores.aceitar_falha = ValueError("Este código já foi usado.")
    token = _abrir(cliente)
    resposta = cliente.post("/convite-administrador", data=_dados(token))
    assert resposta.status_code == 400 and "Este código já foi usado." in resposta.text


def test_sem_o_token_o_pedido_e_recusado(cliente, base_administradores):
    cliente.get("/convite-administrador")
    assert cliente.post("/convite-administrador", data=_dados("errado")).status_code in (400, 403)
    assert base_administradores.aceitos == []


def test_quem_ja_tem_sessao_e_redirecionado(cliente, base_administradores):
    from tests.web.conftest import entrar

    entrar(cliente)
    resposta = cliente.get("/convite-administrador", follow_redirects=False)
    assert resposta.status_code == 303 and resposta.headers["location"] == "/"
