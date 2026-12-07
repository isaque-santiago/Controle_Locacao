"""Convites de acesso para administradores (Dono e Financeiro): código de uso único, válido por 48
horas (`rpc_convite_administrador_gerar`/`_listar`/`_cancelar`, migration
`20261207150000_convites_administrador.sql`). Quem aceita o convite escolhe o próprio e-mail e senha
na Edge Function `aceitar-convite-administrador` — funções puras, sem tocar o banco.

Dono e Financeiro têm o mesmo acesso (`is_dono()` não diferencia); o papel é só um rótulo de exibição."""

import re
import secrets

from src.domain.acesso_locatario import TAMANHO_MINIMO_SENHA, validar_nova_senha  # noqa: F401 (reexportado)

PAPEIS = ("dono", "financeiro")
ROTULOS_PAPEL = {"dono": "Dono", "financeiro": "Financeiro"}
VALIDADE_HORAS = 48
_ALFABETO_CODIGO = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"  # sem 0/O, 1/I/L: não dá para confundir ao digitar
_TAMANHO_CODIGO = 8
_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class ErroDeCampos(ValueError):
    def __init__(self, erros: dict):
        super().__init__("Campos inválidos")
        self.erros = erros


def rotulo_papel(papel: str) -> str:
    return ROTULOS_PAPEL.get(papel, papel)


def gerar_codigo() -> str:
    """Código de 8 caracteres (sem traço; a tela é quem mostra 'XXXX-XXXX')."""
    return "".join(secrets.choice(_ALFABETO_CODIGO) for _ in range(_TAMANHO_CODIGO))


def formatar_codigo(codigo: str) -> str:
    """Para exibir: 'Y36MJC4M' -> 'Y36M-JC4M'."""
    codigo = normalizar_codigo(codigo)
    return f"{codigo[:4]}-{codigo[4:]}" if len(codigo) == _TAMANHO_CODIGO else codigo


def normalizar_codigo(valor: str) -> str:
    """Maiúsculas, sem espaço nem traço — para gravar ou comparar com o que a pessoa digitou."""
    return "".join(c for c in (valor or "").upper() if c.isalnum())


def ler_papel(entrada: dict) -> str:
    papel = (entrada.get("papel") or "").strip().lower()
    if papel not in PAPEIS:
        raise ErroDeCampos({"papel": "Escolha Dono ou Financeiro."})
    return papel


def ler_cadastro_convite(entrada: dict) -> dict:
    """Valida o formulário de quem aceita um convite: código, nome, e-mail e a senha escolhida.

    Devolve {"codigo", "nome", "email", "senha"} ou levanta `ErroDeCampos`."""
    erros: dict[str, str] = {}

    codigo = normalizar_codigo(entrada.get("codigo", ""))
    if len(codigo) != _TAMANHO_CODIGO:
        erros["codigo"] = "Código: confira o código recebido."

    nome = (entrada.get("nome") or "").strip()
    if not nome:
        erros["nome"] = "Nome: informe seu nome."
    elif len(nome) > 160:
        erros["nome"] = "Nome: no máximo 160 caracteres."

    email = (entrada.get("email") or "").strip().lower()
    if not _EMAIL_RE.match(email):
        erros["email"] = "E-mail: informe um e-mail válido."

    senha = entrada.get("senha") or ""
    confirmacao = entrada.get("confirmar_senha") or ""
    try:
        senha = validar_nova_senha(senha, confirmacao)
    except ValueError as erro:
        erros["senha"] = str(erro)

    if erros:
        raise ErroDeCampos(erros)
    return {"codigo": codigo, "nome": nome, "email": email, "senha": senha}
