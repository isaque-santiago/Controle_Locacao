"""Leitura e validação das credenciais públicas do Supabase.

Em produção os valores vêm de variáveis de ambiente. Em desenvolvimento, na falta delas, lê-se
`.env` na raiz do projeto (ignorado pelo git; guarda só a URL e a anon key do projeto de dev).
"""

import os
from pathlib import Path

_SEGREDOS_DEV = Path(__file__).resolve().parent.parent / ".env"


def _segredo_do_arquivo(nome: str) -> str | None:
    """Valor de `nome` no `.env` de desenvolvimento (`CHAVE=valor`), ou None se não houver."""
    try:
        linhas = _SEGREDOS_DEV.read_text(encoding="utf-8-sig").splitlines()
    except OSError:
        return None
    for linha in linhas:
        linha = linha.strip()
        if not linha or linha.startswith("#"):
            continue
        linha = linha.removeprefix("export ").lstrip()
        chave, separador, valor = linha.partition("=")
        if not separador or chave.strip() != nome:
            continue
        valor = valor.strip()
        if len(valor) >= 2 and valor[0] == valor[-1] and valor[0] in "\"'":
            return valor[1:-1]
        return valor.split(" #", 1)[0].strip()
    return None


def _ler(nome: str) -> str | None:
    return os.getenv(nome) or _segredo_do_arquivo(nome)


def get_supabase_url() -> str:
    valor = _ler("SUPABASE_URL")
    if not valor or "SEU-PROJETO" in valor:
        raise RuntimeError("SUPABASE_URL não foi configurada.")
    return valor.rstrip("/")


def get_supabase_anon_key() -> str:
    valor = _ler("SUPABASE_ANON_KEY")
    if not valor or valor == "sua-anon-key":
        raise RuntimeError("SUPABASE_ANON_KEY não foi configurada.")
    return valor


# Campos do LOCADOR no contrato em PDF; cada um vem da variável `LOCADOR_<CAMPO EM MAIÚSCULAS>`.
CAMPOS_LOCADOR = (
    "nome", "cnpj", "inscricao_estadual", "email", "telefones", "endereco",
    "representante_nome", "representante_qualificacao", "representante_rg", "representante_cpf",
    "cidade", "foro",
)


def get_locador() -> dict:
    """Dados da empresa LOCADORA para o contrato: variáveis `LOCADOR_*` (ou o `.env` de dev).

    Ficam fora do repositório (têm CNPJ e documentos pessoais do representante). Só entram os campos
    preenchidos; sem nenhum, devolve {} e o contrato sai com linhas em branco no lugar do locador.
    """
    dados = {campo: (_ler(f"LOCADOR_{campo.upper()}") or "").strip() for campo in CAMPOS_LOCADOR}
    return {campo: valor for campo, valor in dados.items() if valor}


def get_evolution() -> dict:
    """Dados da Evolution API para o envio de WhatsApp: `EVOLUTION_URL`, `EVOLUTION_APIKEY`, `EVOLUTION_INSTANCIA`
    e `EVOLUTION_VERSAO` (1 ou 2; padrão 2). Ficam só no ambiente (Coolify) ou no `.env` de dev."""
    dados = {
        "url": (_ler("EVOLUTION_URL") or "").strip().rstrip("/"),
        "apikey": (_ler("EVOLUTION_APIKEY") or "").strip(),
        "instancia": (_ler("EVOLUTION_INSTANCIA") or "").strip(),
        "versao": (_ler("EVOLUTION_VERSAO") or "2").strip(),
    }
    faltando = [nome for nome in ("url", "apikey", "instancia") if not dados[nome]]
    if faltando:
        raise RuntimeError("Evolution API não configurada: faltam " + ", ".join(f"EVOLUTION_{n.upper()}" for n in faltando) + ".")
    if dados["versao"] not in ("1", "2"):
        raise RuntimeError("EVOLUTION_VERSAO deve ser 1 ou 2.")
    dados["versao"] = int(dados["versao"])
    return dados


def get_cora() -> dict:
    """Dados da API do Cora (Integração Direta, mTLS) para a verificação de Pix recebido (seção 25 do plano):
    `CORA_URL_TOKEN`, `CORA_URL_EXTRATO` (URLs inteiras — ainda não há um caminho confirmado com o suporte do
    Cora para fixar aqui), `CORA_CLIENT_ID`, `CORA_CERTIFICADO_PATH` e `CORA_CHAVE_PATH` (caminhos locais do
    certificado e da chave privada; os arquivos ficam fora do repositório). Ficam só no ambiente (Coolify) ou
    no `.env` de dev."""
    dados = {
        "url_token": (_ler("CORA_URL_TOKEN") or "").strip().rstrip("/"),
        "url_extrato": (_ler("CORA_URL_EXTRATO") or "").strip(),
        "client_id": (_ler("CORA_CLIENT_ID") or "").strip(),
        "certificado": (_ler("CORA_CERTIFICADO_PATH") or "").strip(),
        "chave": (_ler("CORA_CHAVE_PATH") or "").strip(),
    }
    faltando = [nome for nome in dados if not dados[nome]]
    if faltando:
        raise RuntimeError("Cora não configurado: faltam " + ", ".join(f"CORA_{n.upper()}" for n in faltando) + ".")
    return dados


def get_servico_mensagens() -> tuple[str, str]:
    """E-mail e senha do usuário de serviço do envio de WhatsApp (`SERVICO_MENSAGENS_EMAIL` e `SERVICO_MENSAGENS_SENHA`)."""
    email = (_ler("SERVICO_MENSAGENS_EMAIL") or "").strip()
    senha = _ler("SERVICO_MENSAGENS_SENHA") or ""
    if not email or not senha:
        raise RuntimeError("Usuário de serviço não configurado: faltam SERVICO_MENSAGENS_EMAIL e SERVICO_MENSAGENS_SENHA.")
    return email, senha


def get_servico_conector() -> tuple[str, str]:
    """E-mail e senha do usuário de serviço do conector do claude.ai (`SERVICO_CONECTOR_EMAIL` e `SERVICO_CONECTOR_SENHA`).

    Ele só executa as RPCs `rpc_conector_*`; a `service_role` não é usada. Sem as duas variáveis, o conector responde só ao `ping`."""
    email = (_ler("SERVICO_CONECTOR_EMAIL") or "").strip()
    senha = _ler("SERVICO_CONECTOR_SENHA") or ""
    if not email or not senha:
        raise RuntimeError("Usuário de serviço do conector não configurado: faltam SERVICO_CONECTOR_EMAIL e SERVICO_CONECTOR_SENHA.")
    return email, senha


def get_servico_cora() -> tuple[str, str]:
    """E-mail e senha do usuário de serviço da verificação de Pix pelo Cora (`SERVICO_CORA_EMAIL` e
    `SERVICO_CORA_SENHA`). Ele só executa as RPCs `rpc_cora_*`; a `service_role` não é usada."""
    email = (_ler("SERVICO_CORA_EMAIL") or "").strip()
    senha = _ler("SERVICO_CORA_SENHA") or ""
    if not email or not senha:
        raise RuntimeError("Usuário de serviço do Cora não configurado: faltam SERVICO_CORA_EMAIL e SERVICO_CORA_SENHA.")
    return email, senha


def get_suporte_whatsapp() -> str | None:
    """Link do WhatsApp do suporte (`SUPORTE_WHATSAPP`), mostrado na tela de Ajuda. Aceita um número
    (só dígitos, com DDI) ou um link `https://wa.me/...` já pronto; sem a variável, o botão não aparece."""
    valor = (_ler("SUPORTE_WHATSAPP") or "").strip()
    if not valor:
        return None
    if valor.startswith("http://") or valor.startswith("https://"):
        return valor
    return f"https://wa.me/{valor}"


EMPRESA_NOS_TEXTOS = "LA Locadora"


def get_textos_whatsapp() -> dict:
    """O que entra nos textos de WhatsApp: `WHATSAPP_EMPRESA` (nome na saudação; sem ela, "LA Locadora"),
    `WHATSAPP_PIX` (chave Pix estática, opcional) e `PORTAL_URL` (link do portal do locatário, opcional).

    Com o link do portal definido, os avisos de documento convidam o locatário a enviar o comprovante pelo portal
    (`comprovante_no_portal`), além de poder mandar ao dono."""
    # Não usa LOCADOR_NOME: é a razão social do contrato, que soa estranha numa conversa no grupo.
    empresa = (_ler("WHATSAPP_EMPRESA") or "").strip() or EMPRESA_NOS_TEXTOS
    link_portal = (_ler("PORTAL_URL") or "").strip() or None
    return {
        "empresa": empresa,
        "pix": (_ler("WHATSAPP_PIX") or "").strip() or None,
        "link_portal": link_portal,
        "comprovante_no_portal": link_portal is not None,
    }
