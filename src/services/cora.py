"""Cliente da API do Cora (Integração Direta, mTLS): consulta do extrato da conta, para a verificação de Pix
recebido (seção 25 do plano). Só fala HTTP; a interpretação do extrato fica em `src/domain/extrato_cora.py`.

As URLs de token e de extrato ainda não estão confirmadas com o suporte do Cora (seção 25.3/25.6 do plano: a
combinação de host `matls-clients` com o caminho `/bank-statement/statement` não aparece documentada junto) —
por isso vêm inteiras de configuração (`CORA_URL_TOKEN`, `CORA_URL_EXTRATO`), sem nenhum caminho fixo aqui.

Os erros dizem se vale tentar de novo: `CoraIndisponivel` (rede, 5xx, 429) volta para a próxima rodada;
`CoraConfiguracaoInvalida` (certificado, chave ou client_id recusados) deve parar a rodada inteira;
`CoraRecusou` é problema dos parâmetros desta consulta (datas, paginação).
"""

from datetime import date, datetime, timedelta, timezone

import httpx


class ErroCora(Exception):
    pass


class CoraIndisponivel(ErroCora):
    """Rede, 5xx ou «vá mais devagar» (429): tentar de novo na próxima rodada."""


class CoraConfiguracaoInvalida(ErroCora):
    """Certificado, chave ou client_id recusados: a rodada inteira deve parar."""


class CoraRecusou(ErroCora):
    """O Cora recusou os parâmetros desta consulta (datas, paginação)."""


class ClienteCora:
    def __init__(self, url_token: str, url_extrato: str, client_id: str, *,
                 certificado: str | None = None, chave: str | None = None, transporte=None, timeout: float = 30.0):
        self._url_token = url_token
        self._url_extrato = url_extrato
        self._client_id = client_id
        cert = (certificado, chave) if certificado and chave else None
        self._http = httpx.Client(cert=cert, timeout=timeout, transport=transporte)
        self._token: str | None = None
        self._token_expira_em: datetime | None = None

    def fechar(self) -> None:
        self._http.close()

    # ------------------------------------------------------------------ token --

    def _token_valido(self) -> bool:
        return bool(self._token) and self._token_expira_em is not None and datetime.now(timezone.utc) < self._token_expira_em

    def _obter_token(self) -> None:
        try:
            resposta = self._http.post(
                self._url_token,
                data={"grant_type": "client_credentials", "client_id": self._client_id},
                headers={"Content-Type": "application/x-www-form-urlencoded"},
            )
        except httpx.RequestError as erro:
            raise CoraIndisponivel(f"Sem resposta do Cora ao pedir o token ({type(erro).__name__}).") from erro
        if resposta.status_code in (401, 403):
            raise CoraConfiguracaoInvalida("O Cora recusou o certificado/client_id ao pedir o token.")
        if resposta.status_code >= 500:
            raise CoraIndisponivel(f"O Cora respondeu {resposta.status_code} ao pedir o token.")
        if resposta.status_code >= 400:
            raise CoraConfiguracaoInvalida(f"O Cora recusou o pedido de token ({resposta.status_code}).")
        try:
            dados = resposta.json()
        except ValueError as erro:
            raise CoraIndisponivel("Resposta de token do Cora fora do formato esperado.") from erro
        self._token = dados.get("access_token") or dados.get("token")
        if not self._token:
            raise CoraConfiguracaoInvalida("Resposta de token do Cora sem access_token.")
        expira_em = int(dados.get("expires_in") or 0)
        self._token_expira_em = datetime.now(timezone.utc) + timedelta(seconds=max(expira_em - 60, 0))

    # ------------------------------------------------------------------ http --

    def _chamar(self, metodo: str, url: str, *, tentar_novo_token: bool = True, **kwargs):
        if not self._token_valido():
            self._obter_token()
        headers = dict(kwargs.pop("headers", None) or {})
        headers["Authorization"] = f"Bearer {self._token}"
        try:
            resposta = self._http.request(metodo, url, headers=headers, **kwargs)
        except httpx.RequestError as erro:
            raise CoraIndisponivel(f"Sem resposta do Cora ({type(erro).__name__}).") from erro
        if resposta.status_code in (401, 403) and tentar_novo_token:
            self._token = None
            self._token_expira_em = None
            return self._chamar(metodo, url, tentar_novo_token=False, **kwargs)
        if resposta.status_code in (401, 403):
            raise CoraConfiguracaoInvalida("O Cora recusou o token ao consultar o extrato.")
        if resposta.status_code == 429:
            raise CoraIndisponivel("O Cora pediu para ir mais devagar (429).")
        if resposta.status_code >= 500:
            raise CoraIndisponivel(f"O Cora respondeu {resposta.status_code}.")
        if resposta.status_code >= 400:
            raise CoraRecusou(f"O Cora recusou a consulta ({resposta.status_code}).")
        try:
            return resposta.json()
        except ValueError as erro:
            raise CoraIndisponivel("Resposta do Cora fora do formato esperado.") from erro

    # ----------------------------------------------------------------- ações --

    def consultar_extrato(self, inicio: date, fim: date, *, pagina: int = 1, por_pagina: int = 500) -> dict:
        """Uma página do extrato (`entries`, conferir `src/domain/extrato_cora.py`), entre `inicio` e `fim`
        (inclusive), só entradas (`type=CREDIT`)."""
        params = {
            "start": inicio.isoformat(), "end": fim.isoformat(),
            "type": "CREDIT", "page": pagina, "perPage": por_pagina, "aggr": "false",
        }
        return self._chamar("GET", self._url_extrato, params=params)
