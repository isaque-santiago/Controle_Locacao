"""Regras puras do convite de acesso a administrador (Dono/Financeiro)."""

import pytest

from src.domain.convites_administrador import (
    ErroDeCampos,
    formatar_codigo,
    gerar_codigo,
    ler_cadastro_convite,
    ler_papel,
    normalizar_codigo,
    rotulo_papel,
)


def test_gerar_codigo_tem_oito_caracteres_do_alfabeto_sem_ambiguidade():
    codigo = gerar_codigo()
    assert len(codigo) == 8
    assert not set(codigo) & set("0O1IL")


def test_gerar_codigo_e_imprevisivel():
    assert gerar_codigo() != gerar_codigo()


def test_formatar_codigo_poe_o_traco_no_meio():
    assert formatar_codigo("y36mjc4m") == "Y36M-JC4M"


def test_normalizar_codigo_remove_espaco_e_traco_e_poe_maiusculo():
    assert normalizar_codigo(" y36m-jc4m ") == "Y36MJC4M"


def test_rotulo_papel_conhecido_e_desconhecido():
    assert rotulo_papel("financeiro") == "Financeiro"
    assert rotulo_papel("dono") == "Dono"
    assert rotulo_papel("outro") == "outro"


def test_ler_papel_aceita_dono_e_financeiro():
    assert ler_papel({"papel": "Financeiro"}) == "financeiro"


def test_ler_papel_recusa_papel_desconhecido():
    with pytest.raises(ErroDeCampos) as erro:
        ler_papel({"papel": "gerente"})
    assert "papel" in erro.value.erros


def test_ler_cadastro_convite_aceita_formulario_valido():
    cadastro = ler_cadastro_convite({
        "codigo": "y36m-jc4m", "nome": "Maria Financeiro", "email": "maria@exemplo.com",
        "senha": "senha12345", "confirmar_senha": "senha12345",
    })
    assert cadastro == {"codigo": "Y36MJC4M", "nome": "Maria Financeiro", "email": "maria@exemplo.com", "senha": "senha12345"}


def test_ler_cadastro_convite_junta_todos_os_erros():
    with pytest.raises(ErroDeCampos) as erro:
        ler_cadastro_convite({"codigo": "123", "nome": "", "email": "nao-e-email", "senha": "123", "confirmar_senha": "456"})
    assert set(erro.value.erros) == {"codigo", "nome", "email", "senha"}


def test_ler_cadastro_convite_recusa_senhas_diferentes():
    with pytest.raises(ErroDeCampos) as erro:
        ler_cadastro_convite({
            "codigo": "y36m-jc4m", "nome": "Maria", "email": "maria@exemplo.com",
            "senha": "senha12345", "confirmar_senha": "outra12345",
        })
    assert "senha" in erro.value.erros
