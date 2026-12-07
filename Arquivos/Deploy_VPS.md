# Guia de implantação na VPS (Fase 5)

Controle_Locacao como segundo aplicativo do **Coolify** na VPS KingHost (a mesma do cell-pag). O Traefik do Coolify faz o
proxy e o HTTPS; banco, Auth e Storage continuam no Supabase. Decisões: `Analise_Migracao_Frontend.md` seção 10.1.
Requisitos de segurança: `Revisao_Seguranca.md`, seção "Requisitos para o deploy".

> **Estado (20/10/2026):** o app está no ar em `https://lamotos.duckdns.org`. O proprietário confirmou as seções 1 a 7 (DNS,
> firewall e atualizações automáticas, Coolify, `FORWARDED_ALLOW_IPS` restrito ao Traefik, CI/CD, migrations e verificação
> pós-deploy) e criou o monitor UptimeRobot da seção 8. Backup do Supabase decidido em 29/10/2026: manual semanal (seção 8).

## 0. O que o repositório já traz

| Item | Onde | Observação |
|---|---|---|
| Imagem | `Dockerfile` | `python:3.15-slim`, usuário `locacao` (uid 10001), `HEALTHCHECK` em `/saude`, só `src/` e `static/` |
| Dependências | `requirements.txt` | Só produção. Testes: `requirements-dev.txt` (não entra na imagem) |
| Comando | `CMD` do Dockerfile | `uvicorn --factory src.web.app:criar_app --workers 1 --proxy-headers --forwarded-allow-ips "$FORWARDED_ALLOW_IPS"` |
| Ambiente | `LOCACAO_AMBIENTE=producao` na imagem | Nunca `dev` (liga `/componentes` e o espelho de sessões em arquivo) |
| CI/CD | job `deploy` em `.github/workflows/ci.yml` | Só no push para a `main`, depois do `pytest` verde (Python 3.15 e 3.14) |

## 1. DNS (DuckDNS)

1. Em duckdns.org, crie o subdomínio `SEU-SUBDOMINIO` (fica `SEU-SUBDOMINIO.duckdns.org`).
2. Aponte para o **IP público da VPS** (campo *current ip*).
3. Confira: `nslookup SEU-SUBDOMINIO.duckdns.org` deve devolver o IP da VPS.

## 2. Firewall e sistema operacional (na VPS, por SSH)

```bash
sudo ufw status verbose
sudo ufw allow 22/tcp && sudo ufw allow 80/tcp && sudo ufw allow 443/tcp
sudo ufw enable        # confirme que a sessão SSH atual continua aberta antes de sair dela
```

- Só 22 (SSH com chave, sem senha), 80 e 443 abertas. Não abra a 8000: o app só deve ser alcançado pelo Traefik.
- Atualizações automáticas de segurança (Ubuntu):

```bash
sudo apt update && sudo apt install -y unattended-upgrades
sudo dpkg-reconfigure -plow unattended-upgrades
systemctl status unattended-upgrades --no-pager
```

- Rotina periódica (não há verificação automática de CVE nem de imagens): `pip list --outdated` no repositório e rebuild
  mensal da imagem para pegar correções da base `python:3.15-slim`.

## 3. Medição de memória ANTES do primeiro build

A VPS tem ~3,8 GiB e já hospeda o cell-pag e a Evolution API. O `pip install` do build roda na própria VPS.

```bash
free -h
docker stats --no-stream
```

Anote os valores (referência de 05/10/2026: 2,4 GiB disponíveis; swap de 1 GiB quase intocado). Se o disponível estiver
abaixo de ~1 GiB, **não** faça o build agora.

## 4. Criar o aplicativo no Coolify

1. **Projects → (projeto) → + New → Application → Public/Private Repository (GitHub)**; escolha o repositório e a branch `main`.
2. **Build Pack: Dockerfile**; Dockerfile location `/Dockerfile`.
3. **Ports Exposes: `8000`**. Não configure *Ports Mappings* (nada publicado no host: só o Traefik alcança o contêiner).
4. **Domains:** `https://SEU-SUBDOMINIO.duckdns.org` (o Traefik emite o certificado Let's Encrypt).
5. **Auto Deploy: desligado** e **sem webhook do GitHub**. O único gatilho é o job `deploy` da CI (seção 6); com os dois
   ligados haveria deploy sem esperar o `pytest`.
6. **Health Check:** o do Dockerfile (`/saude`) basta; se o Coolify pedir, use caminho `/saude`, porta `8000`.
7. **Restart:** `unless-stopped` (padrão do Coolify). Em *Resource limits* sugere-se **memória 384 MB** para o app não
   afetar o cell-pag.

### Variáveis de ambiente (aba Environment Variables)

Marque **todas** como *Runtime only* (não entram no build) e não marque *Is Build Variable*.

| Variável | Valor | Obrigatória |
|---|---|---|
| `SUPABASE_URL` | URL do projeto Supabase **de produção** | Sim |
| `SUPABASE_ANON_KEY` | chave anon (`sb_publishable_…` ou JWT anon) de produção | Sim |
| `SESSAO_CHAVE` | chave Fernet que cifra o cookie `lembrar` (sessão de 90 dias sobrevive a deploys). Gere com `python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"`. Sem ela, deploy derruba o login de todos | Sim (recomendada) |
| `CONECTOR_CHAVE` | chave Fernet dos tokens do conector do claude.ai (gere como a `SESSAO_CHAVE`, **outra** chave). Sem ela o conector fica desligado (rotas `/mcp` e `/oauth/*` dão 404). Trocar revoga todos os tokens | Só para usar o conector |
| `SERVICO_CONECTOR_EMAIL` e `SERVICO_CONECTOR_SENHA` | usuário de serviço do conector (criado em Authentication > Users com "Auto Confirm User" e registrado em `servico_conector`). Sem eles, só o `ping` do conector funciona. **Nunca** use a `service_role` | Para o chat gravar |
| `CONECTOR_URL_BASE` | endereço público do app, sem barra final (ex.: `https://SEU-SUBDOMINIO.duckdns.org`) | Com o conector |
| `FORWARDED_ALLOW_IPS` | IP do Traefik (ver "Restringir o proxy confiável"). Sem ela, a imagem usa `10.0.0.0/8,172.16.0.0/12,192.168.0.0/16` (provisório) | Sim, após o 1º deploy |
| `SUPORTE_WHATSAPP` | número com DDI/DDD (ex.: `5588999999999`) ou link `wa.me` pronto, para o botão "Falar no WhatsApp" na tela de Ajuda. Sem ela, o botão não aparece | Não |

Regras: **nunca** `service_role`; **nunca** definir `LOCACAO_AMBIENTE=dev` nem `LOCACAO_SESSOES_ARQUIVO`; nada de `.env` na
VPS. O app não exige outras variáveis. **Nunca** troque `SESSAO_CHAVE` sem necessidade: todos precisariam entrar de novo.

### Restringir o proxy confiável ao IP do Traefik (obrigatório após o primeiro deploy)

Decisão do proprietário (14/10/2026): o app só confia nos cabeçalhos `X-Forwarded-*` vindos do Traefik. O IP dele só existe
na VPS, por isso não vai no repositório: a imagem sobe com a faixa privada do Docker como valor **provisório** e você o
troca por um IP fixo assim que o Traefik estiver de pé (provisório = outro contêiner da mesma rede poderia forjar IP e HTTPS).

1. Na VPS, descubra o IP do Traefik na rede que ele compartilha com o app:

```bash
docker inspect coolify-proxy --format '{{range $n,$c := .NetworkSettings.Networks}}{{$n}} {{$c.IPAddress}}{{"
"}}{{end}}'
docker network inspect coolify --format '{{range .Containers}}{{.Name}} {{.IPv4Address}}{{"
"}}{{end}}'
```

2. No Coolify, aplicativo → Environment Variables: `FORWARDED_ALLOW_IPS` = esse IP **sem máscara** (ex.: `10.0.1.2`),
   *Runtime only*. Salve e faça **Restart** (não precisa de build).
3. Confirme pela seção 7, itens 2, 4 e 8 (HSTS presente, cookie `Secure`, IP real do cliente nos logs).
4. Se o contêiner do proxy for recriado (atualização do Coolify, reinício da VPS), o IP pode mudar. Sintoma: sem HSTS, cookie
   sem `Secure` e todos os acessos com o mesmo IP nos logs. Correção: repetir os passos 1 e 2. Para tolerar essa troca sem
   abrir para a internet, use a sub-rede da rede `coolify` (`docker network inspect coolify --format '{{(index .IPAM.Config 0).Subnet}}'`),
   que é mais ampla (inclui os outros contêineres da rede) mas ainda exclui a internet.

## 5. Primeiro build

1. Em outro terminal da VPS: `watch -n 5 free -h`.
2. No Coolify, **Deploy**. Acompanhe os logs; o status deve ficar *Running (healthy)*.
3. Depois: `free -h` e `docker stats --no-stream`. Estimativa do app: 100 a 150 MiB. Compare com a seção 3 e anote no
   plano (10.1). Se o uso total passar de ~70%, avaliar o plano de 8 GB.
4. Conferir em repouso o contêiner `coolify` (pico de CPU visto em 05/10/2026).

## 6. CI/CD: deploy só com o pytest verde

O job `deploy` (em `.github/workflows/ci.yml`) roda **só no push para a `main`** e **só se `testes-python` passar** (3.15 e
3.14). Ele chama a API do Coolify.

### No Coolify

1. **Keys & Tokens → API tokens →** crie um token com permissão de **deploy** (e leitura) e copie-o (aparece uma vez).
2. Se a API estiver desligada: **Settings → Advanced → API Access → habilitar**.
3. Copie o **UUID** do aplicativo (URL da página do aplicativo ou aba *General*).

### No GitHub

1. **Settings → Environments → New environment** chamado `producao` (opcional: *Required reviewers* para exigir aprovação
   antes de cada deploy).
2. **Settings → Secrets and variables → Actions → New repository secret** (ou segredos do environment):
   - `COOLIFY_URL`: endereço do painel, sem barra final (ex.: `https://coolify.exemplo.com`);
   - `COOLIFY_TOKEN`: o token de API;
   - `COOLIFY_APP_UUID`: o UUID do aplicativo.
3. **Settings → Branches →** regra na `main` exigindo o check `testes-python` antes de mesclar (opcional, reforça o fluxo).

### Fluxo e reversão

- Merge na `main` → CI roda → `testes-python` verde → job `deploy` pede o deploy → Coolify faz o build e troca o contêiner
  apenas se o healthcheck passar. O job só confirma que o **pedido foi aceito**; o resultado do build fica em *Deployments*.
- Se o `pytest` falhar, o job `deploy` é pulado e a versão anterior continua no ar.
- **Reverter:** Coolify → aplicativo → **Deployments** → escolha o deploy anterior bom → **Rollback/Redeploy**. Depois corrija
  na `main` (um novo push dispara novo deploy, então reverta o commit com problema com `git revert` para a próxima
  publicação não trazer o defeito de volta).
- Deploy manual de emergência: **Redeploy** no Coolify (não passa pela CI).

### Migrations do banco e deploy (regra do proprietário, 16/10/2026)

O deploy e o rollback do Coolify trocam só o contêiner; **o banco do Supabase não volta junto**. Por isso:

1. **Aplique a migration em produção ANTES de mesclar** o PR que a usa (SQL Editor do projeto de produção ou CLI).
2. Toda migration deve ser **compatível com a versão anterior do app** (adicionar coluna/função/tabela, nunca renomear ou
   remover algo que o app em produção ainda use). Mudança incompatível é feita em duas etapas: primeiro uma versão do app
   que aceita os dois formatos, depois a migration que remove o antigo.
3. Se um deploy precisar de rollback, o app anterior continua funcionando com o banco já migrado (garantido pelo item 2).
4. Registre no PR qual migration foi aplicada em produção e quando.
5. Escreva a migration **idempotente** (`add column if not exists`, `create ... if not exists`, `drop ... if exists`,
   `create or replace`): como ela é aplicada à mão antes do merge (item 1), a integração Supabase ↔ GitHub a executa de
   novo na `main` e, sem isso, o check "Supabase Preview" falha (foi o caso da `20261117120000_dados_do_contrato.sql`).
   Se uma migration não idempotente já falhou assim, marque-a como aplicada com
   `supabase migration repair --status applied <versão>`.

> **Atenção:** a migration `20260922000000_restringe_rls_ao_dono.sql` fixa o UUID do dono de **produção**
> (`is_dono()`). Nunca a aplique em um projeto cujo usuário tenha outro UUID, ou o RLS bloqueia todos os dados.
> A migration `20261105120000_administradores.sql` (depois dela) lê o UUID da função e o move para a tabela `administradores`; a partir daí outros usuários
> ganham acesso inserindo o `user_id` na tabela, sem mexer em migration.

## 7. Verificação pós-deploy (com o proprietário)

1. **Saúde:** `curl -s https://SEU-SUBDOMINIO.duckdns.org/saude` → `{"status":"ok"}`.
2. **Cabeçalhos:** `curl -I https://SEU-SUBDOMINIO.duckdns.org/saude` deve mostrar `strict-transport-security: max-age=31536000`
   e `content-security-policy: default-src 'self'; …`, além de `x-frame-options: DENY` e `x-content-type-options: nosniff`.
3. **HTTP → HTTPS:** `curl -I http://SEU-SUBDOMINIO.duckdns.org/` redireciona para `https://`.
4. **Login do dono:** entre pelo navegador; em DevTools → Application → Cookies, o cookie `sessao` deve estar `Secure`,
   `HttpOnly`, `SameSite=Lax`.
5. **Portal do locatário no celular:** abra o link de acesso de um locatário de teste no celular (dados móveis, fora do Wi-Fi
   do escritório) e percorra o portal.
6. **Rotas de desenvolvimento desligadas:** `https://SEU-SUBDOMINIO.duckdns.org/componentes` deve dar **404**; no contêiner
   (`docker exec <contêiner> ls -a /app`) não deve existir `.sessoes_dev.json`.
7. **Reinício NÃO derruba a sessão (com `SESSAO_CHAVE`):** reinicie o aplicativo no Coolify; a página seguinte deve abrir já logada (o cookie `lembrar` refaz a sessão). Sem a chave, a página pede login de novo. Em DevTools, os cookies `sessao` e `lembrar` devem ter validade de 90 dias, `Secure` e `HttpOnly`. Teste também "Sair de todos os dispositivos" (menu da conta): depois dele, nem o `lembrar` guardado em outro aparelho deve entrar.
8. **IP real no limitador:** nos logs (`Logs` do aplicativo) as requisições devem mostrar o IP do cliente, não o do
   Traefik. Se aparecer sempre o mesmo IP privado, ajuste `FORWARDED_ALLOW_IPS` (seção 4).
9. **Memória:** repita `free -h` e `docker stats --no-stream` e anote.

## 8. Monitoramento e backups

- Rota `/saude` com monitor externo gratuito (UptimeRobot ou similar) avisando por e-mail se o site cair.
- Dados no Supabase: backup manual semanal, descrito abaixo («Backup do Supabase»). A VPS é ponto único de falha dos dois
  projetos; o backup do Postgres do cell-pag deve ter destino fora da VPS.
- Fuso do servidor: UTC; o app trabalha em America/Sao_Paulo.

### Backup do Supabase (decisão do proprietário, 29/10/2026: manual semanal, sem automação)

O plano gratuito do Supabase não tem backup automático nem restauração de ponto no tempo. Foram avaliados `pg_dump` agendado na CI (exige
segredos de administrador no GitHub) e o plano Pro (cerca de US$ 25 por mês); ficou o **backup manual semanal**. O risco aceito é perder até
7 dias de lançamentos se o projeto for perdido entre duas cópias.

- **Como:** Configurações > **Gerar e baixar backup** (ZIP com um CSV de cada uma das 32 tabelas, `manifesto.json` e `LEIA-ME.txt`). Confira as
  contagens do `manifesto.json` contra as listas do app.
- **Quando:** toda segunda-feira (use um lembrete recorrente na agenda). Faça com o app parado de uso: a cópia não é um snapshot transacional.
- **Onde guardar:** fora da VPS e fora do computador de uso, em pasta privada (por exemplo o Google Drive do proprietário). O ZIP tem CPF e
  telefone dos locatários: nunca no repositório, em e-mail ou em chat. Mantenha as últimas 8 cópias e apague as mais antigas.
- **O que não está no ZIP:** fotos e comprovantes dos buckets (`vistorias`, `documentos`, `trocas_oleo`), usuários e senhas do Auth, e o
  código do banco (as migrations e a RLS já estão no repositório). As fotos podem ser baixadas do painel do Supabase (Storage) uma vez por mês.
- **Efeito colateral útil:** o plano gratuito pausa o projeto depois de cerca de uma semana sem uso do banco, e o monitor `/saude` não toca no
  banco. Gerar o backup toda semana mantém o projeto ativo.
- **Restaurar (resumo):** crie um projeto novo, aplique as migrations em ordem e o `seed.sql`, crie o usuário do dono e ajuste o UUID em
  `is_dono()` antes da migration de RLS. Importe os CSVs **como texto** na ordem do ZIP (`configuracoes`, `motos`, `clientes`, `contratos`,
  `cobrancas`, `pagamentos`, `historico_km`, `itens_manutencao`, `moto_plano_manutencao`, `manutencoes`, `manutencao_itens`,
  `documentos_moto`, `vistorias`, `vistoria_fotos`, `trocas_oleo`). Use um projeto de **desenvolvimento** para ensaiar antes de precisar. O
  rótulo «Fase 6» usado antes para o backup era impreciso: a Fase 6 do plano é o Dashboard.

### Rotina de manutenção (dependências e imagem)

- **Dependências (CVE):** a job `auditoria-dependencias` do `ci.yml` roda `pip-audit -r requirements.txt` (árvore completa) em todo push,
  em todo pull request e **toda segunda-feira às 09:00 (Brasília)**. Se ficar vermelha, o GitHub avisa por e-mail: suba a versão indicada
  em `requirements.txt`, rode `pytest` e faça o push (o deploy sai pela CI). Ela não bloqueia o deploy.
- **Atualizações:** o `.github/dependabot.yml` abre PRs semanais (pip, imagem base do Docker) e mensais (GitHub Actions). Cada PR passa
  pelo `pytest` em Python 3.15 e 3.14; mesclar na `main` dispara o deploy. Ative também, no GitHub, *Settings > Code security > Dependabot
  alerts* (alertas de CVE por e-mail, independentes do `pip-audit`).
- **Imagem base e sistema:** a imagem `python:3.15-slim` só recebe correções do Debian quando o Coolify reconstrói **sem cache**. Uma vez
  por mês (e quando houver CVE grave no Debian ou no Python), no Coolify: aplicativo > *Deploy* com **Force rebuild**. Depois confira
  `/saude` e o login. O sistema da VPS já se atualiza sozinho (`unattended-upgrades`, seção 2); o que falta é só reiniciar quando o
  kernel pedir.
- **Registro:** 26/10/2026 — `pip-audit` achou 37 vulnerabilidades no Pillow 12.3.0 (corrigidas em 13.0.0); `requirements.txt` passou para
  `pillow==13.0.0` e a árvore completa (46 pacotes) ficou sem achados. O `pytest` passou (1173 testes) com a versão nova.
- **Registro (26/10/2026, depois dos PRs do Dependabot):** `ci.yml` em `checkout@v7`, `setup-python@v7` e `upload-artifact@v7`;
  `requirements.txt` com `fastapi` 0.162.0, `supabase` 2.33.0, `pydantic` 2.14.1, `uvicorn` 0.54.0, `tzdata` 2026.5 e `python-dateutil` 3.0.0
  (o `relativedelta` deu resultado idêntico ao da 2.9 em 23.013 cálculos de data). Verificação em produção depois do deploy: `/saude` 200, as 10
  páginas do menu com 200 e console sem erros, e upload de comprovante no Storage com URL assinada (download idêntico ao original, 400 sem
  assinatura e após 5 minutos). Dois pontos de CI para lembrar: o passo «Instalar o navegador» falha às vezes com `Could not get lock
  /var/lib/dpkg/lock-frontend` (outro `apt-get` do runner segura o lock); basta reexecutar os jobs que falharam. E um PR do Dependabot que mexe
  em `requirements.txt` ou `ci.yml` pode conflitar com o anterior; comente `@dependabot rebase` e espere a CI do novo head.

## 8.1 Envio automático por WhatsApp (Etapa 3 da seção 20 do plano)

O envio roda como **Tarefa Agendada do Coolify**, em processo separado do site (nada de laço dentro do app). Ele só passa a enviar
quando o dono liga a chave em Configurações; até lá a rodada termina na hora, sem mexer em nada.

1. **Banco:** aplique `20261106120000_whatsapp_base.sql`, `20261106130000_whatsapp_leitura.sql`, `20261106140000_whatsapp_painel.sql`, `20261109120000_portal_eventos_senha.sql`, `20261112120000_comprovantes_documentos.sql` e `20261112130000_whatsapp_comprovante_enviado.sql` (esta última, antes de publicar o app: ele passa a chamar a RPC da troca de senha; sem ela só o log registra o erro) (e rode os roteiros
   `supabase/verificar_whatsapp_base.sql` e `verificar_whatsapp_leitura.sql` no projeto de desenvolvimento).
2. **Usuário de serviço:** em Authentication > Users crie um usuário só para o robô (com *Auto Confirm User* e senha forte) e, no SQL Editor,
   `insert into servico_mensagens (user_id) select id from auth.users where email = 'EMAIL-DO-ROBO';`. Ele não enxerga nenhuma tabela: só executa
   as RPCs `rpc_whatsapp_*`. A `service_role` não é usada.
3. **Evolution:** crie uma instância **nova** para este app (chip dedicado), conecte o WhatsApp lendo o QR code e confira a versão da
   Evolution no Swagger dela (`/docs`): o corpo do envio muda entre a v1 e a v2.
4. **Variáveis no Coolify (aplicativo do Locação):**

| Variável | Para quê |
|---|---|
| `SERVICO_MENSAGENS_EMAIL`, `SERVICO_MENSAGENS_SENHA` | usuário de serviço do passo 2 |
| `EVOLUTION_URL`, `EVOLUTION_APIKEY`, `EVOLUTION_INSTANCIA` | endereço (use o interno do Docker, se houver rede em comum), chave e nome da instância |
| `EVOLUTION_VERSAO` | `2` (padrão) ou `1` |
| `WHATSAPP_EMPRESA` | nome na saudação (sem ela, `LA Locadora`) |
| `WHATSAPP_PIX` (opcional) | chave Pix estática que entra nas cobranças |
| `PORTAL_URL` (recomendada) | endereço do portal, ex.: `https://SEU-SUBDOMINIO.duckdns.org/portal`. Entra nos avisos de documento, troca de óleo e acesso. Com ela, o aviso de documento pede o comprovante **pelo portal**, o único envio que pausa o aviso (mandado só no grupo, o sistema não fica sabendo) |

5. **Tarefa agendada** (Coolify > aplicativo > *Scheduled Tasks*): comando `python -m src.enviar_mensagens_whatsapp`, frequência
   `*/15 * * * *` (a cada 15 minutos; é seguro repetir). Como as mensagens só saem nos três disparos do dia (7:30, 11:30 e 15:00, cada um aberto por 1 hora), cada rodada envia um lote de 5: a cada 15 minutos cabem cerca de 20 mensagens por disparo. Saída: uma linha JSON com o resumo; código 0 = rodada feita, 2 = configuração faltando
   ou recusada (variável, usuário de serviço, chave da Evolution), 1 = erro inesperado.
6. **Primeiro uso:** aplique também `20261106140000_whatsapp_painel.sql` (e rode `verificar_whatsapp_painel.sql` em dev). Em Configurações > *Envio automático por WhatsApp* ligue o envio **mantendo o modo teste** e informe o número de teste (o seu). Tudo sai só para ele, com
   «[TESTE]» no início, e é gravado com o id `teste:...`. Fique uma semana assim. Para sair do modo teste sem que o histórico de teste conte como
   aviso já feito, rode antes no SQL Editor:
   `update mensagens_whatsapp set status = 'cancelada', erro = 'Enviada em modo teste' where evolution_id like 'teste:%';`
7. **Alertas no Dashboard (cartão «Precisa de atenção»):** *Envio automático parado* = a tarefa não roda há mais de 1h30 (veja o log no Coolify);
   *WhatsApp desconectado* = ler o QR code de novo na Evolution; *Evolution fora do ar*; *Mensagens sem entrega* = abrir Mensagens (filtro «Com problema»)
   e ligar para o cliente; *modo teste* = lembrete de que os clientes ainda não recebem.
8. **Se parar de enviar:** veja o log da tarefa. `instancia_desconectada` = ler o QR code de novo; `evolution_indisponivel` = a Evolution está fora do
   ar (as mensagens voltam para a fila com espera crescente, até 3 tentativas); `fora_da_janela` é normal fora dos disparos (7:30, 11:30 e 15:00), à noite, no domingo e no feriado. `tempo_esgotado` = a Evolution está lenta e a rodada parou antes de estourar o tempo da reserva (o que sobrou sai na próxima).

10. **Grupo de WhatsApp por locatário (item 6 da seção 23; 17/11/2026):** aplique `20261117130000_whatsapp_grupo.sql` **antes** de publicar o app
   (rode `supabase/verificar_whatsapp_grupo.sql` em dev, que termina em ROLLBACK). A partir daí as mensagens vão **ao grupo** do locatário, nunca ao número
   individual, e só as de cobrança e recibo (lembrete de véspera e de vencimento, atraso, inadimplência, recibo). Para cada cliente:
   1. crie o grupo no WhatsApp (locatário, dono, as duas pessoas do financeiro e o **número do envio automático**);
   2. espere a próxima rodada (até 15 minutos): ela grava a lista de grupos da instância;
   3. na ficha do cliente > aba WhatsApp > «Grupo de WhatsApp do locatário», escolha o grupo na lista (ou cole o ID, que termina em `@g.us`) e salve.
   Cliente sem grupo: a mensagem fica `ignorada`, com o motivo, e aparece no Dashboard. Um grupo serve a um cliente só. A Evolution precisa do
   endpoint `GET /group/fetchAllGroups/{instância}` (v1 e v2 têm); se a lista não aparecer, veja o log da tarefa. Antes de ligar para valer,
   confira no modo teste que a mensagem de teste diz «iria para o grupo do cliente».

9. **Comprovantes de documento pelo portal (Etapa 6):** aplique as migrations `20261112120000_comprovantes_documentos.sql` e
   `20261112130000_whatsapp_comprovante_enviado.sql` **antes** de publicar o app (sem elas o portal, a lista de Documentos e o Dashboard seguem
   funcionando, só sem esta parte, e o erro vai para o log). Confira no Supabase que o bucket `documentos` continua **privado** e que existe a
   política `locatario_envia_comprovantes_documentos` (o locatário só envia para a própria pasta `portal/<cliente_id>/`). O dono confere em
   Documentos (selo «Comprovante a conferir») e o Dashboard avisa; enquanto há comprovante aguardando, o WhatsApp não insiste no documento.

## 8.2 Verificação de Pix pelo Cora (seção 25 do plano; em produção desde 03/12/2026)

**Estado em 03/12/2026:** os 5 passos abaixo estão feitos em produção. `CORA_URL_EXTRATO` foi confirmada pelo
suporte do Cora (resposta ao e-mail enviado a `suporteapi@cora.com.br` em 02/12/2026) e pela documentação oficial
da API: segue o mesmo padrão de host `matls-clients` do `/token`. O primeiro teste manual
(`python -m src.consultar_pix_cora` pelo terminal do Coolify) rodou sem erro, e a tarefa agendada já está ativa
a cada 10 minutos.

1. **Banco:** aplique `20261202130000_pix_cora.sql`. ✅ Aplicada em dev e produção.
2. **Usuário de serviço:** em Authentication > Users crie um usuário só para o robô (com *Auto Confirm User* e
   senha forte) e, no SQL Editor, `insert into servico_cora (user_id) select id from auth.users where email = 'EMAIL-DO-ROBO';`.
   Ele não enxerga nenhuma tabela: só executa as RPCs `rpc_cora_*`. A `service_role` não é usada. ✅ Criado.
3. **Certificado:** o par certificado + chave privada (mTLS) do Cora fica **fora do repositório**, num caminho do
   servidor (ex.: um volume do Coolify), nunca commitado. O de **produção** (`cert_key_cora_production_2026_09_15`,
   baixado em 02/12/2026) está guardado fora do repositório, em `~/Documentos/Projetos/LA - Veiculos/Secrets/Cora/`;
   o de stage (`cert_key_cora_stage_2026_09_15`), na mesma pasta, serve só para testar em desenvolvimento. ✅ Subido
   ao Coolify pelo recurso de *File mount* (Storages do aplicativo): `certificate.pem` em
   `/app/segredos/cora/certificate.pem` e `private-key.key` em `/app/segredos/cora/private-key.key`, colados como
   texto pela própria tela do Coolify (nunca numa variável de ambiente nem commitado no repositório).
4. **Variáveis no Coolify (aplicativo do Locação):** ✅ todas configuradas.

| Variável | Para quê | Valor em produção |
|---|---|---|
| `SERVICO_CORA_EMAIL`, `SERVICO_CORA_SENHA` | usuário de serviço do passo 2 | configurado |
| `CORA_URL_TOKEN` | URL completa do token (Integração Direta, mTLS) | `https://matls-clients.api.cora.com.br/token` (confirmado na documentação pública do Cora; stage: `https://matls-clients.api.stage.cora.com.br/token`) |
| `CORA_URL_EXTRATO` | URL completa do extrato (Integração Direta, mTLS) | `https://matls-clients.api.cora.com.br/bank-statement/statement` (confirmado pelo suporte do Cora em 03/12/2026 e pela documentação oficial da API) |
| `CORA_CLIENT_ID` | client_id da Integração Direta | configurado (gerado no app do Cora, em Conta → Integrações → Integração Direta → Ambiente de produção) |
| `CORA_CERTIFICADO_PATH`, `CORA_CHAVE_PATH` | caminhos, no servidor, do certificado e da chave privada do passo 3 | `/app/segredos/cora/certificate.pem`, `/app/segredos/cora/private-key.key` |

5. **Tarefa agendada** (Coolify > aplicativo > *Scheduled Tasks*): tarefa `verificacao-pix-cora`, comando
   `python -m src.consultar_pix_cora`, a cada 10 minutos (`*/10 * * * *`), campo *Container* vazio (aplicação de
   serviço único — mesmo padrão da tarefa `Envio de WhatsApp`). ✅ Criada e ativa em produção desde 03/12/2026;
   primeiras execuções automáticas com sucesso, idempotência confirmada (lançamentos já processados voltam
   como `"repetidos"`, sem duplicar).

## 9. Problemas comuns

| Sintoma | Causa provável |
|---|---|
| Build morre sem mensagem | Falta de memória no `pip install`: liberar RAM/swap ou fazer o build fora do horário de uso |
| Certificado não emitido | DNS ainda não aponta para a VPS, ou portas 80/443 fechadas |
| `502`/`Bad Gateway` | Porta exposta diferente de `8000`, ou contêiner *unhealthy* (veja os logs: faltam `SUPABASE_URL`/`SUPABASE_ANON_KEY`?) |
| Cookie sem `Secure`, sem HSTS | `FORWARDED_ALLOW_IPS` não inclui o IP do Traefik |
| Job `deploy` falha com 401/403 | Token inválido, sem permissão de deploy, ou API desligada no Coolify |
| Job `deploy` pulado | `pytest` falhou, ou o evento não foi push na `main` |
