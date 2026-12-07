"""Conteúdo da tela de Ajuda: uma categoria por tela do sistema, em linguagem simples para o dono.

As categorias reaproveitam rótulo, ícone e caminho do menu (`navegacao.TODOS`); aqui entra só o texto de
cada uma. "Atalhos de teclado" é a exceção: não é uma tela, e sim a lista de atalhos que antes vivia num
diálogo em `layout_painel.html` (o `?` e o botão do menu da conta agora abrem esta página).
"""

from dataclasses import dataclass

from src.web import navegacao


@dataclass(frozen=True)
class SecaoAjuda:
    titulo: str
    paragrafos: tuple[str, ...] = ()
    itens: tuple[str, ...] = ()


@dataclass(frozen=True)
class CategoriaAjuda:
    chave: str
    rotulo: str
    icone: str
    caminho: str | None
    resumo: str
    secoes: tuple[SecaoAjuda, ...]


_CHAVE_ATALHOS = "atalhos"

# chave -> (resumo, seções). A chave é a mesma de `navegacao.ItemNavegacao.chave`.
_CONTEUDO: dict[str, tuple[str, tuple[SecaoAjuda, ...]]] = {
    "dashboard": (
        "Visão geral do dia: quanto entrou e saiu no mês, e os avisos que precisam de atenção agora.",
        (
            SecaoAjuda("O que aparece nesta tela?", paragrafos=(
                "Um resumo do mês (entradas, saídas e saldo, comparado ao mês anterior) e os avisos mais urgentes: cobranças atrasadas, documentos vencendo e manutenções pendentes.",
            )),
            SecaoAjuda("O que fazer aqui?", itens=(
                "Trocar o mês para ver o histórico de entradas e saídas.",
                "Clicar num aviso para ir direto resolver (cobrar, renovar documento, agendar manutenção).",
            )),
        ),
    ),
    "contratos": (
        "A lista de locações, ativas e encerradas, com o veículo e o cliente de cada uma.",
        (
            SecaoAjuda("O que aparece nesta tela?", paragrafos=(
                "Todos os contratos, com situação (ativo, encerrado), cliente, veículo e valor combinado. Dá para filtrar por situação e buscar por cliente ou placa.",
            )),
            SecaoAjuda("O que fazer com cada contrato?", itens=(
                "Abrir a ficha para ver parcelas, pagamentos, caução e histórico.",
                "Criar um novo contrato (botão \"Novo contrato\", também no atalho do topo).",
                "Encerrar o contrato quando o cliente devolver o veículo.",
            )),
        ),
    ),
    "cobrancas": (
        "As parcelas em aberto, atrasadas e já pagas, para cobrar o cliente certo na hora certa.",
        (
            SecaoAjuda("O que aparece nesta tela?", paragrafos=(
                "As cobranças organizadas por situação: a cobrar hoje, atrasadas e as próximas. Cada linha é uma parcela de um contrato, com o cliente, o valor e o vencimento.",
            )),
            SecaoAjuda("O que fazer com cada cobrança?", itens=(
                "Registrar o pagamento quando o cliente pagar (dinheiro, Pix ou outro meio).",
                "Enviar uma mensagem de cobrança pelo WhatsApp, sem sair da tela.",
                "Cancelar uma cobrança lançada errada.",
            )),
        ),
    ),
    "mensagens": (
        "As mensagens de WhatsApp trocadas com os clientes, cobrança e avisos inclusive.",
        (
            SecaoAjuda("O que aparece nesta tela?", paragrafos=(
                "O histórico de mensagens enviadas e recebidas de cada cliente, incluindo os lembretes automáticos de cobrança.",
            )),
        ),
    ),
    "pix_cora": (
        "A conferência dos Pix recebidos na conta do Cora, para bater com as cobranças em aberto.",
        (
            SecaoAjuda("O que aparece nesta tela?", paragrafos=(
                "Os Pix recebidos pelo Cora e, quando reconhecido, a cobrança a que cada um corresponde.",
            )),
            SecaoAjuda("O que fazer aqui?", itens=(
                "Conferir um Pix que não baixou sozinho a cobrança e confirmar o pagamento.",
            )),
        ),
    ),
    "motos": (
        "O cadastro da frota: cada veículo, sua situação (alugado, disponível, em manutenção) e seus dados.",
        (
            SecaoAjuda("O que aparece nesta tela?", paragrafos=(
                "A lista de veículos com placa, modelo e situação atual. A ficha de cada um traz contrato ativo, manutenções, documentos e vistorias.",
            )),
            SecaoAjuda("O que fazer com cada veículo?", itens=(
                "Cadastrar um veículo novo.",
                "Abrir a ficha para ver o histórico completo (contratos, manutenções, documentos, vistorias).",
            )),
        ),
    ),
    "clientes": (
        "O cadastro dos locatários: dados pessoais, CNH e o histórico de locações de cada um.",
        (
            SecaoAjuda("O que aparece nesta tela?", paragrafos=(
                "A lista de clientes com nome, CPF (mascarado) e telefone. A ficha de cada um traz contratos, cobranças e mensagens trocadas.",
            )),
            SecaoAjuda("O que fazer com cada cliente?", itens=(
                "Cadastrar um cliente novo, com CNH e documentos.",
                "Abrir a ficha para ver contratos e cobranças, ou falar direto pelo WhatsApp.",
            )),
        ),
    ),
    "manutencao": (
        "O controle de manutenções da frota: o que já foi feito e o que está agendado.",
        (
            SecaoAjuda("O que aparece nesta tela?", paragrafos=(
                "As manutenções por veículo, com data, serviço feito e custo.",
            )),
            SecaoAjuda("O que fazer aqui?", itens=(
                "Registrar uma manutenção feita, com o custo (vira uma saída no financeiro).",
                "Agendar uma manutenção futura.",
            )),
        ),
    ),
    "documentos": (
        "O controle de documentos dos veículos (IPVA, licenciamento, seguro) e seus vencimentos.",
        (
            SecaoAjuda("O que aparece nesta tela?", paragrafos=(
                "Cada documento por veículo, com a validade e um aviso quando estiver perto de vencer ou já vencido.",
            )),
            SecaoAjuda("O que fazer aqui?", itens=(
                "Registrar a renovação de um documento (nova validade e, se quiser, o comprovante).",
            )),
        ),
    ),
    "vistorias": (
        "O registro de vistorias do veículo (entrega e devolução), com fotos do estado em que ele está.",
        (
            SecaoAjuda("O que aparece nesta tela?", paragrafos=(
                "As vistorias feitas, com data, veículo, cliente e as fotos tiradas em cada uma.",
            )),
            SecaoAjuda("O que fazer aqui?", itens=(
                "Registrar uma vistoria nova (ex.: ao entregar ou receber o veículo), com fotos.",
            )),
        ),
    ),
    "dividas": (
        "Valores que o cliente ainda deve e que não são uma parcela comum de contrato.",
        (
            SecaoAjuda("O que aparece nesta tela?", paragrafos=(
                "As dívidas em aberto por cliente (ex.: multa, dano no veículo), separadas das cobranças normais do contrato.",
            )),
            SecaoAjuda("O que fazer aqui?", itens=(
                "Lançar uma dívida nova para um cliente.",
                "Registrar o pagamento de uma dívida.",
            )),
        ),
    ),
    "relatorios": (
        "Relatórios para olhar o negócio de mais longe: por período, por cliente ou por veículo.",
        (
            SecaoAjuda("O que aparece nesta tela?", paragrafos=(
                "Totais e listas que ajudam a entender o negócio num período, além do que já aparece no Dashboard do dia a dia.",
            )),
        ),
    ),
    "lancamentos_chat": (
        "Pagamentos e despesas que o dono registra batendo um papo com o assistente (conector do claude.ai), para conferir antes de valerem.",
        (
            SecaoAjuda("O que aparece nesta tela?", paragrafos=(
                "O que foi lançado pelo chat e ainda não foi conferido, e o histórico do que já foi aceito ou desfeito.",
            )),
            SecaoAjuda("O que fazer aqui?", itens=(
                "Conferir um lançamento do chat e confirmar que está certo.",
                "Desfazer um lançamento feito por engano.",
            )),
        ),
    ),
    "configuracoes": (
        "Backup, histórico de conversas do WhatsApp e outros ajustes do sistema.",
        (
            SecaoAjuda("O que aparece nesta tela?", paragrafos=(
                "Backup dos dados, histórico de chats exportados, arquivos sem uso e outras preferências do sistema.",
            )),
        ),
    ),
}

_ATALHOS_FIXOS: tuple[tuple[str, str], ...] = (
    ("Buscar veículo, cliente ou contrato", "Ctrl K"),
    ("Ir para a busca da página (ou abrir a busca global)", "/"),
    ("Novo cadastro da lista aberta", "n"),
    ("Mostrar esta ajuda", "?"),
    ("Fechar janela ou gaveta", "Esc"),
)


def _atalhos() -> CategoriaAjuda:
    itens = tuple(f"{item.rotulo}: g {letra}" for letra, item in navegacao.ATALHOS_IR)
    itens += tuple(f"{rotulo}: {teclas}" for rotulo, teclas in _ATALHOS_FIXOS)
    return CategoriaAjuda(
        chave=_CHAVE_ATALHOS,
        rotulo="Atalhos de teclado",
        icone="info",
        caminho=None,
        resumo="Teclas rápidas para navegar sem tirar a mão do teclado.",
        secoes=(SecaoAjuda("Atalhos disponíveis", itens=itens),),
    )


def listar() -> tuple[CategoriaAjuda, ...]:
    """Todas as categorias de ajuda: uma por tela do menu, mais "Atalhos de teclado" ao final."""
    categorias = [
        CategoriaAjuda(item.chave, item.rotulo, item.icone, item.caminho, *_CONTEUDO.get(item.chave, ("", ())))
        for item in navegacao.TODOS
        if item.chave != "ajuda"
    ]
    categorias.append(_atalhos())
    return tuple(categorias)


def _texto_busca(categoria: CategoriaAjuda) -> str:
    partes = [categoria.rotulo, categoria.resumo]
    for secao in categoria.secoes:
        partes.append(secao.titulo)
        partes.extend(secao.paragrafos)
        partes.extend(secao.itens)
    return " ".join(partes).lower()


def buscar(termo: str) -> tuple[CategoriaAjuda, ...]:
    """Categorias cujo texto contém `termo` (sem diferenciar maiúsculas/minúsculas)."""
    termo = termo.strip().lower()
    if not termo:
        return listar()
    return tuple(c for c in listar() if termo in _texto_busca(c))
