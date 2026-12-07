"""Ferramentas do conector do claude.ai que falam com o banco (seção 24.7b do plano).

O app entra no Supabase como o **usuário de serviço do conector**, que só executa as RPCs `rpc_conector_*` (a `service_role` nunca é
usada): mesmo que algo aqui falhasse, o banco não deixaria o chat ler tabelas, editar ou apagar. Cada ferramenta normaliza os
argumentos com as regras de `src/domain/pendencias.py`, chama a RPC e devolve um texto para o Claude: gravou, ou **NÃO gravou** e o
motivo, para ele perguntar ao usuário na conversa e tentar de novo. Erros inesperados nunca vão em detalhe para o chat."""

import logging
from datetime import datetime, timezone
from decimal import Decimal
from threading import Lock
from time import time

from postgrest.exceptions import APIError

from src import db
from src.domain.formatadores import formatar_data, formatar_data_hora, formatar_moeda
from src.domain.historico_chat import lacunas, normalizar_lote, periodos_cobertos
from src.domain.pendencias import (
    chave_operacao_padrao,
    normalizar_cliente,
    normalizar_contrato,
    normalizar_despesa,
    normalizar_pagamento,
    normalizar_veiculo,
)
from src.domain.valores import hoje_br
from src.repositories import conector as repositorio
from src.services.autenticacao import CredenciaisInvalidas, ServicoAutenticacao

log = logging.getLogger("locacao.conector")

_CODIGO_REGRA_DE_NEGOCIO = "P0001"  # `raise exception` das RPCs: a mensagem já está em português e pode ir para o chat
_MARGEM_RENOVAR_SEGUNDOS = 120
MENSAGEM_FALHA = "Não foi possível falar com o sistema agora. Nada foi gravado; tente de novo em instantes."
_ROTULO_ESTADO = {"aprovada": "gravado", "desfeita": "desfeito pelo dono", "pendente": "aguardando o dono", "recusada": "recusado pelo dono"}


def _inteiro(valor, padrao: int) -> int:
    if valor in (None, ""):
        return padrao
    try:
        return int(valor)
    except (TypeError, ValueError):
        raise ValueError("O limite precisa ser um número inteiro.") from None


def _resposta(texto: str, erro: bool = False) -> dict:
    return {"texto": texto, "erro": erro}


def texto_da_gravacao(r: dict) -> dict:
    """Resultado de uma RPC de gravação em texto para o chat. Quando NÃO gravou, é erro: o Claude deve perguntar ao usuário."""
    if r.get("gravado"):
        return _resposta(("Já estava gravado: " if r.get("repetida") else "Gravado: ") + f"{r.get('resumo')}.")
    motivo = r.get("motivo") or r.get("status") or "nao_gravado"
    return _resposta(f"NÃO GRAVADO ({motivo}): {r.get('mensagem')} Pergunte ao usuário o que falta e tente de novo.", erro=True)


def texto_das_cobrancas(linhas: list[dict]) -> dict:
    if not linhas:
        return _resposta("Nenhuma cobrança em aberto combina com a busca.")
    itens = [
        f"- cobranca_id={c['cobranca_id']} | {c['cliente_nome']} (CPF final {c['cpf_final']}) | placa {c['placa']} | "
        f"vencimento {formatar_data(c['vencimento'])} | valor {formatar_moeda(c['valor'])} | saldo {formatar_moeda(c['saldo'])}"
        for c in linhas
    ]
    clientes = {(c["cliente_nome"], c["cpf_final"]) for c in linhas}
    aviso = "\nHá mais de um cliente na lista: pergunte ao usuário qual é antes de registrar." if len(clientes) > 1 else ""
    return _resposta(f"{len(linhas)} cobrança(s) em aberto:\n" + "\n".join(itens) + aviso)


def texto_dos_veiculos(linhas: list[dict]) -> dict:
    if not linhas:
        return _resposta("Nenhum veículo combina com a busca.")
    return _resposta("\n".join(f"- moto_id={v['moto_id']} | {v['placa']} | {v['descricao']} | {v['status']}" for v in linhas))


def texto_dos_clientes(linhas: list[dict]) -> dict:
    if not linhas:
        return _resposta("Nenhum cliente combina com a busca.")
    itens = [f"- cliente_id={c['cliente_id']} | {c['nome']} (CPF final {c['cpf_final']}) | {c['status']}" for c in linhas]
    aviso = "\nMais de um cliente combina: confirme qual é antes de criar o contrato." if len(linhas) > 1 else ""
    return _resposta(f"{len(linhas)} cliente(s):\n" + "\n".join(itens) + aviso)


def texto_dos_atrasados(linhas: list[dict]) -> dict:
    """Cobranças em atraso, com os encargos (multa + adicional diário) já somados ao saldo."""
    if not linhas:
        return _resposta("Nenhuma cobrança em atraso.")
    itens = [
        f"- cobranca_id={c['cobranca_id']} | {c['cliente_nome']} (CPF final {c['cpf_final']}) | placa {c['placa']} | "
        f"vencimento {formatar_data(c['vencimento'])} | {c['dias_atraso']} dia(s) de atraso | saldo {formatar_moeda(Decimal(c['saldo']))} | "
        f"encargos até hoje {formatar_moeda(Decimal(c['encargos']))} | total com encargos {formatar_moeda(Decimal(c['total']))}"
        for c in linhas
    ]
    return _resposta(f"{len(linhas)} cobrança(s) em atraso:\n" + "\n".join(itens))


def texto_dos_lancamentos(linhas: list[dict]) -> dict:
    if not linhas:
        return _resposta("O chat ainda não gravou nada.")
    return _resposta("\n".join(
        f"- {formatar_data_hora(x['criado_em'])} | {x['resumo']} | {_ROTULO_ESTADO.get(x['status'], x['status'])}"
        + (" | automático" if x.get("decisao_automatica") else "") for x in linhas))


_NOME_DA_FONTE = {"chat_financeiro": "Acompanhamento Financeiro", "chat_contratos": "Contratos Locadora"}
_ROTULO_DA_SITUACAO = {"ja_existe": "já existem no sistema", "nova": "novos", "diverge": "divergem do sistema", "sem_comparacao": "sem comparação automática"}
_ORDEM_DAS_SITUACOES = ("ja_existe", "nova", "diverge", "sem_comparacao")


def texto_do_lote(r: dict) -> dict:
    """Resposta da entrega de um lote do histórico (rascunho; nada vai para o financeiro)."""
    situacoes = r.get("situacoes") or {}
    partes = [f"{situacoes[s]} {_ROTULO_DA_SITUACAO[s]}" for s in _ORDEM_DAS_SITUACOES if situacoes.get(s)]
    comparacao = " Comparação com o sistema: " + "; ".join(partes) + "." if partes else ""
    parecidos = r.get("parecidos_com_trecho_diferente") or []
    aviso = (f" ATENÇÃO: {len(parecidos)} registro(s) parecem iguais a outros já entregues, mas com outro trecho do chat ({'; '.join(parecidos[:5])}). "
             "Se forem fatos distintos (por exemplo, dois pagamentos iguais no mesmo dia), reenvie com ocorrencia=2.") if parecidos else ""
    return _resposta(f"Lote recebido: {r['recebidos']} registro(s), {r['inseridos']} novo(s) no rascunho e {r['repetidos']} já entregue(s) antes."
                     + comparacao + aviso + " Nada foi gravado no financeiro. Continue com o próximo período; ao terminar, chame resumo_do_historico.")


def _periodo(inicio, fim) -> str:
    return f"{formatar_data(inicio)} a {formatar_data(fim)}"


def texto_do_resumo(r: dict) -> dict:
    """Lotes e períodos entregues, os buracos entre eles e as contagens por tipo e situação."""
    lotes, contagens = r.get("lotes") or [], r.get("contagens") or []
    if not lotes:
        return _resposta("Nenhum lote do histórico foi entregue ainda.")
    linhas = []
    for fonte in sorted({lote["fonte"] for lote in lotes}):
        meus = [lote for lote in lotes if lote["fonte"] == fonte]
        periodos = [(lote["periodo_inicio"], lote["periodo_fim"]) for lote in meus]
        buracos = lacunas(periodos)
        linhas.append(f"{_NOME_DA_FONTE.get(fonte, fonte)}: {len(meus)} lote(s), {sum(lote['registros'] for lote in meus)} registro(s) recebido(s).")
        linhas.append("  Períodos entregues: " + "; ".join(_periodo(a, b) for a, b in periodos_cobertos(periodos)) + ".")
        linhas.append("  BURACOS (nenhum lote cobriu): " + "; ".join(_periodo(a, b) for a, b in buracos) + "." if buracos
                      else "  Sem buracos entre o primeiro e o último dia entregues.")
        por_tipo: dict[str, list[str]] = {}
        for c in sorted((c for c in contagens if c["fonte"] == fonte), key=lambda c: (c["tipo"], _ORDEM_DAS_SITUACOES.index(c["situacao"])
                                                                                       if c["situacao"] in _ORDEM_DAS_SITUACOES else 9)):
            por_tipo.setdefault(c["tipo"], []).append(f"{c['qtd']} {_ROTULO_DA_SITUACAO.get(c['situacao'], c['situacao'])}")
        linhas += [f"  {tipo}: " + "; ".join(partes) for tipo, partes in por_tipo.items()]
    return _resposta("\n".join(linhas))


def texto_do_a_conferir(r: dict) -> dict:
    """Uma página da lista a conferir, com o total e o aviso de que há mais páginas (a lista antiga cortava em 50 sem avisar)."""
    linhas, total = r.get("linhas") or [], int(r.get("total") or 0)
    if not linhas:
        return _resposta("Nada a conferir: nenhum registro nessa seleção." if not total else f"A página {r.get('pagina')} está vazia (o total é {total}).")
    itens = [f"- [{_ROTULO_DA_SITUACAO.get(x['situacao'], x['situacao'])}] {formatar_data(x['data']) if x.get('data') else 'sem data'} | {x['resumo']}"
             + (f" | {x['detalhe']}" if x.get("detalhe") else "") for x in linhas]
    pagina, por_pagina = int(r.get("pagina") or 1), int(r.get("por_pagina") or len(linhas))
    primeiro = (pagina - 1) * por_pagina + 1
    ultimo = primeiro + len(linhas) - 1
    mais = f"\nHÁ MAIS {total - ultimo} registro(s): chame de novo com pagina={pagina + 1}." if ultimo < total else ""
    return _resposta(f"Mostrando {primeiro} a {ultimo} de {total}:\n" + "\n".join(itens) + mais
                     + "\nNada foi aplicado no sistema: o dono decide o que entra.")


class ServicoConector:
    """Executa as ferramentas do chat. Mantém o login do usuário de serviço e o renova antes de vencer."""

    def __init__(self, email: str, senha: str, autenticacao=None, relogio=time, hoje=hoje_br):
        self._email, self._senha = email, senha
        self._autenticacao = autenticacao or ServicoAutenticacao()
        self._relogio, self._hoje = relogio, hoje
        self._trava = Lock()
        self._expira_em = 0.0
        self._cliente = None

    def _cliente_do_banco(self):
        with self._trava:
            if self._cliente is None or self._expira_em - self._relogio() <= _MARGEM_RENOVAR_SEGUNDOS:
                tokens = self._autenticacao.entrar(self._email, self._senha)
                self._cliente = db.criar_cliente_autenticado(tokens.access_token)
                self._expira_em = tokens.expira_em
            return self._cliente

    # ---- Revogação de token por pessoa (etapa 2, lacuna 2): implementa PersistenciaDeSelos para o Conector ----

    def selar_token(self, jti: str, usuario_id: str, tipo: str, expira_em: float) -> None:
        with db.usar_cliente(self._cliente_do_banco()):
            repositorio.selar_token(jti, usuario_id, tipo, datetime.fromtimestamp(expira_em, tz=timezone.utc).isoformat())

    def selo_valido(self, jti: str) -> bool:
        with db.usar_cliente(self._cliente_do_banco()):
            return repositorio.selo_valido(jti)

    def consumir_token(self, jti: str) -> bool:
        with db.usar_cliente(self._cliente_do_banco()):
            return repositorio.consumir_token(jti)

    def executar(self, nome: str, argumentos: dict, solicitado_por: str | None = None) -> dict:
        """{"texto", "erro"}. Nunca levanta: o que der errado vira uma resposta que o chat consegue entender.

        `solicitado_por` é o `sub` do token (quem autorizou o Claude), repassado só pelo servidor (nunca vem dos
        argumentos da ferramenta); fica registrado em `pendencias_lancamento.solicitado_por` nas gravações diretas."""
        try:
            with db.usar_cliente(self._cliente_do_banco()):
                resposta = self._despachar(nome, argumentos, solicitado_por)
            log.info("Conector: ferramenta %s %s", nome, "com erro" if resposta["erro"] else "ok")
            return resposta
        except ValueError as erro:  # validação dos argumentos, em português
            return _resposta(str(erro), erro=True)
        except APIError as erro:
            if erro.code == _CODIGO_REGRA_DE_NEGOCIO:
                return _resposta(erro.message, erro=True)
            log.exception("Conector: falha do banco na ferramenta %s", nome)
            return _resposta(MENSAGEM_FALHA, erro=True)
        except CredenciaisInvalidas:
            log.error("Conector: o Supabase recusou o usuário de serviço (SERVICO_CONECTOR_EMAIL/SENHA).")
            return _resposta("O conector não conseguiu entrar no banco de dados. Avise o responsável pelo sistema.", erro=True)
        except Exception:
            log.exception("Conector: erro inesperado na ferramenta %s", nome)
            return _resposta(MENSAGEM_FALHA, erro=True)

    def _despachar(self, nome: str, a: dict, solicitado_por: str | None = None) -> dict:
        if nome == "consultar_cobrancas_abertas":
            return texto_das_cobrancas(repositorio.cobrancas_abertas(a["busca"]))
        if nome == "buscar_veiculos":
            return texto_dos_veiculos(repositorio.veiculos(a["busca"]))
        if nome == "buscar_clientes":
            return texto_dos_clientes(repositorio.clientes(a["busca"]))
        if nome == "listar_atrasados":
            return texto_dos_atrasados(repositorio.atrasados(a.get("busca") or None, _inteiro(a.get("limite"), 30)))
        if nome == "entregar_lote_historico":
            return texto_do_lote(repositorio.entregar_lote_historico(normalizar_lote(a, self._hoje())))
        if nome == "resumo_do_historico":
            return texto_do_resumo(repositorio.resumo_historico(a.get("fonte") or None))
        if nome == "listar_historico_a_conferir":
            return texto_do_a_conferir(repositorio.historico_a_conferir(a.get("fonte") or None, a.get("situacao") or None, _inteiro(a.get("limite"), 30),
                                                                         _inteiro(a.get("pagina"), 1), a.get("tipo") or None))
        if nome == "listar_ultimos_lancamentos":
            return texto_dos_lancamentos(repositorio.ultimos_lancamentos(_inteiro(a.get("limite"), 10)))
        if nome == "registrar_pagamento":
            return self._gravar(repositorio.registrar_pagamento, "pagamento", "chat_financeiro", normalizar_pagamento(a, self._hoje()), a,
                                 solicitado_por)
        if nome == "registrar_despesa":
            return self._gravar(repositorio.registrar_despesa, "despesa", "chat_financeiro", normalizar_despesa(a, self._hoje()), a,
                                 solicitado_por)
        if nome == "cadastrar_cliente":
            return self._gravar(repositorio.cadastrar_cliente, "cliente", "chat_contratos", normalizar_cliente(a), a, solicitado_por)
        if nome == "cadastrar_veiculo":
            return self._gravar(repositorio.cadastrar_veiculo, "veiculo", "chat_contratos", normalizar_veiculo(a), a, solicitado_por)
        if nome == "cadastrar_contrato":
            return self._gravar(repositorio.cadastrar_contrato, "contrato", "chat_contratos", normalizar_contrato(a, self._hoje()), a,
                                 solicitado_por)
        raise ValueError("Ferramenta desconhecida.")

    @staticmethod
    def _gravar(rpc, tipo: str, origem: str, dados: dict, argumentos: dict, solicitado_por: str | None = None) -> dict:
        """Sem `chave_operacao` do chat, a chave sai dos dados: a mesma proposta repetida não grava duas vezes."""
        chave = str(argumentos.get("chave_operacao") or "").strip() or chave_operacao_padrao(tipo, origem, dados)
        payload = {"origem": origem, "chave_operacao": chave, "trecho_origem": argumentos.get("trecho_origem"), "dados": dados,
                   "solicitado_por": solicitado_por}
        return texto_da_gravacao(rpc(payload))


def servico_do_ambiente() -> "ServicoConector | None":
    """O serviço ligado ao banco, ou None se faltar o usuário de serviço (aí só o `ping` funciona)."""
    from src.config import get_servico_conector

    try:
        email, senha = get_servico_conector()
    except RuntimeError:
        log.warning("Conector sem usuário de serviço: só o ping responde.")
        return None
    return ServicoConector(email, senha)


# ---- Revogação de token por pessoa (etapa 2, lacuna 2): chamadas da tela do dono em Configurações, pela sessão dele
#      mesmo (não pelo usuário de serviço) ----

def autorizacoes() -> list[dict]:
    """Quem tem o conector autorizado hoje (nome e validade do token de renovação), para a tela de Configurações."""
    return repositorio.autorizacoes()


def revogar(usuario_id: str) -> None:
    """Revoga de uma vez todos os selos (código, acesso, renovação) ainda válidos daquele administrador."""
    repositorio.revogar(usuario_id)
