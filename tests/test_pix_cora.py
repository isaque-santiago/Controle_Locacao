"""Testes de src/domain/pix_cora.py (casamento do pagador do Pix e baixa automática pelo Cora)."""

from datetime import date
from decimal import Decimal

from src.domain.pix_cora import Alocacao, alocar_pagamento, casar_cliente, processar_pix_cora

CLIENTE_A = {"id": "a1", "cpf": "111.222.333-44", "nome": "Isaque Santiago Costa"}
CLIENTE_B = {"id": "b2", "cpf": "222.333.444-55", "nome": "Maria Oliveira"}
CLIENTES = [CLIENTE_A, CLIENTE_B]


class TestCasarCliente:
    def test_cpf_e_nome_batem(self):
        assert casar_cliente("11122233344", "Isaque Santiago Costa", CLIENTES) == CLIENTE_A

    def test_cpf_bate_nome_abreviado_bate(self):
        # pagador pode mandar um nome mais curto; o cliente tem o nome completo
        assert casar_cliente("111.222.333-44", "Isaque Santiago", CLIENTES) == CLIENTE_A

    def test_cpf_sem_cliente_correspondente(self):
        # CPF de outro negócio do Alisson (ex.: cell-pag): não há cliente com esse CPF aqui
        assert casar_cliente("99988877766", "Alguém", CLIENTES) is None

    def test_cpf_bate_mas_nome_nao_bate(self):
        assert casar_cliente("11122233344", "Fulano de Tal", CLIENTES) is None

    def test_sem_cpf(self):
        assert casar_cliente("", "Isaque Santiago Costa", CLIENTES) is None

    def test_nome_com_acentos_e_caixa_diferentes(self):
        assert casar_cliente("222.333.444-55", "MARIA OLIVEIRA", CLIENTES) == CLIENTE_B


class TestAlocarPagamento:
    def test_valor_exato_de_uma_cobranca(self):
        cobrancas = [{"id": "c1", "saldo": Decimal("300.00"), "vencimento": date(2026, 12, 1)}]
        r = alocar_pagamento(Decimal("300.00"), cobrancas)
        assert r.alocacoes == [Alocacao("c1", Decimal("300.00"))]
        assert r.valor_ignorado == Decimal("0.00")

    def test_parcial_na_cobranca_mais_antiga(self):
        cobrancas = [
            {"id": "c1", "saldo": Decimal("300.00"), "vencimento": date(2026, 12, 1)},
            {"id": "c2", "saldo": Decimal("300.00"), "vencimento": date(2027, 1, 1)},
        ]
        r = alocar_pagamento(Decimal("100.00"), cobrancas)
        assert r.alocacoes == [Alocacao("c1", Decimal("100.00"))]
        assert r.valor_ignorado == Decimal("0.00")

    def test_soma_mais_de_uma_parcela_da_mais_antiga_para_a_mais_nova(self):
        cobrancas = [
            {"id": "c2", "saldo": Decimal("300.00"), "vencimento": date(2027, 1, 1)},
            {"id": "c1", "saldo": Decimal("300.00"), "vencimento": date(2026, 12, 1)},
        ]
        r = alocar_pagamento(Decimal("450.00"), cobrancas)
        assert r.alocacoes == [Alocacao("c1", Decimal("300.00")), Alocacao("c2", Decimal("150.00"))]
        assert r.valor_ignorado == Decimal("0.00")

    def test_sobra_alem_de_todas_as_cobrancas_abertas_e_ignorada(self):
        cobrancas = [{"id": "c1", "saldo": Decimal("300.00"), "vencimento": date(2026, 12, 1)}]
        r = alocar_pagamento(Decimal("500.00"), cobrancas)
        assert r.alocacoes == [Alocacao("c1", Decimal("300.00"))]
        assert r.valor_ignorado == Decimal("200.00")

    def test_sem_cobranca_aberta_tudo_e_ignorado(self):
        r = alocar_pagamento(Decimal("300.00"), [])
        assert r.alocacoes == []
        assert r.valor_ignorado == Decimal("300.00")

    def test_cobranca_com_saldo_zerado_e_ignorada_na_alocacao(self):
        cobrancas = [
            {"id": "c1", "saldo": Decimal("0.00"), "vencimento": date(2026, 12, 1)},
            {"id": "c2", "saldo": Decimal("300.00"), "vencimento": date(2027, 1, 1)},
        ]
        r = alocar_pagamento(Decimal("300.00"), cobrancas)
        assert r.alocacoes == [Alocacao("c2", Decimal("300.00"))]

    def test_valor_zero_ou_negativo_nao_aloca_nada(self):
        cobrancas = [{"id": "c1", "saldo": Decimal("300.00"), "vencimento": date(2026, 12, 1)}]
        assert alocar_pagamento(Decimal("0.00"), cobrancas) == alocar_pagamento(Decimal("-10.00"), cobrancas)


class TestProcessarPixCora:
    def test_cliente_identificado_baixa_a_cobranca(self):
        cobrancas_por_cliente = {"a1": [{"id": "c1", "saldo": Decimal("300.00"), "vencimento": date(2026, 12, 1)}]}
        r = processar_pix_cora("11122233344", "Isaque Santiago Costa", Decimal("300.00"), CLIENTES, cobrancas_por_cliente)
        assert r.cliente_id == "a1"
        assert r.alocacoes == [Alocacao("c1", Decimal("300.00"))]
        assert r.valor_ignorado == Decimal("0.00")

    def test_sem_cliente_identificado_ignora_tudo(self):
        r = processar_pix_cora("99988877766", "Alguém", Decimal("300.00"), CLIENTES, {})
        assert r.cliente_id is None
        assert r.alocacoes == []
        assert r.valor_ignorado == Decimal("300.00")

    def test_cliente_identificado_sem_cobranca_aberta_ignora_tudo(self):
        r = processar_pix_cora("22233344455", "Maria Oliveira", Decimal("150.00"), CLIENTES, {})
        assert r.cliente_id == "b2"
        assert r.alocacoes == []
        assert r.valor_ignorado == Decimal("150.00")
