"""Tokens do conector do claude.ai: cada um é um texto cifrado e assinado (Fernet) com a chave `CONECTOR_CHAVE`, que carrega os
próprios dados e a validade. Sem `usar_persistencia()`, o conector fica como na etapa 1 (viabilidade): nada fica gravado, o
uso único do código e do token de renovação vale só enquanto o processo vive (um deploy esquece os já usados) e não dá para
revogar um token isolado (trocar `CONECTOR_CHAVE` revoga tudo).

Com `usar_persistencia()` (etapa 2, ligada em `src/web/app.py` quando há usuário de serviço configurado), o código, o token
de acesso e o de renovação também viram uma linha em `conector_tokens` (por `jti`, não pelo token em si): `abrir()` passa a
conferir se o selo não foi revogado, e `consumir()` grava o uso no banco em vez de só num dict em memória. O token do cliente
OAuth (`selar("cli", ...)`) nunca carrega `sub` (não é de uma pessoa específica) e por isso nunca é persistido."""

import json
import logging
import os
import secrets
from threading import Lock
from time import time
from typing import Callable, Protocol

from cryptography.fernet import Fernet, InvalidToken

logger = logging.getLogger(__name__)

VARIAVEL_CHAVE = "CONECTOR_CHAVE"
VARIAVEL_URL = "CONECTOR_URL_BASE"
VARIAVEL_LOOPBACK = "CONECTOR_PERMITE_LOOPBACK"

VALIDADE_CLIENTE = 10 * 365 * 86400
VALIDADE_CODIGO = 120
VALIDADE_ACESSO = 3600
VALIDADE_RENOVACAO = 90 * 86400

# Só estes três tipos carregam "sub" (quem autorizou) e por isso são gravados em conector_tokens; "cli" (registro do
# cliente OAuth) nunca é de uma pessoa específica.
_TIPOS_PERSISTIDOS = {"cod": "codigo", "acc": "acesso", "ref": "renovacao"}


class PersistenciaDeSelos(Protocol):
    """O que `Conector` precisa para a revogação por pessoa (implementado por `ServicoConector`, via RPC)."""

    def selar_token(self, jti: str, usuario_id: str, tipo: str, expira_em: float) -> None: ...
    def selo_valido(self, jti: str) -> bool: ...
    def consumir_token(self, jti: str) -> bool: ...


class Conector:
    """Configuração e selos do conector. Sem `chave`, o conector fica desligado (todas as rotas respondem 404)."""

    def __init__(self, chave: str | None, relogio: Callable[[], float] = time, url_base: str | None = None, permitir_loopback: bool = False):
        self._relogio = relogio
        self._fernet = None
        if chave:
            try:
                self._fernet = Fernet(chave.encode() if isinstance(chave, str) else chave)
            except ValueError:
                logger.error("%s inválida: precisa ser uma chave Fernet (32 bytes em base64). Conector desligado.", VARIAVEL_CHAVE)
        self.url_base = (url_base or "").rstrip("/")
        self.permitir_loopback = permitir_loopback
        self._usados: dict[str, float] = {}
        self._trava = Lock()
        self._persistencia: PersistenciaDeSelos | None = None

    @property
    def ativo(self) -> bool:
        return self._fernet is not None

    def agora(self) -> float:
        return self._relogio()

    def usar_persistencia(self, persistencia: PersistenciaDeSelos) -> None:
        """Liga a revogação por pessoa (etapa 2); sem chamar isto, o conector segue sem estado (etapa 1)."""
        self._persistencia = persistencia

    def selar(self, tipo: str, dados: dict, validade: float) -> str:
        carga = {**dados, "t": tipo, "e": self._relogio() + validade, "j": secrets.token_urlsafe(12)}
        selo = self._fernet.encrypt_at_time(json.dumps(carga).encode(), int(self._relogio())).decode()
        tipo_db = _TIPOS_PERSISTIDOS.get(tipo)
        if self._persistencia is not None and tipo_db and dados.get("sub"):
            self._persistencia.selar_token(carga["j"], dados["sub"], tipo_db, carga["e"])
        return selo

    def abrir(self, tipo: str, valor: str | None) -> dict | None:
        """Dados do selo do `tipo` pedido, ou None (ausente, adulterado, de outra chave, de outro tipo, vencido ou revogado)."""
        if not self.ativo or not valor or len(valor) > 4096:
            return None
        try:
            carga = json.loads(self._fernet.decrypt_at_time(valor.encode(), 10**10, int(self._relogio())))
        except (InvalidToken, ValueError, UnicodeError):
            return None
        if not isinstance(carga, dict) or carga.get("t") != tipo or not isinstance(carga.get("e"), (int, float)):
            return None
        if carga["e"] <= self._relogio():
            return None
        if self._persistencia is not None and tipo in _TIPOS_PERSISTIDOS and not self._persistencia.selo_valido(carga["j"]):
            return None
        return carga

    def consumir(self, carga: dict) -> bool:
        """Marca o selo como usado; False se já tinha sido (código ou token de renovação não valem duas vezes)."""
        if self._persistencia is not None and carga.get("t") in _TIPOS_PERSISTIDOS:
            return self._persistencia.consumir_token(carga["j"])
        agora = self._relogio()
        with self._trava:
            self._usados = {j: e for j, e in self._usados.items() if e > agora}
            if carga["j"] in self._usados:
                return False
            self._usados[carga["j"]] = carga["e"]
            return True


def conector_do_ambiente(relogio: Callable[[], float] = time) -> Conector:
    return Conector(
        os.getenv(VARIAVEL_CHAVE) or None,
        relogio,
        os.getenv(VARIAVEL_URL) or None,
        os.getenv(VARIAVEL_LOOPBACK, "").lower() in ("1", "true", "sim"),
    )
