"""Contato com o locatário e promessa de pagamento (seção 26, Fase 3; desenho do cell-pag: `ContatoDeCobranca`).

Regras:
* Só o contato com resultado "prometeu pagar" tem data (`promessa_para`); os demais só registram que houve contato.
* A promessa vale por CONTRATO e só a mais recente de cada contrato conta: uma nova combinação substitui a anterior.
* Ela fica **cumprida** quando entra algum pagamento do contrato em data igual ou posterior à do registro. Não
  depende de ninguém marcar nada, e não precisa ser a parcela exata que foi prometida.
* Sem pagamento: **hoje** (vence hoje), **pendente** (data futura) ou **quebrada** (a data passou).
"""

from datetime import date, datetime

from src.domain.formulario_moto import ErroDeCampos, _texto

TIPOS = {"ligacao": "Ligação", "whatsapp": "WhatsApp", "pessoalmente": "Pessoalmente", "outro": "Outro"}
RESULTADOS = {
    "promessa": "Prometeu pagar",
    "sem_resposta": "Não atendeu / não respondeu",
    "contestou": "Contestou o valor",
    "outro": "Outro",
}
PROMESSA = "promessa"
HOJE, PENDENTE, QUEBRADA, CUMPRIDA = "hoje", "pendente", "quebrada", "cumprida"
NOTA_MAXIMA = 500


def promessas_em_aberto(contatos: list[dict], pagamentos: list[dict], hoje: date) -> dict[str, dict]:
    """`{contrato_id: {"estado", "promessa_para", "registrado_em"}}` da promessa mais recente de cada contrato.

    `contatos`: dicts com `contrato_id`, `resultado`, `promessa_para` (date, quando há) e `registrado_em` (datetime, no fuso local).
    `pagamentos`: dicts com `contrato_id` e `data_pagamento` (date). Promessas cumpridas também aparecem, com o estado "cumprida"."""
    ultimas: dict[str, dict] = {}
    for contato in sorted(contatos, key=lambda c: c["registrado_em"]):
        if contato["resultado"] == PROMESSA and contato.get("promessa_para") is not None:
            ultimas[contato["contrato_id"]] = contato  # a última gravada vence
    resultado = {}
    for contrato_id, contato in ultimas.items():
        data_registro = contato["registrado_em"].date()
        pago = any(
            p["contrato_id"] == contrato_id and p["data_pagamento"] >= data_registro for p in pagamentos
        )
        promessa_para = contato["promessa_para"]
        if pago:
            estado = CUMPRIDA
        elif promessa_para < hoje:
            estado = QUEBRADA
        elif promessa_para == hoje:
            estado = HOJE
        else:
            estado = PENDENTE
        resultado[contrato_id] = {"estado": estado, "promessa_para": promessa_para, "registrado_em": contato["registrado_em"]}
    return resultado


def ler_contato(entrada: dict, hoje: date) -> dict:
    """Valida o formulário do contato. A data da promessa vem do campo de data (AAAA-MM-DD)."""
    erros = {}
    tipo = _texto(entrada, "tipo")
    if tipo not in TIPOS:
        erros["tipo"] = "Escolha como foi o contato."
    resultado = _texto(entrada, "resultado")
    if resultado not in RESULTADOS:
        erros["resultado"] = "Escolha o resultado do contato."
    promessa_para = None
    if resultado == PROMESSA:
        try:
            promessa_para = datetime.strptime(_texto(entrada, "promessa_para"), "%Y-%m-%d").date()
        except ValueError:
            erros["promessa_para"] = "Informe até quando o cliente prometeu pagar."
        else:
            if promessa_para < hoje:
                erros["promessa_para"] = "A data da promessa não pode estar no passado."
    nota = _texto(entrada, "nota")
    if len(nota) > NOTA_MAXIMA:
        erros["nota"] = f"Anotação: use no máximo {NOTA_MAXIMA} caracteres."
    if erros:
        raise ErroDeCampos(erros)
    return {"tipo": tipo, "resultado": resultado, "promessa_para": promessa_para, "nota": nota}
