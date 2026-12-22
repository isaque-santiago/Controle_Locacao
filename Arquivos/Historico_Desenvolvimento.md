# Histórico do desenvolvimento

Diário do projeto: fases, entregas, correções, validações e estado das cargas de dados, cada qual com a situação **na data em que foi escrita**.
É aqui que se registra o que foi feito; o [README](../README.md) apresenta o projeto e a [Referência técnica](Referencia_Tecnica.md) descreve como o sistema funciona hoje.

**Como registrar:** acrescente uma entrada nova na seção [Registro](#registro), no topo, com o título `### dd/mm/aaaa: assunto`. Não reescreva entradas antigas; se algo mudou, registre a mudança numa entrada nova.

> Frases como «ainda sem tela» ou «pendente» valem para a data da entrada. Entradas anteriores à migração (até 06/10/2026) descrevem a
> interface em Streamlit (`app.py`, `pages/`, `src/ui/`, `st.*`, `streamlit-cookies-controller`), removida na Fase 4: esses arquivos não existem mais.
> As entradas anteriores a este arquivo vieram do antigo README e mantêm o texto original, inclusive referências a «seções» que hoje estão na Referência técnica.

## Registro

### 22/12/2026: banco de desenvolvimento atualizado até a migration de 10/12

- Branch `docs/banco-dev-atualizado`, a partir da `main`. Só documentação: não há mudança de código nem migration nova.
- O banco de dev não tinha a coluna `papel` de `administradores` (migration `20261207150000_convites_administrador.sql`).
- As 9 migrations de `20261203120000` a `20261210120000` foram aplicadas no banco de dev pelo SQL Editor, num arquivo único em uma só transação. Todas são reaplicáveis, então as que já estivessem lá não são afetadas.
- Conferido depois, por consulta: existem a coluna `papel` e as tabelas `conector_tokens`, `convites_administrador`, `contatos_cobranca` e `acordos_cobranca`.
- O estado do banco de produção não foi verificado.
- pytest completo na `main` (`-n 10`, Windows, Python 3.12): 3069 passed.
- Pendente: conferir no preview as telas que usam essas migrations (Usuários do sistema, contatos e acordos de cobrança).

### 10/12/2026: organização da tela de Relatórios

- Branch `ajuste/relatorios-organizacao`, a partir da `main`.
- Exportar (CSV e Excel) virou um menu no cabeçalho. A faixa de filtros fica abaixo das abas: atalhos de período (este mês, últimos 3 meses, este ano), datas e, no custo, a visão por modelo ou veículo, sempre visível.
- A frase de resumo deu lugar a uma faixa de quatro indicadores por aba. No custo, maior e menor; no resultado e no fluxo, o melhor (o menor fica na tabela, já ordenada).
- Nas tabelas, a barra de proporção fica ao lado do valor principal. A explicação de cálculo vira um bloco recolhível, perto dos indicadores.
- O fluxo de caixa ganha um gráfico de colunas (recebido x manutenção e documentos por mês). A tabela continua sendo a fonte dos números.
- Regras novas em `src/domain`: `atalhos_periodo`, `somar` e `colunas_pareadas`, com testes. Testes web atualizados para os indicadores.
- Não há migration nem mudança de regra de cálculo. Só a apresentação mudou.

### 10/12/2026: exportação das listas e "Ver arquivados" no cabeçalho

- Branch `feat/exportar-listas`, a partir da `main`.
- Clientes, Contratos e Veículos ganham exportação em CSV (separador `;`, abre no Excel) e em Excel (xlsx). A exportação usa o mesmo filtro e a mesma ordem da tela, sem paginar, e as colunas são as da tabela.
- "Arquivados" saiu do filtro de Clientes e Veículos e virou o link "Ver arquivados" no cabeçalho.
- Rotas novas: `/clientes/exportar`, `/contratos/exportar`, `/motos/exportar` (parâmetro `formato=csv|xlsx`). Testes em `tests/test_exportacao.py`.
- pytest completo (`-n auto`): 3062 passed.

### 09/12/2026: filtros de Pix Cora e Mensagens acima da linha

- Branch `fix/filtros-acima-da-linha`. Nas telas sem busca, o filtro segmentado voltou para o cabeçalho, ao lado do título, acima da linha divisória. Em Mensagens, o resumo do envio fica logo abaixo do cabeçalho.
### 09/12/2026: sem "Limpar filtros" nas listas

- Branch `ajuste/sem-limpar-filtros`, a partir da `main`.
- Saiu a faixa "Filtro ativo: N de M · Limpar filtros" e o botão "Limpar filtros" da tela vazia, em Clientes, Contratos, Veículos, Documentos e Vistorias. O macro `aviso_filtro` e o estilo foram removidos. A opção "Todas" do filtro já cumpre esse papel.
- pytest completo (`-n auto`): 3054 passed.

### 09/12/2026: filtros segmentados nas listas

- Branch `feat/filtros-segmentados`, a partir da `main`, no modelo do cell-pag: opções lado a lado com a contagem, na mesma linha da busca.
- O macro `filtro_colapsavel` passou a renderizar o segmentado (mesmo nome e assinatura). Clientes, Contratos, Veículos, Documentos e Vistorias têm o filtro na barra da busca; Mensagens e Pix Cora, na barra só com o filtro.
- Ficaram de fora: Manutenção (filtro atrelado às abas) e o seletor de período de Cobranças (cabeçalho).
- Testes de marcação ajustados. pytest completo (`-n auto`): 3054 passed.
- Pendente: conferir visualmente em tema claro e escuro, em celular e desktop. O preview caiu na tela de login por inatividade.

### 09/12/2026: mensagens em colunas

- Branch `ajuste/mensagens-colunas`, a partir da `main`, com a referência da tela do cell-pag: cliente, situação, horário e ações em colunas.
- Em celulares, as colunas se empilham. Estilos em `src/web/estilos/app.css`, e `static/css/app.css` regenerado.
- pytest completo (`-n auto`): 3054 passed.
- Pendente: conferir com mensagens reais (o banco de dev não tem mensagens).

### 09/12/2026: ajuste dos cartões de Mensagens

- Branch `fix/mensagens-cartoes-compactos`, a partir da `main`, a partir da captura da produção (cartão muito largo, avatar "C(" e assuntos repetidos).
- Assuntos repetidos viram contagem (`assuntos_resumidos`, em `src/domain/whatsapp_painel.py`); iniciais ignoram pontuação (`iniciais`, em `src/domain/cobrancas_lista.py`). Ambas com teste.
- Resumo passa a dizer "enviadas de N recentes".
- pytest completo (`-n auto`): 3054 passed.

### 09/12/2026: tela Mensagens no desenho do cell-pag

- Branch `feat/mensagens-como-cell-pag`, a partir da `main`.
- A lista de WhatsApp passa de tabela para cartões, com avatar, horário (HH:MM, horário de Brasília), tentativas, selo da situação, "Ver texto" e ações Reenviar e Cancelar. Um resumo com barra de progresso mostra quantas mensagens foram enviadas.
- A hora é calculada por `hora_e_data` em `src/domain/whatsapp_painel.py`, com teste. Estilos em `src/web/estilos/app.css`, e `static/css/app.css` regenerado.
- Não foi feito o seletor de dia do cell-pag: a tela continua sendo o histórico de mensagens, e o resumo é sobre a lista, não sobre um dia.
- pytest completo (`-n auto`): 3053 passed.

### 09/12/2026: aba Hoje de Cobranças no desenho do cell-pag

- Branch `feat/cobrancas-hoje-como-cell-pag`, a partir da `main`.
- A aba Hoje passa de tabela para cartões por cliente (avatar, nome, placa, vencimento, valor, selos e ações), com o botão Registrar pagamento como principal. Os KPIs passam a ser Para cobrar, Atrasados e Total previsto; o cabeçalho mostra a data por extenso.
- A regra de data por extenso está em `src/domain/cobrancas_lista.py`, com teste; os estilos estão em `src/web/estilos/app.css`, e `static/css/app.css` foi regenerado.
- pytest completo (`-n auto`): 3052 passed.
- Pendente: conferir com cobranças reais de hoje (o banco de dev não tinha nenhuma nesta data) e no desktop.

### 09/12/2026: correção da faixa de dias de Próximas cobranças após troca de aba ou de janela

- Sintoma: ao entrar em Próximas cobranças por outra aba (ou ao trocar a janela de dias), o clique num dia levava à âncora da seção, e só recarregar a página resolvia.
- Causa: o script de `static/js/proximas_cobrancas.js` ligava os botões só na carga inicial, e o HTMX troca o painel depois disso.
- Correção: cliques tratados na página inteira (delegação), faixa lida a cada clique, setas refeitas após cada troca do HTMX.
- Conferido no preview: troca de aba, clique em dia, seta e troca de janela, sem recarregar a página; o endereço não recebe âncora.

### 09/12/2026: Próximas cobranças no desenho do cell-pag

- Branch `feat/cobrancas-proximas-como-cell-pag`, a partir da `main`, a partir da gravação de referência do cell-pag.
- A aba ganha pílulas da janela, três cartões de resumo, faixa horizontal de dias que filtra a lista, cabeçalho por dia com o prazo e avatar de iniciais; a linha ganha o botão Negociar.
- Script novo `static/js/proximas_cobrancas.js`; estilos em `src/web/estilos/app.css` e `static/css/app.css` regenerado com o Tailwind do projeto.
- Regra nova `iniciais` em `src/domain/cobrancas_lista.py`, com teste.
- pytest completo (`-n auto`): 3050 passed.
- Conferido no preview com o banco de dev (filtro por dia e "Todos" funcionam, sem erros no console). Conferência no desktop ainda pendente.
- O filtro de período de Próximas cobranças foi para a linha do título, à direita, e aparece só nessa aba.
- Filtro de período (7, 14 ou 30 dias) de Próximas cobranças passou a usar o filtro recolhível das outras telas ("Período: …").
- Ajuste seguinte: a faixa de dias passou a ser igual à do cell-pag (botões retangulares, dia escolhido em destaque, setas ao lado dele e centralização).

### 09/12/2026: redesenho de Cobranças, Fase 4 (acordo: perdão de encargos ou nova data)

- Branch `feat/cobrancas-acordo`, a partir da `main`. Entrega a etapa 4 (acordo) da seção 26 do `Projeto_Locação.md`.
- Migration `20261210120000_acordo_cobranca.sql`: `cobrancas` ganha `encargos_perdoados` e `vencimento_original`; a tabela `acordos_cobranca` registra cada negociação com o estado anterior, para desfazer; as RPCs `rpc_negociar_cobranca` e `rpc_desfazer_acordo_cobranca` fazem a gravação; a view `vw_cobrancas` expõe as duas colunas novas.
- Regras em `src/domain/acordo_cobranca.py` (perdão abatido do encargo, sem passar do encargo de hoje; nova data depois da atual; desfazer só sem pagamento e sem acordo mais novo), com testes em `tests/test_acordo_cobranca.py`. O cálculo de encargos passa a abater o perdão, então tela, pagamento e mensagens veem o valor combinado.
- Telas: botão Negociar e Desfazer acordo nas abas Hoje e Atrasadas; selo do acordo ativo. Testes em `tests/web/test_cobrancas_acordo_web.py`.
- pytest completo (`-n auto`): 3049 passed.
- **Pendente antes de testar no preview e antes do merge:** aplicar a migration `20261210120000_acordo_cobranca.sql` no banco de dev e, depois, no de produção.
- Limite conhecido: o teto do perdão é conferido pelo app (com o encargo de hoje), não pelo banco, porque o encargo é calculado no app (`src/domain/encargos.py`).

### 09/12/2026: redesenho de Cobranças, Fase 3 (contato de cobrança e promessas de pagamento)

- Branch `feat/cobrancas-contatos-promessas`, a partir da `main`. Entrega a etapa 3 (contato e promessas) da seção 26 do `Projeto_Locação.md`; a ordem confirmada com o dono ficou: 3 = contato e promessas, 4 = acordo (a seção 26 foi ajustada para isso).
- Migration `20261209120000_contatos_cobranca.sql`: tabela `contatos_cobranca` (por contrato; leitura só do dono) e a RPC `rpc_registrar_contato_cobranca`, única forma de gravar.
- Regras em `src/domain/contatos_cobranca.py` (promessa mais recente por contrato, estados hoje, pendente, quebrada e cumprida, validação do formulário), com testes em `tests/test_contatos_cobranca.py`.
- Telas: botão Contato nas abas Hoje e Atrasadas (diálogo e página), selo da promessa na linha. Testes em `tests/web/test_cobrancas_contato_web.py`.
- pytest completo (`-n auto`): 3032 passed.
- **Pendente antes de testar no preview:** aplicar a migration `20261209120000_contatos_cobranca.sql` no banco de dev. Sem ela, a tela de Cobranças falha ao ler a tabela `contatos_cobranca`.
- Pendente: conferência visual e aplicação em produção só depois do PR.

### 09/12/2026: redesenho de Cobranças, Fase 2 (Próximas cobranças agrupada por dia)

- Branch `feat/cobrancas-proximas-agrupadas`, a partir da `main` (com a Fase 1 já mesclada, PR 285). Entrega a etapa 2 da seção 26 do `Projeto_Locação.md`, sem migration.
- A antiga aba Próximos 7 dias virou **Próximas cobranças**, com seletor de janela de 7, 14 ou 30 dias. Cada dia vem com cabeçalho e total, e uma faixa de dias leva ao grupo. A aba não pagina.
- Regras em `src/domain/cobrancas_lista.py` (janela, filtro da janela, agrupamento por dia), com testes em `tests/test_cobrancas_lista.py`; telas em `tests/web/test_cobrancas_web.py`.
- pytest completo (`-n auto`): 3013 passed.
- Pendente: conferência visual no preview antes do PR.

### 09/12/2026: redesenho de Cobranças, Fase 1 (resumo e contato direto em Hoje e Atrasadas)

- Branch `feat/cobrancas-visual-hoje-atrasadas`, a partir da `main`. Entrega a etapa 1 da seção 26 do `Projeto_Locação.md`, sem migration.
- Atrasadas ganhou três cartões no topo (cobranças em atraso, valor original com encargos, total a receber); Hoje, dois (para cobrar hoje, total previsto).
- Hoje e Atrasadas ganharam os botões Ligar e WhatsApp por cobrança (com o número normalizado do cadastro) e o selo de dias em atraso.
- Testes: regras de resumo e de contato em `tests/test_cobrancas_lista.py`; telas em `tests/web/test_cobrancas_web.py`. pytest completo (`-n auto`): 3009 passed.
- Ainda não conferido visualmente no preview (sem login na aba do navegador nesta sessão); conferir antes de abrir o PR.

### 09/12/2026: correção — conector do chat quebrado em produção (jti não era uuid)

Conectar o chat do claude.ai a `lamotos.duckdns.org` (produção) dava erro 500, tanto no login quanto na renovação
automática do token. O log do Coolify apontou `invalid input syntax for type uuid: "SLMryiuAl8vlYZ5L"` em
`rpc_conector_selo_valido`. Causa: a migration `20261207120000_conector_revogacao_token.sql` (lacuna 2, revogação
de token por pessoa) criou `conector_tokens.jti` como `uuid`, mas o `jti` que `Conector.selar()` gera
(`src/web/selos_conector.py`) vinha de `secrets.token_urlsafe(12)` — não é um UUID. Toda gravação (`selar_token`)
e consulta (`selo_valido`, `consumir_token`) falhava nesse descompasso de tipo desde que a persistência entrou no
ar; a tabela `conector_tokens` nunca chegou a ter uma linha gravada com sucesso, então não havia dado a migrar.
O roteiro SQL de verificação da época (`verificar_conector_revogacao_token.sql`) não pegou o problema porque
testava as RPCs direto com `gen_random_uuid()`, nunca com o formato real gerado pelo Python; os testes também não
pegaram, porque a fake de persistência dos testes é um dict em memória, sem tipo de coluna.

Correção: `jti` passa a ser `uuid.uuid4()` (não precisou de migration — schema e RPCs já esperavam uuid).
Acrescentado teste que confere o formato do jti gravado, para não repetir essa lacuna. `pytest` verde nos
arquivos do conector.

### 09/12/2026: gráfico da Caixa do mês alinhado à direita

Pedido do dono: o sparkline dos últimos 6 meses do card "Caixa do mês" (aba Hoje) ficava colado à esquerda, deixando o lado direito
do card vazio. Corrigido em `src/web/estilos/app.css`: a região que contém o sparkline (`.kpi-visual:has(> .spark)`) passa a ser um flex
alinhado à direita. Só esse card é afetado; a barra de Frota e a de Em atraso continuam ocupando a largura toda. Testado no preview
(desktop e celular 375px): o gráfico fica à direita nos dois tamanhos. `pytest -n auto` verde (3000 de 3000).

### 09/12/2026: gráfico da Caixa do mês no centro vertical do lado direito

Pedido do dono: o sparkline do card "Caixa do mês" deve ficar centralizado no espaço vazio à direita, e não no centro do card (uma
primeira tentativa centralizou horizontalmente e foi refeita a pedido). Em `src/web/estilos/app.css`, quando o card é largo (container
query de 260px no `.kpi`), o gráfico fica em posição absoluta, com `top: 50%` e `translateY(-50%)`, à direita. Em cards estreitos
(celular), volta para o fluxo normal, abaixo do texto. Testado no preview: o centro vertical do gráfico coincide com o centro do card;
no celular não há sobreposição. `pytest -n auto` verde (3000 de 3000).

### 09/12/2026: corrigida a falha pré-existente do pytest e suíte rodando em paralelo

Pedido do dono: investigar a falha que aparecia sempre no fim do `pytest` (`test_conector.py::test_sem_servico_do_banco_so_o_ping_funciona`,
até aqui documentada como "pré-existente e sem relação") e achar uma forma de a suíte rodar mais rápido, já
que cada tarefa rodava a suíte inteira (uns 4 minutos) mais de uma vez.

- **A falha:** não era um bug do app, e sim do teste. A fixture `cli` (app sem o usuário de serviço do banco)
  não isolava o ambiente: se o `.env` de desenvolvimento (que aponta a preview para o Supabase de dev) também
  tivesse `SERVICO_CONECTOR_EMAIL`/`SENHA` — como estava nesta máquina —, o app tentava mesmo entrar no
  Supabase, que recusava o usuário, e a mensagem de erro vinha diferente da que o teste espera. Corrigido
  forçando esse caminho com `monkeypatch` em `src.config.get_servico_conector`, do mesmo jeito que
  `tests/test_servico_conector.py` já fazia para o caso equivalente — o teste deixa de depender do que está
  configurado na máquina de quem roda o pytest.
- **A velocidade:** a suíte (`tests/`) tem uns 3000 testes pequenos, nenhum individualmente lento — a demora
  vinha da soma. Com `pytest-xdist` (`pytest -n auto`, um processo por núcleo) caiu de uns 4 minutos para uns
  40 segundos nesta máquina (16 núcleos), com os mesmos 3000 testes passando em rodadas repetidas (os testes
  já eram isolados: fixtures próprias, `tmp_path` para arquivo, sem porta nem estado global compartilhado).
  Adicionado em `requirements-dev.txt` (não entra na imagem de produção) e na CI (job `testes-python`). A
  suíte de navegador (`e2e/`) continua em série: os fluxos autenticados gravam no mesmo banco de
  desenvolvimento e não devem se atropelar.
- A partir de agora, use `.venv/bin/python -m pytest -n auto` para rodar a suíte inteira (sem `-n auto` só
  para depurar com `--pdb` ou `-s`, que não funcionam bem em paralelo).

### 09/12/2026: card "Em atraso" equilibrado com os demais no Dashboard

Pedido do dono: o card "Em atraso" (aba Hoje) tinha muito mais informação que os outros três da mesma
linha (A cobrar, Frota, Caixa do mês), o que deixava a fileira desarmônica — como a grade estica todos os
cards para a altura do maior, os outros ficavam com bastante espaço vazio. Causa: além do detalhe, dos
encargos e da barra colorida (que os outros cards também têm, no máximo), "Em atraso" ainda tinha uma lista
com o valor e a quantidade de contratos de cada faixa de atraso (`legenda_faixas`, em
`dashboard/_apoio.html`), bem mais alta que o conteúdo dos outros três. Removida a lista: a barra colorida
já mostra a proporção entre as faixas, e o detalhe por contrato continua em "Cobrar agora" (na mesma página)
e em `/cobrancas?aba=atrasadas`. O card volta ao mesmo formato dos outros (título, valor, detalhe, extra,
barra) — removida também a regra de CSS que forçava esse card a ocupar a linha inteira no celular, sem mais
necessidade. Testado no preview (login manual do dono): os quatro cards ficam com a mesma altura, em telas
largas e no celular, nos dois temas, sem erros no console. `pytest` verde (2999 em 3000; a única falha é
`test_conector.py::test_sem_servico_do_banco_so_o_ping_funciona`, pré-existente e sem relação com esta
tarefa).

### 09/12/2026: filtro de situação de Mensagens e Pix Cora no padrão das outras telas

Pedido do dono: os botões de filtro de situação em "Mensagens" e "Pix Cora" estavam diferentes do resto do
sistema. Causa: as duas telas ainda usavam o estilo mais antigo de chips soltos (`<nav class="chips">`)
abaixo do cabeçalho, de antes de outras listas (clientes, contratos, motos, manutenção, vistorias,
documentos) adotarem o filtro colapsável — um botão único no cabeçalho ("Situação: <opção atual>") que abre
a lista de opções, com troca do resultado por HTMX, sem recarregar a página (macro `filtro_colapsavel` em
`componentes/macros.html`). Corrigido em `mensagens/lista.html` e `pix_cora/lista.html` (chamando
`filtro_colapsavel` no cabeçalho, igual às demais telas) e extraído o conteúdo de cada lista para um novo
`_resultado.html`, incluído num `<div id="resultado">`; as rotas (`rotas/mensagens.py`, `rotas/pix_cora.py`)
ganharam a função `_so_resultado()` (mesma de `rotas/documentos.py`) para responder só o parcial quando o
HTMX troca o filtro ou a página. Testado no preview (login manual do dono): o botão abre a lista de opções,
a troca de filtro atualiza a URL e a tabela sem recarregar a página, sem erros no console. `pytest` verde
(2999 em 3000; a única falha é `test_conector.py::test_sem_servico_do_banco_so_o_ping_funciona`,
pré-existente e sem relação com esta tarefa).

### 09/12/2026: card de "Envio automático por WhatsApp" mais bonito em Configurações

Pedido do dono: deixar o card "Envio automático por WhatsApp" da tela de Configurações mais bonito — antes
era um texto corrido (título, parágrafo, status da instância em negrito dentro de outro parágrafo, dois
radios soltos com bastante espaço vertical entre eles). Mudanças em `configuracoes/pagina.html` e
`rotas/configuracoes.py`: o status da instância virou um `selo()` no cabeçalho do card (`cartao-cab
cartao-cab-ficha`, para o selo não truncar em telas estreitas), com a nova função pura
`tom_da_instancia()` (`src/domain/whatsapp_painel.py`, testada em `tests/test_whatsapp_painel.py`)
mapeando o estado da instância (`open`/`close`/`indisponivel`/`connecting`/outro) para o tom do selo
(ok/perigo/perigo/atencao/neutro); a linha "última rodada em ..." ficou separada, só quando existe. Os dois
radios de "Para quem as mensagens vão" (`escolha-modo`/`opcao-modo` em `app.css`, fonte em
`src/web/estilos/app.css`) passaram a ser cartões de escolha com borda e fundo destacados quando marcados
(`:has(:checked)`, `color-mix`), lado a lado a partir de 640px e em coluna única no celular. Testado no
preview (login manual do dono): tema claro e escuro, 1280px e 400px de largura — selo não trunca, cartão
marcado destaca corretamente nos dois temas. `pytest` verde (2999 em 3000; a única falha é
`test_conector.py::test_sem_servico_do_banco_so_o_ping_funciona`, pré-existente e sem relação com esta
tarefa).

### 08/12/2026: cards de Termos e privacidade na largura da página

Pedido do dono: os cards de texto da tela "Termos e privacidade" paravam bem antes do fim da página, deixando
uma faixa vazia à direita em telas largas. Causa: `termos.html` tinha `max-w-3xl` no `<div>` que envolve os
cards, um limite de largura que nenhuma outra tela do painel usa. Removido; os cards agora ocupam a largura
normal do conteúdo, como as demais telas. Testado no preview (login manual do dono, tela larga): os cards vão
até o fim. `pytest` verde (2998 em 2999; a única falha é `test_conector.py::test_sem_servico_do_banco_so_o_ping_funciona`,
pré-existente e sem relação com esta tarefa).

### 08/12/2026: cards colados e botões empilhados em Configurações

Pedido do dono: na tela de Configurações, o card "Backup manual" estava colado no "Histórico dos chats" logo
abaixo, e os dois botões desse card ("Baixar a conferência (xlsx)" e "Listar o que falta aplicar") apareciam
um embaixo do outro em vez de lado a lado. A causa: faltava `mb-4` no card de backup, e os dois botões ficavam
cada um no seu `<form>` com `class="acoes"` — essa classe só vira `display:flex` dentro de `.cabecalho` ou
`.cartao-cab` (ver `app.css`); fora desse contexto não faz nada, e cada `<form>`, sendo um bloco, empilha.
Corrigido em `configuracoes/pagina.html`: `mb-4` no card de backup, e os dois `<form>` (que só cuidam do POST
agora) passaram a ficar dentro de um `<div class="flex flex-wrap gap-2">`, do mesmo jeito que outras telas já
alinham botões fora de um cabeçalho (`manutencao/_painel.html`, `cobrancas/_painel.html`). Testado no preview
(login manual do dono): os cards agora têm espaço entre si e os dois botões ficam em linha. `pytest` verde
(2998 em 2999; a única falha é `test_conector.py::test_sem_servico_do_banco_so_o_ping_funciona`, pré-existente
e sem relação com esta tarefa).

### 08/12/2026: "Ajuda" foi para o menu da conta

Pedido do dono: tirar "Ajuda" da lista lateral (grupo "Gestão e sistema") e do menu da conta (recolhível)
tirar "Atalhos de teclado", colocando "Ajuda" no lugar. Em `navegacao.py`, `AJUDA` saiu de `GRUPOS` e de
`FOLHA_MAIS` (a folha "Mais" do celular) e passou a entrar em `TODOS` manualmente, do mesmo jeito que
`CONFIGURACOES` já fazia, para continuar valendo em `item_ativo` e na lista de categorias da própria tela
de Ajuda. Em `layout_painel.html`, o link `/ajuda?cat=atalhos` ("Atalhos de teclado") virou `/ajuda`
("Ajuda") nos dois menus da conta (lateral do desktop e avatar do celular); a categoria "Atalhos de
teclado" continua existindo dentro da Ajuda, e o atalho "?" ainda abre direto nela. Ajustado
`tests/web/test_busca_web.py::test_layout_tem_os_destinos_do_g_e_leva_a_ajuda_para_ver_os_atalhos`, que
checava o link antigo. Testado no preview (login manual do dono): a lateral do desktop não mostra mais
"Ajuda", e o menu da conta (desktop e celular) mostra só "Ajuda", sem "Atalhos de teclado", levando à tela
certa. `pytest` verde (2998 em 2999; a única falha é `test_conector.py::test_sem_servico_do_banco_so_o_ping_funciona`,
pré-existente e sem relação com esta tarefa).

### 08/12/2026: um só botão de sair no menu da conta

Pedido do dono: o menu da conta (recolhível, no rodapé da lateral no desktop e no avatar no celular) mostrava
"Sair" e "Sair de todos os dispositivos" lado a lado, como se fossem dois botões de sair ao mesmo tempo.
Trocado pelos dois formulários por um único botão "Sair" (`layout_painel.html`) que abre o diálogo `dlg-sair`
perguntando se é para sair só deste dispositivo ou de todos; cada opção segue sendo o próprio `POST` de antes
(`/logout` ou `/sessao/sair-de-todos`), sem a confirmação extra que "Sair de todos" tinha, já que o diálogo
de escolha cumpre esse papel. Como o rodapé desse diálogo tem três ações (não as duas de antes), a classe
nova `.pilha` (`app.css`, regenerado com `scripts/construir_css.py`) empilha os botões em vez de tentar caber
numa linha só. Testado no preview (login manual do dono): os dois lugares do menu (desktop e celular) agora
mostram um só "Sair", o diálogo abre certo e o logout funciona. `pytest` verde (2998 em 2999; a única falha
é `test_conector.py::test_sem_servico_do_banco_so_o_ping_funciona`, pré-existente e sem relação com esta tarefa).

### 08/12/2026: mostrar/ocultar e copiar o CPF na ficha do cliente

Pedido do dono: o CPF só aparecia mascarado (`***.123.***-**`) na ficha do cliente e na pré-visualização,
sem jeito de conferir o valor completo contra os documentos. Adicionado `formatar_cpf` (`src/domain/formatadores.py`,
filtro Jinja `cpf_br`) e o macro `dado_sensivel` (`componentes/macros.html`): um botão com ícone de olho
(reaproveitando os ícones `olho`/`olho-fechado` já usados no "mostrar senha" do login) alterna o texto do CPF
entre mascarado e completo via JS (`data-alternar-sensivel` em `app.js`), sem esconder o texto por CSS — então
ele já é selecionável para copiar, sem precisar de nada a mais. Aplicado em `clientes/_painel.html` (ficha
completa) e `previa/_cliente.html` (gaveta de pré-visualização); as listas/tabelas de cliente continuam só
com o CPF mascarado, para não lotar a tela de botões. `pytest` verde (2998 em 2999; a única falha é
`test_conector.py::test_sem_servico_do_banco_so_o_ping_funciona`, pré-existente e sem relação com esta
tarefa). **Não verificado no navegador**: o `.env` deste checkout está apontando para produção no momento,
e por regra do projeto o preview só pode rodar contra o Supabase de dev — o dono precisa trocar o `.env`
antes de uma conferência visual.

### 07/12/2026: Configurações sai do menu lateral

Pedido do dono: a sidebar estava com muitos ícones lado a lado. "Configurações" saiu do grupo "Gestão e
sistema" (`src/web/navegacao.py`) e virou um link no menu da conta, ao lado de "Usuários do sistema"
(`layout_painel.html`, desktop e celular). A página continua existindo e em `navegacao.TODOS` (Ajuda
continua listando-a como categoria e `item_ativo` continua destacando o título "Configurações" quando a
tela está aberta); só não há mais ícone dela na lista lateral nem destaque "ativo" ali. `e2e/config.py`
reordenado (Configurações depois de Ajuda) para espelhar a nova ordem de `TODOS`. Teste ajustado:
`test_autenticacao_web.py::test_paginas_do_menu_existem_para_o_dono` (não testa mais `/configuracoes` como
item do menu lateral) e novo `test_configuracoes_existe_mas_nao_e_item_do_menu_lateral`. `pytest` verde
(904 em `tests/web`); a única falha é `test_conector.py::test_sem_servico_do_banco_so_o_ping_funciona`,
pré-existente e sem relação com esta tarefa.

### 07/12/2026: convites de administrador (usuários do sistema)

Pedido do dono (com o PDF "Implementação: Link de Acesso para o Portal do Locatário" anexado, a parte "Extra" dele): tela de
gestão de usuários do sistema (administradores: Dono e Financeiro, papel novo), com convite por código em vez de alterar a
tabela só pelo SQL Editor. A outra parte do PDF (link de criação de conta do Portal enviado por WhatsApp na criação do
contrato) ficou para uma entrega separada. Decisões do dono: Financeiro com o mesmo acesso do Dono (`is_dono()` não muda);
tela lista só administradores, não locatários; convite expira em 48 horas; criar o acesso por Edge Function (service_role só
lá dentro, nunca no app), como `criar-locatario`; duas entregas (esta e a do WhatsApp do contrato, depois).

Migration `20261207150000_convites_administrador.sql`: `administradores.papel` (`dono`/`financeiro`, padrão `dono`), tabela
`convites_administrador` (código, papel, quem gerou/usou, quando expira) e as RPCs `rpc_convite_administrador_gerar/_listar/_cancelar`
e `rpc_administrador_atualizar/_remover` (`rpc_administradores_listar` ganhou `papel` e `criado_em`). Domínio puro em
`src/domain/convites_administrador.py` (código de 8 caracteres sem `0/O/1/I/L`, validação do formulário de quem aceita),
10 testes. Edge Function `aceitar-convite-administrador` (pública, sem Authorization: confere o código, cria o usuário no
Auth, grava o administrador e marca o convite como usado, com reversão se algo falhar) — publicar com
`supabase functions deploy aceitar-convite-administrador --project-ref <ref>`, "Verify JWT" desligado.

Telas: `GET/POST /administradores` (dono/financeiro, link "Usuários do sistema" no menu da conta, não no menu lateral) e
`GET/POST /convite-administrador` (pública, CSRF por cookie próprio e limite por IP, como `/login/esqueci-senha`). Testes
novos: `tests/web/test_administradores_web.py` e `tests/web/test_convite_administrador_web.py`; `test_seguranca_rotas.py`
atualizado com as rotas públicas do convite. `pytest` verde (2996 testes); a única falha é
`test_conector.py::test_sem_servico_do_banco_so_o_ping_funciona`, pré-existente e sem relação com esta tarefa.

### 07/12/2026: tela de Ajuda

Pedido do dono (com o PDF "Implementação: Tela de Ajuda" anexado): uma tela de "Ajuda", no estilo da tela de
ajuda do cell-pag, para tirar qualquer dúvida sobre o sistema; extra do pedido: mover a tela "Atalhos de
teclado" para dentro da página de Ajuda. Pergunta feita ao dono (link do botão "Falar no WhatsApp" do
rodapé, que o PDF mostra mas o projeto não tinha configurado): decidiu por variável de ambiente.

`GET /ajuda` (`rotas/ajuda.py` -> `dados_ajuda.py` -> `templates/ajuda/pagina.html`): busca no topo, categorias
à esquerda (uma por tela do menu, reaproveitando `navegacao.TODOS`) e o conteúdo da categoria à direita
(`?cat=`), com texto fixo escrito à mão tela por tela (sem fonte única de verdade a importar). `?busca=termo`
filtra as categorias pelo texto. Nova variável `SUPORTE_WHATSAPP` (opcional; `config.get_suporte_whatsapp`)
mostra o botão de contato; documentada no `.env.example`, no README e no guia de deploy.

"Atalhos de teclado" deixou de ser um `<dialog>` em `layout_painel.html` e virou a categoria `atalhos` da
Ajuda (mesma lista de `navegacao.ATALHOS_IR` e os atalhos fixos); o `?` e o item do menu da conta agora levam
a `/ajuda?cat=atalhos`. Os links `data-atalho-ir` (que o atalho "g" + letra usa) continuam em toda página,
ocultos, numa `<ul hidden>`. Teste ajustado: `test_busca_web.py::test_layout_tem_os_destinos_do_g_e_leva_a_ajuda_para_ver_os_atalhos`
(antes verificava o diálogo). Novo `tests/web/test_ajuda_web.py`. `pytest` verde: a primeira rodada completa
também apontou `test_conector.py::test_sem_servico_do_banco_so_o_ping_funciona`, mas ele já falhava antes desta
tarefa e sem relação com ela (confirmado rodando o mesmo teste com as alterações desta tarefa guardadas em
`git stash`).

### 07/12/2026: contratos pelo chat do claude.ai

O dono pediu para seguir com "contratos pelo chat e demais entidades"; o escopo ficou em contratos (as demais
entidades — dívidas, manutenções, locatários — continuam fora). Decisões do dono por pergunta: **sem teto** de
valor do período (igual ao pagamento hoje, só a trava de digitação de R$ 1.000.000) e **com desfazer** (mais
trabalhoso que pagamento/despesa, mas implementado).

O contrato criado pelo chat segue o mesmo caminho simplificado que `fn_hist_aplicar_contrato` já usa para aplicar
o histórico: sem vistoria de entrada e sem motos vinculadas, só a moto principal — cliente e veículo já
precisam existir no sistema. Migration `20261207130000_conector_contratos.sql`: `rpc_conector_buscar_clientes`
(achar o `cliente_id`, mesmo sem cobrança aberta), `rpc_conector_cadastrar_contrato` (chama `rpc_criar_contrato`
internamente) e `rpc_pendencia_desfazer` ganha o ramo `'contrato'` (apaga as cobranças geradas e o contrato,
libera a moto; recusa com a mesma mensagem genérica dos outros tipos se já houver pagamento numa cobrança, pela
chave estrangeira). Duas ferramentas novas no conector (`buscar_clientes`, `cadastrar_contrato`), a normalização
pura em `src/domain/pendencias.py` (`normalizar_contrato`) e o rótulo "Contrato criado" na tela Lançamentos do
chat. Roteiro `verificar_conector_contratos.sql`. `pytest` verde.

### 07/12/2026: revogação de token por pessoa no conector do claude.ai (lacuna 2 da revisão de 03/12/2026)

Antes, o conector era sem estado: código, token de acesso e de renovação eram só a cifra (Fernet), sem nada gravado no
banco — então só dava para "desligar tudo de uma vez" (trocar `CONECTOR_CHAVE`), nunca revogar uma pessoa só. O dono pediu
para arrumar isso ("Primeiro, arrume a colisão de nomes das migrations... depois quero decidir o desenho [da revogação]
com calma"; decidido num planejamento com três perguntas: conferir a revogação no banco a cada chamada ao `/mcp`, sem
cache; qualquer dono revoga o de qualquer administrador; a tela revoga por pessoa, não por token individual).

Migration `20261207120000_conector_revogacao_token.sql`: tabela `conector_tokens` (uma linha por selo emitido, por `jti`)
e as RPCs `rpc_conector_selar_token`/`selo_valido`/`consumir_token` (usadas pelo próprio `Conector`, via o usuário de
serviço) e `rpc_conector_revogar`/`autorizacoes` (só dono). `Conector.usar_persistencia()` (`src/web/selos_conector.py`)
liga essa checagem em `abrir()` e a gravação do uso único em `consumir()`; sem ela (testes, ou se faltar o usuário de
serviço), o conector continua sem estado como antes. `src/web/app.py` só liga a persistência quando nem `conector` nem
`servico_conector` foram injetados (produção de verdade). As rotas `/oauth/authorize`, `/oauth/token` e `/mcp` passaram a
rodar essa parte síncrona pelo `run_in_threadpool`, como o `/mcp` já fazia para as ferramentas do chat.

Em Configurações > "Conector do claude.ai", o botão "Ver quem autorizou o conector" lista cada administrador com selo
válido (busca no clique, não a cada carregamento da página) e "Revogar" tira o acesso dela na hora. Roteiro
`verificar_conector_revogacao_token.sql`. Suíte completa: 2936 testes aprovados.

### 07/12/2026: renomeia migration que colidia de horário com a do mesmo dia (sem efeito prático)

`20261203120000_aplicar_historico.sql` e `20261203120000_conector_busca_placa_vinculada.sql` nasceram com o mesmo
timestamp em worktrees paralelas (sessões diferentes, lacunas distintas do conector, no mesmo dia). Não quebrava nada em
uso normal (o Supabase ordena pelo nome completo do arquivo), mas violava a convenção de um timestamp por migration.
Renomeada para `20261203150000_aplicar_historico.sql` (depois de `20261203140000_conector_quem_pediu.sql`, a última das
quatro migrations do conector a ser mesclada na `main`, pelo horário real dos merges). Só o nome do arquivo mudou; as três
referências na documentação foram atualizadas. O dono já tinha aplicado manualmente as duas migrations colidentes em
produção e em desenvolvimento antes do PR; como o SQL das duas é idempotente (`create or replace function`, `add column
if not exists`, `create index if not exists`), o rename não corria risco mesmo se alguma integração reaplicasse a
migration sob o nome novo. PR isaque-santiago/Controle_Locacao#262. Suíte completa: 2919 testes aprovados.

Na conferência pós-merge, descobrimos que não existe (ou não está configurada) nenhuma integração GitHub ↔ Supabase: o
banco de produção estava com as migrations aplicadas manualmente até a última, sem duplicata, mas o de desenvolvimento
tinha ficado **14 migrations atrasado** (parado em `20261112160000_arquivos_orfaos_portal.sql`). Geramos o SQL
consolidado das 14 pendentes para o dono colar no SQL Editor de dev; as tabelas e funções novas (`pendencias_lancamento`,
`historico_chat_lotes`, `rpc_historico_aplicar` etc.) foram confirmadas direto no painel do Supabase depois de aplicado —
o painel de Migrations em dev só não refletia porque ele só rastreia o que passa pela CLI (`supabase db push`), não o que
é colado no SQL Editor.

### 03/12/2026: inventário da suíte e2e sem a página "Lançamentos do chat" (quebrava a CI na main)

A tela "Lançamentos do chat" (entrada abaixo, PR #259) entrou em `src/web/navegacao.py` sem ser espelhada em
`e2e/config.py` (`PAGINAS`), lista que `test_inventario_de_paginas_espelha_o_app` confere item a item contra o menu real.
A `main` ficou com esse teste vermelho desde o merge da #259 (só não apareceu antes por um problema de infraestrutura
separado na instalação do navegador na CI, corrigido no PR isaque-santiago/Controle_Locacao#260, abaixo). Corrigido
acrescentando a página na posição correta (entre Relatórios e Configurações, a mesma ordem do menu). Suíte completa: 2919
testes aprovados.

### 03/12/2026: CI espera o lock do dpkg antes de cada tentativa de instalar o navegador

Os PRs #254, #257 e #259 (ferramentas do conector) tiveram o job `navegador-login` falhando de forma instável, sempre no
mesmo ponto: `E: Could not get lock /var/lib/dpkg/lock-frontend. It is held by process ... (apt-get)`. O workflow já esperava
esse lock soltar, mas só uma vez, antes da primeira tentativa de `playwright install --with-deps`; se o lock voltasse a ser
tomado entre uma tentativa e a seguinte (por outro processo do runner, como uma atualização automática de pacotes), as
tentativas 2 e 3 bateriam nele de novo sem esperar — como aconteceu nos três PRs, com as 3 tentativas se esgotando em menos de
5 segundos. `.github/workflows/ci.yml` passou a esperar o lock (até 2 min) antes de **cada** tentativa, nos dois jobs que
instalam o navegador (`navegador-login` e `navegador-autenticado`), com uma pausa de 15s entre tentativas falhas.

### 03/12/2026: tela "Lançamentos do chat" e alerta no Dashboard (seção 24 do plano)

Revisão do conector identificou que o dono só via o que o chat gravava direto (pagamento, despesa, cliente, veículo) abrindo o
Supabase e lendo `pendencias_lancamento` na mão; não havia tela nem aviso no app. Nova tela `/lancamentos-chat` (menu «Gestão e
sistema»): lista os lançamentos automáticos (mais recente primeiro) com o botão **Desfazer**, que pede o motivo e usa a RPC já
existente `rpc_pendencia_desfazer` (nenhuma migration nova: a tela só lê a tabela, que a RLS já restringe ao dono, e chama a RPC de
sempre). Regras novas em `src/domain/lancamentos_chat.py` (quando dá para desfazer, o motivo da recusa e o item do alerta), com
testes em `tests/test_lancamentos_chat.py`; repositório, serviço e as camadas `dados_lancamentos_chat.py`/`acoes_lancamentos_chat.py`
seguem o padrão das demais telas. O Dashboard (aba Hoje) ganhou um item de atenção «N lançamentos do chat» quando há algum nos
últimos 7 dias, levando direto para a tela.

### 03/12/2026: aplicar o histórico dos chats direto no financeiro (revisão da seção 24.9 do plano)

O dono pediu para trocar a carga SQL manual (sessão de sincronização externa) por algo que grave de verdade no financeiro, para os
dados do histórico entregue pelos chats ficarem fáceis de consultar. Decisão (seção 24.9.2 do plano): manter a caixa de rascunho e a
comparação automática (`ja_existe`/`nova`/`diverge`) como estão, e acrescentar uma RPC de aplicar, acionada pelo dono na própria tela,
em vez de o `entregar_lote_historico` gravar direto (o que pularia a comparação).

- **Migration `20261203150000_aplicar_historico.sql`:** `rpc_historico_aplicar(id, ajustes)`, só dono, transação única por registro.
  Reaproveita as RPCs de negócio existentes: cliente e veículo (mesma validação de `rpc_conector_cadastrar_cliente`/`veiculo`), contrato
  (`rpc_criar_contrato`, com cliente e veículo já resolvidos), pagamento (resolve uma cobrança **aberta** do contrato do cliente numa
  janela de datas; sem achar, recusa) e despesa (mesma validação da gravação direta do chat, sem o teto de R$ 5.000,00, que só vale
  para a gravação automática). Multa, dívida, movimento de sócio e "outro" não são suportados (sem RPC de negócio para eles ainda). Um
  registro `diverge` só aplica com `ajustes`; sem ajuste, a RPC recusa. `pendencias_lancamento` ganhou o tipo `'contrato'` e a coluna
  `historico_registro_id`, para dar um rastro único à aplicação (`decisao_automatica = false`).
- **Domínio:** `normalizar_ajustes` e `TIPOS_APLICAVEIS` em `src/domain/historico_chat.py`, com testes.
- **Tela:** Configurações > «Histórico dos chats» ganhou o botão «Listar o que falta aplicar» (nova/diverge, tipos aplicáveis) e,
  por linha, o botão «Aplicar» com um campo de ajuste (JSON) só nos registros que divergem. Rotas `POST
  /configuracoes/historico-chats/listar` e `/aplicar`, com testes de rota.
- **`Arquivos/dados/Sincronizacao_Chats.md` foi retirado** (decisão explícita do dono: não ficou nem como alternativa para casos
  complexos). Um caso que a RPC recusar — contrato antigo já encerrado, saldo anterior sem cobrança correspondente — fica como
  pendência para o app ganhar, no futuro, a regra que falta, sem caminho de SQL manual.
- `pytest` com 2877 testes verdes (suíte completa, antes desta entrada ser escrita). Falta: aplicar a migration no banco de
  desenvolvimento e testar o fluxo "Listar/Aplicar" contra dados reais do rascunho; abrir o PR.

### 03/12/2026: conector do claude.ai registra quem pediu cada gravação (seção 24 do plano)

Revisão do conector identificou que o token OAuth já carrega o `sub` (o administrador que autorizou o Claude), mas esse
dado nunca chegava a `pendencias_lancamento`: as RPCs gravavam `criado_por = auth.uid()`, que é sempre o usuário de
serviço do conector, não quem autorizou — e hoje há mais de um administrador (seção 24.7a do plano), sem como saber
quem disparou qual lançamento pelo chat. Migration `20261203140000_conector_quem_pediu.sql`: `administradores.nome`
(para exibir "Pedido por: ..."), `pendencias_lancamento.solicitado_por` (o administrador, ou `null` se não informado ou
já não for administrador), `rpc_administradores_listar()` (nome e user_id de todos, sem email) e as quatro RPCs de
gravação direta passam a gravar `solicitado_por`. Em `src/web/rotas/conector.py`, a rota `/mcp` passa a repassar o `sub`
do token já verificado até `ServicoConector.executar`/`_despachar`/`_gravar` (`src/services/conector.py`); esse valor
nunca é um argumento da ferramenta do chat (não existe no esquema MCP), só o servidor o preenche. Testes em
`tests/test_servico_conector.py` e `tests/web/test_conector.py` (inclusive que o esquema recusa um `solicitado_por`
vindo dos argumentos). README atualizado ("Administradores") com o `nome` opcional no `insert`. Roteiro
`supabase/verificar_conector_quem_pediu.sql` (só em dev, termina em ROLLBACK). Falta aplicar a migration no dev e rodar
o roteiro lá, depois em produção.

### 03/12/2026: ferramenta "listar_atrasados" no conector do claude.ai (seção 24 do plano)

Revisão do conector identificou que o Claude só achava uma cobrança em atraso se já soubesse o nome, o CPF parcial ou a
placa do cliente, e não tinha como ver os encargos (multa e adicional diário) já calculados, tendo que perguntar ou
calcular por conta própria. Migration `20261203130000_conector_atrasados.sql`: RPC `rpc_conector_atrasados` lista as
cobranças vencidas e com saldo (mesma regra de `src/domain/encargos.py`), com busca **opcional** por nome, CPF parcial
e/ou placa (considerando moto vinculada); sem busca, lista todos os atrasados. Nova ferramenta `listar_atrasados` em
`src/domain/conector_mcp.py`, `src/services/conector.py` e `src/repositories/conector.py`, com testes em
`tests/test_servico_conector.py` e `tests/test_conector_oauth.py`. Roteiro `supabase/verificar_conector_atrasados.sql`
(só em dev, termina em ROLLBACK). Falta aplicar a migration no dev e rodar o roteiro lá, depois em produção.

### 03/12/2026: conector do claude.ai acha cobrança pela placa de moto vinculada (seção 24 do plano)

Revisão do conector identificou que `rpc_conector_cobrancas_abertas` só casava a placa com a moto **principal** do contrato
(`contratos.moto_id`); a placa de uma moto **vinculada** (`contrato_motos`, ex.: Plano Conquista com duas motos) não achava a
cobrança na ferramenta `consultar_cobrancas_abertas`. Migration `20261203120000_conector_busca_placa_vinculada.sql` recria a RPC
com o mesmo padrão já usado nas RPCs do WhatsApp (moto principal OU vinculada); a placa devolvida passa a ser a que de fato casou
com a busca. Roteiro `supabase/verificar_conector_busca_placa_vinculada.sql` (só em dev, termina em ROLLBACK): cobre placa
principal, placa vinculada, busca por nome, por CPF parcial e placa inexistente. Falta aplicar a migration no dev e rodar o
roteiro lá, depois em produção. Mais quatro lacunas do conector identificadas na mesma revisão (planejadas e aprovadas pelo
dono em 03/12/2026, cada uma em sua própria branch/PR): consultas de atrasados/encargos, registrar quem pediu cada gravação,
tela "Lançamentos do chat" com o alerta do Dashboard, e revogação de token por pessoa.

### 03/12/2026: tela "Pix Cora" de auditoria (fecha a seção 25 do plano, etapa 5)

Tela só de leitura em `/pix-cora` (menu "Gestão e sistema"), restrita ao dono: lista os eventos de
`eventos_pix_cora` (data do Pix, nome e CPF mascarado do pagador, cliente identificado ou "Não identificado",
valor, situação — baixado, baixado em parte ou ignorado — e as cobranças que receberam baixa, com valor e
vencimento), com filtro por situação e paginação, no mesmo padrão de listagem da tela Mensagens (WhatsApp, seção
20). Página -> `src/services/pix_cora_painel.py` -> `src/repositories/pix_cora.py` -> `src/domain/pix_cora_painel.py`.

Não foi preciso nenhuma RPC nova: a RLS de `eventos_pix_cora` (migration `20261202130000_pix_cora.sql`) já deixa o
dono ler a tabela direto (`dono_le`: `is_dono()`); a tela só junta o nome do cliente (`clientes(nome)`) e o
número/vencimento das cobranças citadas nas alocações (consulta à tabela `cobrancas` pelos ids). Testada contra o
projeto Supabase de desenvolvimento, mostrando os 64 eventos reais da primeira rodada em produção (todos
`ignorados`, como já registrado na entrada de 03/12/2026 sobre a verificação em produção). `pytest` com 2863
testes verdes (suíte completa).

### 03/12/2026: cobrança Pix, verificação pelo Cora em produção (fecha a seção 25 do plano, etapas 1 a 4)

O suporte do Cora (`suporteapi@cora.com.br`) respondeu ao e-mail enviado em 02/12/2026: o endpoint de extrato na
Integração Direta segue o mesmo padrão de host `matls-clients` do `/token`. Cruzando a resposta com a documentação
oficial da API, confirmou-se `CORA_URL_EXTRATO = https://matls-clients.api.cora.com.br/bank-statement/statement`,
configurada no Coolify e reimplantada pelo dono. O suporte não ofereceu simulação de Pix em stage.

**Primeiro teste manual em produção** (`python -m src.consultar_pix_cora`, pelo terminal do Coolify): leu 64
lançamentos de crédito dos últimos 7 dias (primeira rodada, sem checkpoint) sem nenhum erro de interpretação;
todos vieram como `ignorados` (nenhum fechou CPF+nome+valor com uma cobrança aberta desta tabela — esperado, sem
nenhum Pix de teste controlado). Código de saída `0`. Confirma a leitura do extrato, o mTLS e o checkpoint
funcionando de ponta a ponta; o caminho de baixa automática em si ainda não foi exercitado com um pagamento real.

**Tarefa agendada criada no Coolify:** `verificacao-pix-cora`, comando `python -m src.consultar_pix_cora`, a cada
10 minutos (`*/10 * * * *`), campo *Container* vazio (mesmo padrão da tarefa `Envio de WhatsApp`, aplicação de
serviço único). Primeiras execuções automáticas com sucesso; uma delas reprocessou os mesmos lançamentos da rodada
manual e todos vieram como `repetidos`, confirmando que a idempotência por `cora_entry_id` evita duplicar.

Com isso, as etapas 1 a 4 da seção 25 do plano estão entregues e em produção. Resta só a etapa 5 (tela de
histórico/auditoria dos pagamentos confirmados pelo Cora).

### 02/12/2026: cobrança Pix, infraestrutura de produção configurada (continuação da seção 25 do plano)

Depois do código das etapas 1 a 3 (entrada anterior), o dono configurou a infraestrutura de produção no Coolify:
`WHATSAPP_PIX` (chave copiada do projeto cell-pag — etapa 2 da seção 25.5, fora do Cora), migration
`20261202130000_pix_cora.sql` aplicada em desenvolvimento e produção, usuário de serviço `servico_cora` criado nos
dois projetos Supabase, certificado de **produção** do Cora (`cert_key_cora_production_2026_09_15`, já baixado)
subido ao Coolify por *File mount* (nunca commitado nem colado em variável de ambiente), e as variáveis
`SERVICO_CORA_EMAIL`/`SERVICO_CORA_SENHA`, `CORA_CERTIFICADO_PATH`/`CORA_CHAVE_PATH` e `CORA_CLIENT_ID` (gerado no
app do Cora, em Conta → Integrações → Integração Direta → Ambiente de produção) configuradas.

A `CORA_URL_TOKEN` foi confirmada numa pesquisa à documentação pública do Cora (perfil de autenticação da
Integração Direta): produção `https://matls-clients.api.cora.com.br/token`, stage
`https://matls-clients.api.stage.cora.com.br/token` — e também já está configurada.

**Única pendência restante para a verificação rodar de ponta a ponta:** a `CORA_URL_EXTRATO`. Enviado e-mail ao
suporte do Cora (`suporteapi@cora.com.br`) perguntando a URL exata do endpoint de extrato na Integração Direta, se
o mesmo mTLS do `/token` vale para ele, os parâmetros de período/paginação, se `transaction.type = "PIX"` cobre
todo Pix estático recebido e como simular um Pix recebido no stage para o primeiro teste — aguardando resposta.
Enquanto isso, a tarefa agendada (`python -m src.consultar_pix_cora`) ainda não foi criada no Coolify.

### 02/12/2026: cobrança Pix, desenho e código das etapas 1 a 3 (seção 25 do plano)

Formalizado com o dono o desenho da cobrança por Pix: **Pix estático** do Alisson (chave copiada do Coolify do
projeto cell-pag, no mesmo padrão já suportado por `WHATSAPP_PIX`) e o **Cora só para verificar** o recebimento,
dando baixa automática na cobrança do locatário. A pesquisa na documentação pública do Cora mostrou que não existe
webhook de "Pix recebido" (só `invoice`/`transfer`/`payment`/`register`/`service_receipt`, e quando há webhook ele
não carrega CPF, nome nem valor); por isso a verificação virou **consulta periódica ao extrato** (`GET
/bank-statement/statement`, Integração Direta, mTLS), como o script do WhatsApp.

O casamento do pagador é por CPF **e** nome (o Cora não informa telefone); a chave Pix é compartilhada com outros
negócios do Alisson (ex.: cell-pag), então o que não fechar com nenhuma cobrança aberta aqui é ignorado, sem gerar
pendência — presume-se de outro negócio. A baixa é automática e pode ser parcial, contra as cobranças abertas mais
antigas primeiro.

Código entregue (branch `feat/cobranca-pix-cora`): `src/domain/pix_cora.py` (casar cliente e alocar pagamento),
`src/domain/extrato_cora.py` (interpretar o extrato), `src/services/cora.py` (cliente mTLS com token por
`client_credentials`), `src/services/pix_cora_verificacao.py` (orquestração, com checkpoint da última rodada),
`src/repositories/pix_cora.py`, `src/consultar_pix_cora.py` (script agendado) e a migration
`20261202130000_pix_cora.sql` (`servico_cora`, `eventos_pix_cora`, `rpc_cora_dados`, `rpc_cora_registrar_evento`,
`rpc_cora_registrar_rodada`). Tudo em `src/domain` é puro e testado sem rede; os clientes HTTP têm testes com
transporte falso, nenhum chama o Cora de verdade.

**Pendências antes de rodar contra o Cora de verdade:** confirmar com o suporte do Cora a URL do extrato na
Integração Direta (a referência pública não documenta a combinação do host `matls-clients`, usado nas outras APIs
mTLS, com o caminho do extrato) e se todo crédito de Pix estático vem mesmo com `transaction.type = "PIX"`; trocar
o certificado de stage (`cert_key_cora_stage_2026_09_15`, baixado em 02/12/2026) por um de produção; aplicar a
migration e criar o usuário de serviço no Supabase de desenvolvimento e depois em produção. Detalhes na seção 25 do
plano.

Validação local: `pytest` com 1994 testes aprovados (os 4 que falham são de ambiente, pré-existentes e não
relacionados: erro de filesystem do pacote `opentelemetry` no `.venv` e um teste de proxy/HSTS que depende de
configuração do ambiente de CI).

### 02/12/2026: pagamento do conector sem teto de valor

O dono pediu a retirada do limite de valor na gravação direta de pagamento pelo chat (seção 24.7b do plano): um aluguel atrasado
com encargos, ou uma caução alta, passava de R$ 10.000,00 e caía na orientação "registre pelo app", o trabalho que o conector
deveria poupar. `rpc_conector_registrar_pagamento` deixou de recusar por valor; `fn_pend_normalizar` e `normalizar_pagamento`
(`src/domain/pendencias.py`) trocaram o limite absoluto de R$ 20.000,00 por uma trava única de R$ 1.000.000,00, que não é alçada
e serve só contra erro de digitação grosseiro. O que decide a gravação continua sendo a proposta estar limpa (cobrança
identificada, valor igual ao saldo, sem duplicidade nem data futura). A despesa não mudou: segue com teto de R$ 5.000,00.

Migration `20261202120000_pagamento_sem_teto.sql` (roteiro `verificar_escrita_direta.sql` atualizado, só em dev, termina em
ROLLBACK). Falta aplicar a migration no Supabase de desenvolvimento e depois em produção.

Validação local (Python 3.14, `.venv` de desenvolvimento com um pacote corrompido; suíte rodada num venv limpo no scratchpad):
2788 testes aprovados.

### 01/12/2026: correção da CI (PR 243 do Dependabot e teste do portal preso à data)

Os 8 jobs que rodaram no PR 243 falharam na instalação das dependências (ou na auditoria, que faz a mesma resolução): a proposta
subia o `httpx` para 0.29.0, e o `supabase` 2.34.1, versão mais nova até esta data, exige `httpx<0.29`. O `httpx` continua em 0.28.1
e o `dependabot.yml` passou a ignorar a 0.29 em diante; a regra sai quando o `supabase` aceitar a versão nova. Do PR 243 foi
aproveitada só a atualização do `axe-playwright-python` para 0.1.9.

Havia um segundo problema, independente do PR: `test_situacao_proxima_e_vencida` usava o relógio real, e o prazo da troca de óleo
fictícia venceu em 30/11/2026. A data do portal nos testes foi congelada em 15/10/2026.

Validação local (Python 3.14, ambiente virtual limpo): `pip check` sem conflitos, 2785 testes aprovados e os 12 testes da tela de
acesso aprovados no Chromium de computador, em modo estrito. Chromium móvel, Firefox e WebKit não foram rodados localmente.

### 01/12/2026: carga do histórico dos chats (lote "historico-2026-12-01") em produção

Sessão dedicada leu os dois chats (Contratos Locadora e Acompanhamento Financeiro) direto no claude.ai (os links de compartilhamento
dados estavam congelados em datas antigas) e entregou o histórico ao sistema pelo conector (`entregar_lote_historico`), fechando o
buraco até 01/12/2026: Contratos Locadora cobre 01/10 a 03/11 e 16/11 a 27/11 (129 registros); Acompanhamento Financeiro cobre 09/11 a
01/12 sem buraco (312 registros). As 11 decisões (DE-001 a DE-011) da aba "Decisões (Alisson)" da planilha "Completar Dados" foram
respondidas e gravadas na própria planilha.

A partir daí, o SQL do lote `historico-2026-12-01` foi ensaiado num Postgres descartável (migrations + backup de produção de 26/11
restaurados) antes de ir para produção; o ensaio achou que o contrato da Maria Askarelly na PMP2B63 nunca tinha sido encerrado (apesar
da conferência de 25/11 dizer que ela devolveu a moto), e isso virou um passo a mais no SQL. Aplicado em produção em 01/12/2026:

- Encerrado o contrato da Askarelly (25/11): a caução de R$500, nunca lançada como cobrança, abateu o aluguel em atraso; restam R$73
  em aberto.
- João André Cornélio dos Santos: cliente novo + contrato na PMP2B63 (semanal, segunda, R$250, caução R$500 paga).
- Veículo NVF2F84 (moto de leilão, emplacada em 30/11) cadastrado, disponível, sem locatário.
- 12 despesas de 26 a 30/11 (licenciamentos, Fera Rastreamento, SEFAZ, IPVA...).
- 2 pagamentos à Lima Auto Peças (R$282 + R$500).
- 18 pagamentos de locação de 7 locatários (Joel, Wagner, Cícero Andersson, Yangry, Apolinário, Alberto, Otávio), alocados pela
  cobrança em aberto mais antiga.

No caminho, a carga dos pagamentos de locação revelou que o nome exato de alguns clientes na base diverge do que veio do chat (ex.:
"Cícero Andersson", não "Cicero Anderson") e que a moto principal do contrato do Yangry em produção é a POP9E24 (com a OCO9853
vinculada), não a PSG0C86 como a planilha registrava — por isso a busca do contrato passou a casar só pela placa (moto principal ou
vinculada), nunca pelo nome.

Ficaram de fora deste lote (pendências datadas): Aristóteles (SBE1B80, sem CPF), EQP5D42 (moto comprada em novembro, dados
incompletos), venda do Celta (sem comprador/valor), Leo na NVF2F84 (duas leituras conflitantes da planilha), as dívidas com o Renivan
e o financiamento da TIA1B71 (nunca cadastradas na tabela `dividas`; exigem decidir o saldo inicial), as despesas do Marcos José e do
Erivelton (motivo desconhecido) e R$150 restantes da semana do Otávio.

### 26/11/2026: organização da documentação

O README acumulava instalação, referência e diário. O diário passou para este arquivo, o funcionamento atual para a [Referência técnica](Referencia_Tecnica.md)
e o README ficou só com apresentação, instalação e uso. O `CLAUDE.md` passou a registrar onde cada coisa é escrita.

## Arquivamento em produção (23/11/2026)

Em produção estão arquivados os veículos `NVE8D78` e `OIH0D80` (vendidos, data da venda vazia) e 3 ex-locatários sem pendência; quem ainda deve continua inativo.

## Conector do claude.ai: etapas 1 a 3 (17 e 24/11/2026)

- **Conector do claude.ai (etapa 1 da seção 24 do plano; 17/11/2026).** `POST /mcp` (servidor MCP remoto, JSON-RPC sobre HTTP) com OAuth
  2.1: registro dinâmico de cliente (`/oauth/register`), PKCE S256 e callback fixo do claude.ai (`src/web/rotas/conector.py`, regras
  puras em `src/domain/conector_oauth.py` e `conector_mcp.py`). O dono entra com o login do app e autoriza o Claude numa tela de
  consentimento (só donos; o CSP libera o destino do Claude apenas nessa tela). Os tokens são **sem estado** (Fernet com
  `CONECTOR_CHAVE`; trocar a chave revoga tudo; sem a chave o conector fica desligado e todas as rotas dão 404). Nesta etapa a
  única ferramenta é `ping` (só leitura): não lê nem grava o banco. As ferramentas de verdade só **propõem** lançamentos; aprovar,
  editar e apagar nunca serão ferramentas. Variáveis: `CONECTOR_CHAVE` (chave Fernet) e `CONECTOR_URL_BASE` (endereço público
  do app, ex.: `https://SEU-SUBDOMINIO.duckdns.org`; evita depender do cabeçalho Host); `CONECTOR_PERMITE_LOOPBACK=1` só para testes
  locais. Como conectar: Claude > Personalizar > Conectores > Adicionar conector personalizado, URL `https://SEU-SUBDOMINIO.duckdns.org/mcp`,
  deixar a autenticação como detectada (registro automático).
- **Caixa de pendências de lançamento (etapa 2 da seção 24 do plano; 24/11/2026; só banco e regras, ainda sem tela nem ferramentas no
  conector).** O chat do claude.ai nunca grava no financeiro: ele **propõe** um pagamento ou uma despesa (`rpc_pendencia_criar`) e um usuário
  dono aprova, edita-e-aprova ou recusa (`rpc_pendencia_aprovar`, `rpc_pendencia_recusar`). Só na aprovação o registro é gravado, numa
  transação única e pelos gatilhos de sempre (a cobrança fica paga). Migration `20261124120000_pendencias_lancamento.sql`
  (roteiro `supabase/verificar_pendencias.sql`, só em dev, termina em ROLLBACK): tabela `pendencias_lancamento` (só o dono lê; ninguém
  grava direto), usuário de serviço `servico_conector` (mesmo padrão do WhatsApp: não lê tabela nenhuma, só chama as RPCs), idempotência por
  `chave_operacao`, trava de 200 pendências em aberto e consultas mínimas para o chat (`rpc_conector_cobrancas_abertas` por nome, CPF parcial
  ou placa, devolvendo só os 4 últimos dígitos do CPF; `rpc_conector_veiculos`; `rpc_conector_minhas_pendencias`). Avisos de divergência:
  cobrança não identificada, paga, cancelada, valor acima do saldo e veículo não encontrado **bloqueiam** a aprovação; pagamento parcial,
  duplicada, sem veículo e data no futuro só avisam. Regras puras (normalização, avisos, identificar o cliente por nome, CPF parcial e placa)
  em `src/domain/pendencias.py`, espelhadas no SQL. Para ligar o conector ao banco (etapa 4), crie o usuário em Authentication > Users e rode
  `insert into servico_conector (user_id) select id from auth.users where email = 'conector@exemplo.com';`.
- **Escrita direta do conector (etapa 3 da seção 24; 24/11/2026; só banco e regras, ainda sem as ferramentas no conector).** Decisão do dono:
  sem fila de aprovação; o chat **grava direto** o que está limpo e, na dúvida, **não grava** e devolve o motivo para o Claude perguntar na
  conversa. Migration `20261124130000_escrita_direta_conector.sql` (roteiro `supabase/verificar_escrita_direta.sql`, só em dev, termina em
  ROLLBACK): `rpc_conector_registrar_pagamento` (grava se a cobrança foi identificada, o valor é igual ao saldo, sem duplicidade nem data
  futura e **até R$ 10.000,00**), `rpc_conector_registrar_despesa` (**até R$ 5.000,00**, exige o veículo ou a descrição dele),
  `rpc_conector_cadastrar_cliente` (CPF válido, ou **CPF provisório** `0000000000N` com `[CPF PROVISÓRIO]` na observação; recusa CPF repetido e
  homônimo não confirmado), `rpc_conector_cadastrar_veiculo` (placa válida e única) e `rpc_pendencia_desfazer` (só dono, só lançamentos
  automáticos e só em **7 dias**; apaga o registro e reabre a cobrança; recusa se o registro já tem outros dados ligados). Cada RPC devolve
  `{"gravado": true, ...}` ou `{"gravado": false, "motivo": "duvida" | "acima_do_teto" | "cpf_ja_cadastrado" | "homonimo" | "placa_ja_cadastrada", "mensagem"}`;
  dado inválido levanta erro em português. Tudo o que o chat grava fica em `pendencias_lancamento` (histórico e auditoria, com
  `decisao_automatica`, quem pediu e o trecho do chat). Regras puras em `src/domain/pendencias.py` (tetos, o que é «limpo», normalização de
  cliente e veículo, CPF provisório).

## Importação dos dados reais (modelo pronto; parcela 1 em produção; parcela 2 pendente)

Desenho, conflitos nos dados e decisões: `Arquivos/dados/Importacao_Dados_Reais.md` (seção 16 do plano). A parcela 1 da carga está aplicada em
produção (conferida em 13/11/2026: 32 motos, 16 clientes, 12 contratos, 75 despesas, 72 multas, 5 dívidas); a parcela 2 depende de dados
que ainda faltam (cadastros sem CPF ou com identidade a confirmar e dívidas com saldo conflitante). Oito migrations
preparam o banco para a planilha "PAGAMENTO MOTOS":

- `20261022120000_importacao_veiculos_contratos.sql`: tipo/dono/rastreador/seguro em `motos`; promessa de compra em `contratos`
  (`tipo_contrato`, `numero_parcelas`, `valor_total`, `valor_entrada`, `parcelas_pagas_inicial`, `dia_cobranca`,
  `primeira_cobranca`); `contas`; `conta_id`, `data_estimada` e a forma `abatimento` em `pagamentos`; `rpc_criar_contrato` e
  `rpc_gerar_cobrancas_pendentes` respeitam a promessa (a janela móvel nasce em `primeira_cobranca`, não na data antiga de início).
- `20261022130000_importacao_despesas_socio_dividas.sql`: `fornecedores`, `despesas`, `movimentos_socio`, `dividas`,
  `pagamentos_divida`, `vw_saldo_dividas` e as colunas `custo_despesas` e `resultado_com_despesas` em `vw_resultado_moto`.
- `20261022140000_importacao_multas.sql`: `multas_transito` e `vw_multas_locatario`.
- `20261022150000_importacao_rastreio_lotes.sql`: `importacoes_lote` (idempotência e desfazer por lote).
- `20261022160000_importacao_capital_veiculos.sql`: capital em veículos sem operação (Etios, Celta): `placa_provisoria`, categoria `aquisicao`,
  `pago_por`, `a_confirmar`, dívida `emprestimo`, `dividas_vencimentos`, aporte ligado ao veículo e `vw_capital_veiculo`.

- `20261103120000_contrato_varias_motos.sql`: contrato com mais de uma moto (`contrato_motos`, moto principal em `contratos.moto_id`,
  `motos_vinculadas` em `rpc_criar_contrato`); `supabase/verificar_contrato_varias_motos.sql`.
- `20261103130000_compra_parcelada.sql`: dívida `compra_parcelada` com entrada, calendário de parcelas, `rpc_criar_compra_parcelada`,
  `rpc_pagar_parcela_divida` e `vw_parcelas_divida`; `supabase/verificar_compra_parcelada.sql`.
- `20261103140000_capital_inclui_compra_parcelada.sql`: `vw_capital_veiculo` soma também as compras parceladas.

**Telas (novo contrato):** o assistente de `/contratos/novo` aceita até 4 motos vinculadas na etapa Moto (a principal fica com a parcela e
a receita), o tipo "Promessa de compra" na etapa Condições (entrada, número de parcelas, parcelas já pagas, dia e primeira cobrança) e mostra
o total e a prévia da agenda na confirmação. A lista de contratos exibe "+N motos" e "Promessa de compra"; a ficha mostra as motos do contrato
e o total, a entrada e as parcelas pagas/restantes. A vistoria de entrega continua só na moto principal. As telas de dívidas (compra parcelada)
ainda não existem.

Aplicar **primeiro no projeto de desenvolvimento** e conferir com `supabase/verificar_importacao_modelo.sql` (desfaz tudo ao final).
Produção só depois de backup e autorização do dono. Regra pura da agenda: `src/domain/agenda_cobrancas.py` (`tests/test_agenda_promessa.py`).

**Estado em 23/10/2026:** as migrations 1 a 5 estão aplicadas no dev e cinco cargas de dados já rodaram lá (veículos, despesas, multas, sócio,
dívidas sem conflito, capital do Etios e do Celta, e 8 clientes com 5 contratos de identidade confirmada). As cargas são SQL gerado fora do
repositório (contêm CPF, telefone e dados reais), idempotente por lote (`importacoes_lote`) e com SQL para desfazer. Faltam os demais
locatários e contratos, três dívidas com saldo conflitante e a carga em produção. Detalhes, decisões (D1 a D8), conflitos e pendências em
`Arquivos/dados/Importacao_Dados_Reais.md`.

## Migração do frontend: Streamlit para FastAPI (Fases 1 a 5)

O Streamlit foi removido (Fase 4, parte F). Plano, fases e decisões em
[Arquivos/Analise_Migracao_Frontend.md](Analise_Migracao_Frontend.md). **Fase 1 (fundação) concluída (06/10/2026):** app, login/logout, sessão,
papéis, CSRF, erros e biblioteca de componentes. **Fase 2 (páginas piloto) concluída (06/10/2026):**
Dashboard (`/`) e Motos (`/motos`, `/motos/{id}`). **Fase 3 (demais páginas) concluída (08/10/2026):** Clientes (`/clientes`, `/clientes/{id}`), Contratos
(`/contratos`, `/contratos/{id}`, `/contratos/novo`), Cobranças (`/cobrancas`), Manutenção (`/manutencao`), Vistorias
(`/vistorias`), Documentos (`/documentos`), Relatórios (`/relatorios`), Configurações (`/configuracoes`) e Portal do
Locatário (`/portal`). Todas as telas estão migradas e o Streamlit saiu na Fase 4.

**Fase 3, andamento: Clientes concluída (07/10/2026).** Lista, ficha com quatro abas (Resumo com cartão de
contrato ativo, Contratos, Pagamentos paginados de 10 em 10 e Portal), cadastro e edição em diálogo, em
`src/web/rotas/clientes*.py` e `src/web/templates/clientes/`. A aba Portal cria o acesso do locatário, gera nova
senha e remove o acesso; a senha só existe na resposta do POST (sem sessão, URL ou cache, `Cache-Control: no-store`)
e as fotos das trocas abrem por redirecionamento para URL assinada de 5 minutos. Foi aceita sem a comparação lado a
lado com o Streamlit nos passos finais (decisão do proprietário).

**Fase 3, andamento: Contratos concluída (07/10/2026).** Lista (abre nos ativos; filtro por situação, busca por
cliente ou placa, paginação) e ficha com faixa de dados e abas Cobranças, Vistorias e Manutenções
(`rotas/contratos.py`, `templates/contratos/`). **Novo contrato** é um assistente de quatro etapas (Cliente, Moto,
Condições, Confirmar) em `rotas/contratos_novo.py`: cada etapa tem URL própria (`/contratos/novo?etapa=N`), funciona
sem JavaScript e o rascunho (escolhas e texto digitado, mesmo inválido) fica em `sessao.rascunho_contrato`, então dá
para voltar e revisar; a criação usa a RPC única de contrato com vistoria de entrega. **Encerrar contrato**
(`rotas/contratos_encerramento.py`) abre um diálogo com a vistoria de devolução, danos descontados da caução e uma
prévia (caução a devolver, excedente cobrado, cobranças canceladas) recalculada pelo servidor ao mudar a data ou os
danos. Regras puras em `src/domain/contratos_lista.py`, `formulario_contrato.py` e `encerramento.py`. Fotos da
vistoria continuam sendo anexadas na página Vistorias (como no Streamlit).

**Fase 3, andamento: Cobranças concluída (07/10/2026).** Abas Hoje, Atrasadas, Próximos 7 dias e Pagas com contagem
e URL própria (`?aba=`), resumo de atraso no cabeçalho, encargos por cobrança atrasada e paginação de 10 em 10
(`rotas/cobrancas.py`, `templates/cobrancas/`; regras puras em `src/domain/cobrancas_lista.py`). **Registrar pagamento**
(`rotas/cobrancas_pagamento.py`) abre em diálogo pelo HTMX e também como página sem JavaScript (é para onde o "Pagar" do
Dashboard leva): a prévia dos encargos é recalculada pelo servidor quando a data muda, a validação é por campo
(`src/domain/formulario_pagamento.py`: principal > 0 e <= saldo) e a gravação leva `chave_operacao`, então reenviar o
mesmo formulário não lança o pagamento duas vezes. **Mensagem de cobrança** (`rotas/cobrancas_mensagem.py`) mostra o
texto pronto para o WhatsApp com botão de copiar (`data-copiar` em `static/js/app.js`; a CSP não aceita script inline).
**Cancelar cobrança (12/11/2026).** Em Cobranças, o botão **Cancelar** (abas Hoje, Atrasadas e Próximos 7 dias) abre um diálogo
que pede o **motivo** (3 a 200 caracteres) e, sem JavaScript, o mesmo formulário abre como página (`rotas/cobrancas_cancelamento.py`).
Regra confirmada com o dono: só cobrança em aberto **e sem nenhum pagamento registrado** pode ser cancelada (`src/domain/cancelamento_cobranca.py`);
com pagamento, parcial que seja, o botão some e o estorno continua sendo feito no banco. Cancelada, a cobrança sai da dívida, das listas e dos avisos de WhatsApp
e não é gerada de novo. A gravação é a RPC `rpc_cancelar_cobranca` (migration `20261112140000_cancelar_cobranca.sql`, que acrescenta
`cobrancas.motivo_cancelamento` e `cancelada_em`; só o dono; roteiro `supabase/verificar_cancelar_cobranca.sql`, só em dev, termina em ROLLBACK).
**Fase 3, andamento: Manutenção concluída (07/10/2026).** Abas Alertas, Histórico e Catálogo; filtros, busca e
paginação; registro com itens do plano, peças adicionais, prévia de custos e idempotência; conclusão e cancelamento
de serviços abertos; cadastro, edição e inativação do catálogo. Diálogos têm alternativa sem JavaScript e validação
por campo. Homologada no banco de desenvolvimento e em 320, 390 e 1440 px; 981 testes passaram.

**Fase 3, andamento: Vistorias concluída (08/10/2026).** Lista (filtro por tipo, busca, paginação) e comparação entrega x
devolução com checklist e galeria de fotos por URL assinada (o CSP libera em `img-src` só a origem do Supabase); registro em
duas etapas, em diálogo e em página sem JavaScript, com até 10 fotos de 10 MB (validadas por extensão, tamanho e formato
antes de gravar). Adicionar fotos depois do registro ficou de fora por decisão do proprietário.
**Documentos:** lista com situação, busca por placa e comprovante por link assinado na hora do clique; novo, editar e
regularizar (com comprovante opcional e o cadastro do ano seguinte). **Relatórios:** quatro abas com período na URL, barras
em SVG e exportação CSV e Excel dos mesmos dados da tabela. **Configurações:** encargos, alertas e backup manual (ZIP
baixado por POST, só o dono). **Portal do Locatário** (`rotas/portal.py`): o locatário vê só o contrato ativo dele,
reporta a troca de óleo com a foto do painel e a da nota fiscal e troca a própria senha (`ServicoAutenticacao.alterar_senha`,
PUT em `/auth/v1/user` com o token dele). O contrato do formulário é sempre procurado entre os que a RPC devolve para o
locatário, e ele recebe 403 em todas as telas do dono. Homologadas no banco de desenvolvimento e em 320, 390 e 1440 px;
a suíte inteira passa (1168 testes, em 08/10/2026; os de Cobranças usam relógio congelado em 07/10/2026).

**Recarga automática resolvida (08/10/2026):** em desenvolvimento o armazém de sessões espelha as sessões no arquivo
`.sessoes_dev.json` (ignorado pelo git; só `executar_web.py` o configura, por `LOCACAO_SESSOES_ARQUIVO`, e só vale com
`LOCACAO_AMBIENTE=dev`), então salvar um `.py` reinicia o servidor sem derrubar o login. A recarga é do próprio
`executar_web.py` (o servidor roda como processo filho, reiniciado a cada `.py` salvo em `src/`), e não do `--reload` do
uvicorn, que no Windows manda Ctrl+C ao console e trava quando não há console (preview do Claude). Em produção nada vai a disco.

**Fase 4 concluída** (branch `fase-4-e2e-e-desligamento`; plano em `Arquivos/Analise_Migracao_Frontend.md`).
Partes A (núcleo sem Streamlit), B (suíte Playwright no app novo, ver `e2e/README.md`), C (CI do app novo), D (revisão de segurança:
`Arquivos/Revisao_Seguranca.md`), E (homologação com o proprietário: `Arquivos/homologacao/Roteiro_Homologacao_Manual.md`) e F (remoção do Streamlit:
`app.py`, `pages/`, `src/ui/`, `src/auth.py`, os testes de tela e as dependências `streamlit`, `streamlit-cookies-controller`, `pandas`,
`plotly` e `watchdog`).

**Fase 5 (deploy) publicada em `https://lamotos.duckdns.org` (verificada em 20/10/2026):** `Dockerfile`, `.dockerignore`, dependências de
produção separadas (`requirements.txt`; testes em `requirements-dev.txt`) e job `deploy` na CI (passo a passo em `Arquivos/Deploy_VPS.md`).
Confirmado: DNS (DuckDNS), `ufw` só com 22, 80 e 443, `unattended-upgrades` ativo, SSH só por chave, app no Coolify (Auto Deploy e webhook
desligados, limite de memória), `FORWARDED_ALLOW_IPS` restrito ao IP do Traefik, segredos do GitHub, migrations aplicadas no Supabase de
produção, `/saude`, HSTS/CSP, HTTP→HTTPS, `/componentes` com 404, login e portal do locatário, e monitor UptimeRobot em `/saude`.
Lighthouse medido em 26/10/2026 no app publicado (login, Dashboard, Cobranças, Motos e ficha: desempenho 89–100, acessibilidade 98–100, boas práticas 100, CLS ≤ 0,023; detalhes na seção 10 de `Arquivos/interface/Design_UI.md`).
Backup do Supabase: manual semanal (decisão de 29/10/2026; ver `Arquivos/Deploy_VPS.md`, seção 8). Pendente: roteiro de homologação manual no app publicado.

## Plano de UI/UX no Streamlit: etapas 8 e 9

Robustez visual (Etapa 8 do plano de UI/UX, feita ainda no Streamlit): sem `nth-child` e com pilhas de fonte com fallback do sistema; as fontes são locais (`static/fontes/`, declaradas em `src/web/estilos/app.css`). O Lighthouse foi medido depois, já no app novo (seção 10 do `Arquivos/interface/Design_UI.md`).

Homologação (Etapa 9 do plano de UI/UX): a suíte `e2e/` agora audita acessibilidade com axe-core (crítico/grave reprovam em `--e2e-estrito`), percorre as páginas só com teclado, testa zoom 200%, reflow a 320 px, texto a 200%, espaçamento WCAG, paisagem e rede/CPU reduzidas, e compara capturas com uma referência (`--atualizar-referencia`, `--tolerancia-visual`). `.github/workflows/ci.yml` roda `pytest` e o e2e do login em Chromium, Chromium móvel, Firefox e WebKit. O contraste dos tokens é protegido por `tests/test_contraste_tokens.py`. Resultado, exceções e pendências: seção 11 de `Arquivos/interface/Design_UI.md`. Falta o que só você pode fazer: gravar os 10 fluxos no banco de dev e testar em aparelhos reais (`Arquivos/homologacao/Roteiro_Homologacao_Manual.md`).

## Implementação inicial e reconstrução das telas (até 06/10/2026, Streamlit)

As telas das fases 1 a 7 estão implementadas: cadastros, contratos com vistorias,
cobranças, manutenção, documentos, Dashboard, relatórios, configurações e backup.
As regras existentes foram complementadas com transações para entrega/devolução,
conclusão de manutenção, plano automático de motos e proteção de pagamentos.

Revisão de fidelidade visual ao `Arquivos/interface/Design_UI.md` (22/09/2026): paleta de
status corrigida para os tokens exatos do documento, chip de placa em mono no
padrão do plano, selos circulares tracejados para alertas (Dashboard e
Manutenção), barra de ocupação segmentada substituindo a barra padrão do
Streamlit e assistente em 4 etapas (Cliente, Moto, Condições, Vistoria de
entrega) na criação de contrato. O painel autenticado agora oferece modo escuro
na barra lateral — automático por padrão (acompanha o tema do sistema/navegador),
com o toggle manual sobrepondo a escolha e o botão "Usar tema do sistema" para voltar
ao automático — com paleta própria (fundos em camadas e texto claro com contraste
mínimo de 4,5:1) para cartões, tabelas, formulários, abas e alertas. As cores inline
dos módulos são remapeadas por seletores sobre o `style` normalizado pelo navegador
(`color: rgb(...)`), não pelo hexadecimal escrito no código.
A tela de login foi validada em viewport mobile de 390 × 844 px; a validação
mobile autenticada continua dependendo do acesso ao ambiente de homologação.

Reconstrução do Dashboard (22/09/2026), conferida linha a linha contra o
artboard `Main.dc.html`: faixa de instrumentos como um único painel com quatro
seções (frota com barra segmentada, recebido no mês com barra de progresso,
em atraso, manutenção no mês), cartão "Hoje" com ação real de registrar
pagamento (leva à página Cobranças com a cobrança pré-selecionada) e cartão
"Alertas" único combinando manutenção, documentos e CNH com os selos
circulares tracejados de 40px do mockup. `app.py` passou a usar
`st.navigation`/`st.Page` para eliminar a entrada duplicada "app" da barra
lateral, e o rodapé da barra lateral (avatar, nome, botão Sair) segue o
padrão visual do mockup. As demais páginas ainda não foram revisadas contra
seus artboards — trabalho em andamento, uma página por vez.

Reconstrução de Motos (22/09/2026), conferida contra `Motos.dc.html` e
`MotoFicha.dc.html`: lista com pílulas de filtro por status, busca, chip de
placa mono e paginação de 7 por página; cadastro/edição movidos para modais
(`st.dialog`), como pedem os demais formulários de passo único do plano; a
ficha da moto virou uma visão própria (navegação `‹ Motos` / `→` na lista,
sem recarregar página) com faixa de dados rápidos e 6 abas — Resumo (contrato
ativo, dados da moto, quilometragem), Plano de manutenção, Histórico,
Documentos (com ação "Regularizar"), Contratos e Financeiro (receita, custos
e custo por km). Novos componentes reutilizáveis em `componentes.py`:
`chip_placa`, `selo_situacao` e `tabela_html`. Corrigido também um bug
anterior: as classes CSS `.rotulo`/`.mono`/`.campo` usadas no HTML injetado
do Dashboard não tinham regra correspondente no tema global — só o seletor de
tag (`h1,h2,h3`) pegava por acidente; várias leituras em mono no Dashboard
podiam não estar com a fonte certa.

Correções complementares (22/09/2026): as fichas de Moto e Cliente abrem
diretamente o contrato selecionado; o registro de manutenção aceita várias
peças ou serviços livres numa tabela com linhas adicionáveis e removíveis; a
ficha de Cliente escapa dados cadastrados antes de inseri-los em HTML, carrega
históricos financeiros em lote e mantém todos os cálculos monetários em
`Decimal`.

Reconstrução de Vistorias (23/09/2026), conferida contra `Vistorias.dc.html` e
`VistoriaComparacao.dc.html`: lista de todas as vistorias (mais recentes
primeiro) com pílulas Todas/Entrega/Devolução, busca por cliente ou placa,
paginação, chip de placa, combustível e avarias em vermelho. O registro virou
modal (só oferece contratos e tipos ainda pendentes, data não anterior ao início
do contrato, checklist em duas colunas, itens adicionais e envio de várias fotos;
falha no envio de foto não desfaz a vistoria, apenas avisa). A seta da linha abre
a comparação entrega × devolução lado a lado, com faixa de resumo (período, km
rodados, avarias na devolução), itens que mudaram destacados em amarelo, fotos
por URL assinada e "Adicionar fotos" em cada lado. A lógica pura (rótulos,
ordem do checklist, contagem de avarias, km rodados, tipos pendentes e o
instante gravado no fuso America/Sao_Paulo) ficou em `src/domain/vistorias.py`,
com testes; a tela está em `src/ui/vistorias.py`. O formulário usado pelo
assistente e pelo encerramento de contratos (`campos`/`preparar`) não mudou.

Reconstrução de Manutenção (23/09/2026), conferida contra `Manutencao.dc.html`:
cabeçalho com contagem de vencidas/próximas e botão "Registrar manutenção",
3 abas — Alertas (pílulas Todas/Vencidas/Próximas, chip de placa, restante em
vermelho quando negativo), Histórico (filtro por tipo, busca por moto/oficina,
paginação e ação ✓ para concluir/cancelar manutenções abertas) e Catálogo
(interruptor de ativo, edição por ícone). O registro virou modal com prévia ao
vivo de custo de peças e total; a lógica está em `src/ui/manutencao.py`.

Reconstrução de Clientes (22/09/2026), conferida contra `Clientes.dc.html` e
`ClienteFicha.dc.html`: lista com pílulas de filtro por status, busca por
nome/CPF, avatar com inicial (grafite-900 quando ativo, grafite-500 quando
não), selo de validade da CNH por cliente (novo `src/domain/cnh_regras.py`,
com testes, pois a view `vw_alertas_cnh` só alerta clientes com contrato
ativo — a lista mostra a validade de todos) e moto atual via chip de placa;
cadastro/edição em modal. Ficha com faixa de dados rápidos e 3 abas — Resumo
(contrato ativo, dados pessoais, situação financeira), Contratos e
Pagamentos. Corrigida uma inconsistência de paleta encontrada nesta revisão:
"ativo" é neutro para contrato (confirmado em `MotoFicha`/`ClienteFicha`),
mas verde para cliente — os dois usos agora têm chaves de situação
diferentes (`ativo` vs `ativo_cliente`) na paleta compartilhada.

Reconstrução de Contratos (23/09/2026), conferida contra `Contratos.dc.html`,
`ContratoNovo.dc.html` e `ContratoFicha.dc.html`: lista com pílulas de filtro
(Ativo por padrão), busca por cliente/placa e linhas de contratos não ativos
esmaecidas; assistente em 4 etapas (Cliente, Moto, Condições, Confirmar) com
cartões selecionáveis (cliente bloqueado/inativo aparece desabilitado, "já
aluga X" como aviso), periodicidade em pílulas e etapa final com resumo,
prévia da agenda e a vistoria de entrega exigida pela Fase 5; ficha com
faixa de dados, abas Cobranças/Vistorias/Manutenções e encerramento em
modal. O contrato é por **prazo indeterminado** por padrão (decisão de negócio,
seção 14.4 do plano): o assistente começa com "Prazo indeterminado" marcado e a
periodicidade **semanal**; desmarcar mostra o "Fim previsto" para o caso de data final
combinada. Sem data final a prévia mostra só os 30 primeiros dias e as cobranças
seguintes são geradas por `rpc_gerar_cobrancas_pendentes` enquanto o contrato estiver ativo.
No encerramento o dono informa os **danos**, que são descontados da caução recebida
(`src/domain/caucao.py`, espelhado na RPC): caução R$ 1.000 − dano R$ 300 = devolver
R$ 700; dano acima da caução zera a devolução e gera uma cobrança de dano com o excedente. O diálogo mostra as avarias anotadas na vistoria de devolução como base para o valor dos danos.

Reconstrução de Cobranças (23/09/2026), conferida contra `Cobrancas.dc.html`:
subtítulo com total em atraso e nº de clientes; abas Hoje, Atrasadas, Próximos 7
dias e Pagas (com contagem); Atrasadas mostra atraso, original, encargos e total;
ações por linha: mensagem de cobrança para copiar (popover) e registrar
pagamento em diálogo, com multa e adicional diário recalculados ao mudar a data. O pagamento
mantém principal e "multa e adicional" em campos separados (como grava a tabela
`pagamentos`), em vez do campo único "Valor a pagar" do mockup. A aba Pagas
mostra as 30 mais recentes. Regras de abas/resumo/mensagem em
`src/domain/painel_cobrancas.py`, testadas em `tests/test_painel_cobrancas.py`.

Reconstrução de Documentos (23/09/2026), conferida contra `Documentos.dc.html`:
a página deixou de ser um seletor por moto e passou a listar os documentos de
toda a frota (Moto, Tipo, Referência, Vencimento, Valor, Situação), com subtítulo
de vencidos/a vencer, pílulas Todos/Vencido/A vencer/Em dia com contagem, busca
por placa e paginação de 10. Novo documento e regularizar são diálogos; as ações
por linha são ver comprovante (URL assinada de 5 minutos), editar e regularizar.
A situação vem de `situacao_documento` em `src/domain/documentos.py` (mesma regra
da view `vw_alertas_documentos`, testada em `tests/test_documentos.py`); documento
regularizado aparece como "Regularizado" e conta em "Em dia". Diferenças em
relação ao mockup: há um campo "Descrição" (é ele que alimenta a coluna
Referência, ex.: apólice), o botão de editar (o mockup não previa edição) e, ao
regularizar, o "documento do ano seguinte" abre o cadastro já preenchido em vez
de criar direto, porque `vencimento` é obrigatório no banco.

Reconstrução de Relatórios (23/09/2026), conferida contra `Relatorios.dc.html`:
subtítulo com o período, filtros De/Até e quatro abas — Resultado por moto,
Custo de manutenção (pílulas Por moto/Por modelo, esta com total e média por
moto), Inadimplência (total em atraso, % da carteira do mês, clientes atrasados
e valor com encargos por parcela) e Fluxo de caixa (mês corrente marcado como
parcial) — com barras proporcionais em HTML/CSS e exportação CSV/Excel por aba,
com os mesmos dados da tabela. **Decisão a confirmar:** o mockup não define
"% da carteira do mês"; foi adotado total em atraso ÷ previsto do mês (parcelas
sem caução nem canceladas que vencem no mês, o mesmo "previsto" do Dashboard).
Cálculos em `src/domain/relatorios.py`, testados em
`tests/test_relatorios_dominio.py`.

Reconstrução de Configurações (23/09/2026), conferida contra `Configuracoes.dc.html`:
quatro cartões em largura total (até 25/09/2026 eram de 780px) — Encargos por atraso (multa de atraso e adicional por dia, em reais,
com exemplo calculado: locação de R$ 500,00 vencida há 5 dias), Alertas de manutenção,
Alertas de documentos e CNH e Backup manual (ZIP de CSVs) — e botão "Salvar
alterações" no cabeçalho. Valores em reais com até duas casas, não negativos; demais
campos, inteiros não negativos; erros aparecem em português sem gravar nada.
O backup é gerado em dois passos (Gerar → Baixar) para não consultar as 14
tabelas a cada interação. **Decisão a confirmar:** o mockup mostra "Último backup"
com data/hora, mas o schema não guarda isso; a tela informa apenas o backup gerado
na sessão atual. O exemplo usa os valores já salvos (o formulário só grava ao salvar).
Validação em `src/domain/configuracoes.py`, testada em `tests/test_configuracoes.py`.

Rearranjo de elementos em 25/09/2026 (só interface, sem regra de negócio): na ficha do
cliente, o botão "Ver contrato →" passou para o cabeçalho do cartão Contrato ativo e
"Dados pessoais" ocupa a largura total em grade de 3 colunas (2 abaixo de 1100px, 1 abaixo
de 640px), sem quebrar CPF, CNH e e-mail no meio; o ícone de "Copiar mensagem de cobrança"
fica centralizado no botão; as colunas de valor de Cobranças > Pagas, Manutenção > Histórico
e Documentos ficam alinhadas à esquerda, como o cabeçalho (exceção deliberada à regra
"números à direita" do `Design_UI.md`); Configurações usa toda a largura da página; e os
selos de status/situação de tabelas e listas têm largura única (`--selo-largura`, 104px, nunca
maior que a coluna), com o texto centralizado.

Correção em 22/09/2026: a sessão de login ficava apenas em `st.session_state`, que o
Streamlit descarta a cada refresh completo do navegador — o usuário logado caía na
tela de login ao atualizar a página. Agora o refresh token é guardado num cookie do
navegador (`streamlit-cookies-controller`) e a sessão é restaurada automaticamente a
partir dele; um segundo cookie, renovado a cada requisição e com validade de 30
minutos, mantém a regra de expiração por inatividade (agora de 90 dias) mesmo entre refreshes.

Correção em 24/09/2026: o F5 ainda derrubava a sessão por dois motivos. (1) O login
chamava `st.rerun()` logo após pedir a gravação do cookie, e o Streamlit descartava o
componente antes de o navegador executá-lo; agora o formulário é esvaziado e a mesma
execução segue até a página, sem rerun. (2) O Supabase rotaciona o refresh token (uso
único) nas renovações automáticas do access token, e o cookie ficava com um token já
consumido; `sincronizar_refresh_token_cookie()` (`src/db.py`), chamada a cada execução
em `require_login()`, regrava o cookie sempre que o token muda. Testes em
`tests/test_sessao_cookie.py`.

Validação local em 21/09/2026:

- Testes pytest de regras, exportação, paginação, login e telas com serviços simulados.
- Todas as migrations então existentes executadas em PostgreSQL embarcado (PGlite 0.5.8).
- Roteiro `supabase/verificar_fluxos.sql` executado com rollback: contrato duplicado,
  pagamento parcial/total, preservação da parcela parcialmente paga no encerramento,
  cancelamento de futuras sem pagamento, vistorias, plano e conclusão de manutenção,
  custo total e resultado financeiro.
- `seed_demo.sql` executado duas vezes, sem duplicar o cenário.

**Validação em produção (22 e 23/09/2026):** as 13 migrations estão aplicadas no
Supabase de destino (as 7 que ficaram pendentes por um tempo foram aplicadas
manualmente no SQL Editor; o PostgREST só reconheceu os objetos novos depois do
restart do projeto). Login do dono confirmado: as permissões do papel
`authenticated` (`20260921154000_permissoes_authenticated.sql`) e a RLS restrita
ao UUID do dono (`20260922000000_restringe_rls_ao_dono.sql`) funcionam — o
Dashboard carrega sem erro de permissão. A RPC `rpc_finalizar_manutencao` passou
a receber `payload jsonb` (`20260922010000_finalizar_manutencao_payload_jsonb.sql`)
e o roteiro `supabase/verificar_fluxos.sql` foi executado em produção (23/09) sem
falhas; ele termina em `ROLLBACK`, então não deixa dados.

**Aceite externo:** uploads e URLs assinadas do Supabase Storage validados em produção em 26/10/2026 (ver a seção 7 de
`Arquivos/homologacao/Roteiro_Homologacao_Manual.md`). O bucket `trocas_oleo` do portal do locatário também foi validado no mesmo dia. O roteiro de aceite (fluxos 1 a 10) foi executado no app publicado em 26/10/2026, com achados menores listados no Roteiro de homologação. A rodada no celular (POCO M6 Pro) foi feita em 27/10/2026 e gerou a correção das fotos da entrega e da câmera. Ainda pendente:
conferir a câmera no aparelho depois do deploy e revisar no Firefox no aplicativo publicado. O teste local não valida Supabase Storage, infraestrutura
ou publicação. Nenhuma fase é declarada homologada apenas com base nas telas e testes isolados.

## Migrations da atualização de instalações antigas (setembro e outubro/2026)

Lista que ficava no passo «aplique as migrations pendentes» do README. A relação completa está em `supabase/migrations/`.

- `20260921150000_cadastro_moto.sql`: plano e histórico iniciais atômicos, km não regride.
- `20260921151000_fluxos_contratos.sql`: contratos com vistorias e validação de pagamentos.
- `20260921152000_finalizar_manutencao.sql`: conclusão/cancelamento de manutenção aberta.
- `20260921153000_resultado_km.sql`: distância registrada e custo por km na view.
- `20260921154000_permissoes_authenticated.sql`: permissões do papel `authenticated` (a RLS continua decidindo as linhas).
- `20260922000000_restringe_rls_ao_dono.sql`: RLS e Storage só para o dono (ajuste o UUID em `is_dono()` antes de aplicar). A migration `20261105120000_administradores.sql` passa o acesso para a tabela `administradores` (veja "Administradores").
- `20260922010000_finalizar_manutencao_payload_jsonb.sql`: `rpc_finalizar_manutencao` passa a receber `payload jsonb`.
- `20260928120000_portal_locatario.sql`: portal do locatário (Fase 7) — vínculo `clientes.auth_user_id`, tabela `trocas_oleo`, cobrança `multa_manutencao`, multa fixa em `configuracoes`, RPCs e bucket `trocas_oleo`. Veja "Portal do locatário" abaixo.
- `20261002120000_idempotencia_operacoes.sql`: coluna `chave_operacao` e índice único em `pagamentos`, `manutencoes`, `documentos_moto` e `historico_km`, e `rpc_registrar_manutencao` passa a devolver o resultado do primeiro envio quando a chave se repete (Etapa 7 do plano de UI/UX). Rode `supabase/verificar_fluxos.sql` no projeto de homologação depois de aplicar.
- `20261005120000_encargos_fixos.sql`: encargo de atraso fixo (decisão de negócio, seção 14.1 do plano) — `configuracoes` ganha `multa_atraso_valor` (R$ 15,00) e `encargo_diario_valor` (R$ 7,00) e perde `multa_atraso_percentual`, `juros_mensal_percentual` e `carencia_dias`. **Aplique antes de publicar esta versão do app**, que já não lê as colunas antigas.
- `20261005130000_contrato_indeterminado.sql`: `rpc_criar_contrato_com_vistoria` deixa de exigir `data_fim_prevista` (contrato por prazo indeterminado, seção 14.4 do plano).
- `20261005140000_caucao_danos.sql`: danos descontados da caução no encerramento (seção 14.3) — `contratos` ganha `caucao_desconto_danos`, `caucao_valor_devolvido` e `descricao_danos`; `rpc_encerrar_contrato` e `rpc_encerrar_contrato_com_vistoria` trocam `p_caucao_devolvida` por `p_valor_danos` e `p_descricao_danos` (as versões antigas são removidas). **Aplique antes de publicar esta versão do app.**
- `20261005150000_manutencao_faixa_km.sql`: faixa de km nos itens de manutenção (seção 14.5) — `itens_manutencao` e `moto_plano_manutencao` ganham `intervalo_minimo_km` (início do alerta; `intervalo_km` continua sendo o máximo, em que o item vence), a view `vw_alertas_manutencao` é recriada e o catálogo padrão passa a ter "Kit de tração" e "Patins de freio" de 3.000 a 5.000 km (renomeia os itens genéricos antigos só se ainda estiverem no valor original).
- `20261005160000_receita_caucao_retida.sql`: a parte da caução retida para danos (`contratos.caucao_desconto_danos`) passa a contar como receita da moto em `vw_resultado_moto`, como já faz `domain/relatorios.py` nos relatórios (seção 14.3).
