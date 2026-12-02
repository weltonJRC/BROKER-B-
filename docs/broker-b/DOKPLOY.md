# Dokploy — construção completa do Broker-B

**Estado:** configuração candidata para implementação e homologação. O repositório do destino foi criado; URL do novo Compose, domínio, arquitetura/capacidade do host e account piloto ainda precisam ser preenchidos em `config/environment.inventory.example.json`. Esta preparação não alterou servidores.

## 1. Dois arquivos com finalidades distintas

| Arquivo | Finalidade | Pode usar imagem original do Broker? |
|---|---|---|
| `deploy/waha/compose.yaml` | Preparar motor stock GOWS isolado, sem sessões e sem domínio público | Não executa Broker |
| `deploy/broker-b/compose.target.yaml` | Stack completo depois de implementar adapter, runtime e journal JRC | **Não.** Exige imagens Broker-B e WAHA JRC próprias |

A criação de um Compose no Dokploy não requer criar um container manualmente para cada cliente. O Broker provisiona sessões isoladas e as atribui a nós. Uma empresa pode ter várias instâncias, conforme plano e autorização. Os serviços de infraestrutura são compartilhados de forma controlada dentro do B, com isolamento lógico e limites; clientes que exigirem isolamento físico podem receber um shard dedicado.

## 2. Serviços da composição alvo

| Serviço | Responsabilidade | Dependência/gate principal |
|---|---|---|
| `web` | Painel e proxy para API, porta interna 8080 | Único router Traefik público; mesma origem para cookies/CSRF |
| `api` | Autenticação, SaaS, APIs, controle e ingressos | Schema/roles prontos; config WAHA implementada |
| `worker` | Mensageria, outbox, espelhos e integração | Claims, UNKNOWN, fairness, provider routing e mídia |
| `live-mirror-worker` | Faixa opcional de espelho piloto | Profile `live-mirror-canary`, allowlist e alvo específicos |
| `automation-worker` | Execução de automações | Respeitar executor único e flags de capacidades |
| `automation-io-worker` | Efeitos externos das automações | Vault, sandbox e provider escolhido |
| `partner-events-worker` | Eventos para parceiros/CCLX | Profile `partner-api`, chave de webhook própria |
| `scheduler-worker` | Retomada de waits e agendamentos | **Também precisa do resolver WAHA**, incluindo política de grupo |
| `history-import-worker` | Origem LIVE durável e histórico/custódia | Sempre ativo no alvo; lane LIVE independente de histórico; nova fonte GOWS e flags V2 homologadas |
| `lifecycle-worker` | Cleanup, deprovision e expurgo autorizados | Ownership/generation e permissões mínimas |
| `automation-sandbox` | Código executado no sandbox existente | Rede interna própria, sem acesso indevido a segredos |
| `migrate` | Schema, enum em fases, roles Broker e journal | Profile `maintenance`; execução explícita antes do runtime |
| `engine-register` | Registro/validação de nó WAHA no fleet | Profile `maintenance`; comando proposto a implementar |
| `postgres` | Dados do Broker-B | Roles segregadas/RLS, volume próprio |
| `redis` | Funções auxiliares existentes do Broker | Volume/credencial próprios; não substitui journal PostgreSQL |
| `waha` | HTTP WAHA + processo Go/GOWS | Imagem JRC de produção, auth/sessões/mídia/journal |
| `origin-postgres` | Journal JRC em origem | Banco próprio, role runtime sem superuser, schema/capability |

A lista inclui serviços opcionais e de manutenção; não são 17 processos obrigatoriamente sempre ativos. O CSV `deploy/broker-b/services.csv` detalha portas, redes, profiles e limites declarados.

**JRConversa Rails/Sidekiq e S3/MinIO são dependências externas nesta composição**, conforme a base auditada. Não iniciar um segundo JRConversa implicitamente. Se usar o MinIO existente, criar bucket/prefixo e credencial próprios para B e verificar a política de acesso; não herdar um bucket público ou autorização ampla. O baseline permite custódia no PostgreSQL; a adoção de S3 precisa dos testes de storage existentes.

## 3. Imagens e versões

- Motor stock piloto: WAHA `2026.11.1`, GOWS `v1.0.50`, pins AMD64/ARM64 em `config/sources.lock.json`.
- Broker API e workers: mesma imagem construída do commit B aprovado; painel em imagem própria.
- Produção com journal: imagem WAHA/GOWS JRC própria, diferente do wrapper stock.
- Candidatos de infraestrutura: PostgreSQL `16.16-alpine3.24` e Redis `7.4.12-alpine3.22`, mantendo majors 16 e 7.4. Identidade/digests foram verificados; compatibilidade da aplicação ainda é gate. A mudança de Alpine também precisa ser validada.
- Não usar `latest`. Registrar tag, digest, commit, arquitetura e manifesto de patches.

## 4. Rede e domínio

O Compose alvo usa `backend` interno, `egress`, `sandbox` interno e `dokploy-network` externo. Somente `web` está na rede Traefik. WAHA não publica porta de host, router, dashboard, Swagger ou MCP. `expose` documenta uma porta; isolamento exige rede/firewall e auth corretos.

Definir `BROKER_B_HOST` e `PUBLIC_ORIGIN=https://<host>` coerentes. Usar um nome de router exclusivo. `TRAEFIK_CERTRESOLVER` deve corresponder ao resolver existente no servidor; `cloudflare` é apenas a referência fornecida para o ambiente anterior. O YAML define seu próprio redirect HTTPS e não depende de middlewares privados herdados. Confirmar que Dokploy não adicionou domínio/porta ao WAHA fora do arquivo.

As URLs de webhook WAHA são internas, construídas com `WAHA_WEBHOOK_ORIGIN=http://api:3000`. O callback de JRConversa é público em `PUBLIC_ORIGIN/v1/integrations/chatwoot/:integrationId/events`, com HMAC. Permissões de acesso do JR ao Broker e do Broker ao JR precisam ser testadas com HTTPS real e certificados válidos.

## 5. Variáveis: existentes versus propostas

As variáveis de SaaS, JWT, cookies/CSRF, roles PostgreSQL, Redis, Meta, Typebot, integração e mídia vêm da base. As seguintes variáveis do **Broker-B/JRC são propostas**, não aceitas magicamente pela imagem antiga:

| Variável proposta | Consumidor | Contrato |
|---|---|---|
| `QR_ENGINE_KIND=WAHA_GOWS` | API, workers, scheduler, lifecycle, migrate | Seleção explícita e schemas condicionais; dispensar env Evolution quando o motor escolhido for WAHA |
| `WAHA_BASE_URL` | Processos Broker que usam o provider | Endpoint privado do nó; atribuição real deve ser resolvida pelo fleet |
| `WAHA_API_KEY` | Backend/provisionador | Chave original privada; preferir chaves por sessão para operações permitidas |
| `WAHA_WEBHOOK_HMAC_KEY` | Provisionador/verificador | Aplicar em `config.webhooks[].hmac.key` por sessão; não é uma env do engine que configure webhooks sozinha |
| `WAHA_WEBHOOK_ORIGIN` | Provisionador | Origem interna para formar a rota nova de eventos |
| `WAHA_NODE_ID` | Resolver de atribuição | Identificador imutável do nó, sem tenant fornecido pelo cliente |
| `WAHA_ORIGIN_JOURNAL_ENABLED` | Consumer/runtime Broker | Exige capability e replay do journal; falha fechada quando requisito não estiver disponível |
| `HISTORY_SOURCE_KIND=WAHA_GOWS` | History worker | Fonte GOWS; não consulta tabelas Evolution |
| `JRC_GOWS_JOURNAL_DATABASE_URL` | Binário Go JRC | Banco/role da origem; não existe no GOWS oficial |
| `JRC_GOWS_JOURNAL_ENCRYPTION_KEY` | Binário Go JRC | Segredo independente, base64 de 32 bytes, para raw/journal; não reutiliza a chave do Broker |
| `HISTORY_SYNC_SOURCE_KEY` | Consumer de origem/histórico Broker | Nome real do runtime base, base64 de 32 bytes; a lane LIVE deve ser desacoplada da flag de importação histórica |
| `JRC_GOWS_JOURNAL_REQUIRED=true` | Binário Go JRC | Impede início sem schema, role e commit funcional |
| `ORIGIN_MIGRATION_DATABASE_URL` / `ORIGIN_APP_PASSWORD` | Migrate | Cria schema e role runtime própria no journal; não envia superuser ao engine |

O arquivo `deploy/broker-b/.env.example` contém o inventário de configuração herdada e nova, sem valores reais. Ajustar o wiring após implementação e confrontar cada entrypoint: API, worker, scheduler, lifecycle, automação e histórico não podem receber seleções diferentes ou defaults silenciosos.

O recorte de configuração nativa JR está em [deploy/jrconversa/.env.example](../../deploy/jrconversa/.env.example). Ele complementa o ambiente Rails/Sidekiq existente; não substitui as demais variáveis. `JRC_BROKER_ALLOWED_ORIGINS` usa origens separadas por vírgula. Tokens de serviço e vínculos por account/inbox são cadastrados pelo fluxo autorizado, não compartilhados como uma credencial única entre todos os clientes.

## 6. Segredos e formatos

Usar secrets do Dokploy, nunca o Git. Gerar valores exclusivos dos serviços novos do Broker-B. Não copiar as chaves da Evolution ou de outro cliente. Essa regra não autoriza trocar chaves globais do JRConversa já existente: **preservar `JRC_BROKER_CREDENTIAL_KEY` e `FRONTEND_URL`**, e acrescentar B à allowlist sem remover origens necessárias ao A. A chave JR global protege credenciais já salvas; sua rotação exige migração própria, mesmo que a account B seja nova.

- Secrets JWT/HMAC/CSRF e senhas de roles: obedecer os mínimos do schema; senhas provisionadas pela base têm mínimo de 32 caracteres. Usar senhas seguras que não quebrem URI ou fazer percent-encoding no montador de DSN.
- `INTEGRATION_ENCRYPTION_KEY`: Base64 canônico de exatamente 32 bytes. `CREDENTIAL_VAULT_KEYS_JSON`: keyring versionado com chaves no formato aceito pelo vault, por exemplo um objeto de versão `1` para a chave Base64; o exemplo não inclui o valor.
- `PLATFORM_MFA_KEY`: decodifica para 32 bytes, conforme a configuração de plataforma.
- `WAHA_API_KEY_HASH` é variável do Compose: deve conter `sha512:` e 128 hex. A env efetiva do WAHA é `WAHA_API_KEY`. O Broker envia a chave original em `X-Api-Key`. Conferir a relação hash/chave sem imprimir nenhuma delas.
- Secret HMAC dos webhooks WAHA, secret HMAC da inbox JRConversa e chaves de controle/Flow são distintos.
- Não definir `WAHA_NO_API_KEY=true`, nem mandar admin key em query string ou para navegadores.

## 7. Provisionamento e sequência de ativação

1. Completar o inventário de ambiente e validar o commit/imagens aprovados.
2. Validar Compose com todos os profiles e secrets corretos **sem imprimir o arquivo expandido**, pois ele contém credenciais.
3. Criar infraestrutura vazia do B. Volumes são namespaced pelo projeto; não usar nomes externos dos serviços atuais.
4. Executar o serviço `migrate` de manutenção, já adaptado, e conferir schema/roles do Broker e journal. O enum exige fase commitada antes do uso. `provision.mjs` original cria DB Evolution incondicionalmente e precisa mudar.
5. Iniciar o motor sem autostart de sessões. `/ping` apenas confirma liveness HTTP. `pg_isready` apenas confirma que PostgreSQL aceita conexão; nenhum dos dois comprova schema/journal.
6. Executar `engine-register`: conferir versão, digest inventariado, `JournalCapabilities`, schema, role, autenticação e capacidade de commit antes de marcar o nó apto. Registrar capacidades reais.
7. Iniciar API/painel e workers habilitados. Ler readiness por camada, sem usar WORKING como prova de entrega.
8. Configurar organização e provider no B, account JR piloto, credencial de controle, inbox/agents e callback. Validar contexto nos dois sentidos.
9. Criar sessão com `start:false`; persistir vínculo/generation, obter ownership, gravar e conferir URL/eventos/HMAC. Só então `POST /api/sessions/{session}/start`.
10. Parear o número de teste autorizado, conferir identidade, executar matriz de aceite e registrar evidências reais antes de incluir clientes.

Apenas criar `migrate` no profile não o executa. A sequência de deploy do Dokploy precisa chamar a manutenção explicitamente. Não configurar a API para criar/alterar schema silenciosamente no boot.

## 8. Sessões, mídia e consumo

Autostart desligado por `WHATSAPP_RESTART_ALL_SESSIONS=false`, `WAHA_WORKER_RESTART_SESSIONS=false` e `WHATSAPP_START_SESSION` vazio. O segundo tem default true na versão auditada. Cada sessão/volume tem um escritor.

Sessões ficam em `/app/.sessions`; mídia em `/app/.media`. O default stock de mídia expira em 180 segundos; a configuração usa lifetime `0` para evitar expiração antes de custódia. Isso exige quota, alertas e GC explícito após receipt — não é retenção ilimitada aprovada. Filtros MIME vazios aceitam todos os tipos capturáveis; `*` não é wildcard universal na implementação.

O orçamento inicial de WAHA é 2 CPUs/2 GiB, V8 old-space de 512 MiB, `GOMEMLIMIT=768MiB` e `UV_THREADPOOL_SIZE=4`, todos ajustáveis. São valores de piloto: Node+Go+ffmpeg+memória nativa dividem o mesmo cgroup. GOMEMLIMIT é flexível e old-space não é RSS. Medir antes de dimensionar clientes. Não usar o limite da Evolution antiga de 1 CPU/1 GiB para representar capacidade do stack inteiro.

O journal usa uma DSN com `sslmode=disable` somente no perfil de rede privada deste Compose. Quando o PostgreSQL for externo, configurar TLS verificável e alterar a DSN; não carregar esse perfil privado para a Internet.

`stop_grace_period=60s` não modifica o timeout interno de 3 segundos que WAHA usa antes de matar o subprocesso GOWS. A imagem JRC precisa implementar drenagem/checkpoint e ajustar essa fronteira.

## 9. Operação por cliente e escala

- Registrar organização, plano, limites, account/inbox, provider account, instâncias e atribuição de motor.
- Manter quotas e alertas por tenant, não apenas totais do host.
- Crescer por shards/motores com ownership; preservar afinidade da sessão e ledger de comandos.
- Somar pools PostgreSQL de **todos** os processos e réplicas, incluindo manutenção e origem. Verificar orçamento real de conexões antes de aumentar workers.
- Medir filas/outbox, journal sem ACK, UNKNOWN, latências por etapa, erros de mídia, OOM, uso de disco e reconexões. A saúde do HTTP não substitui as demais.
- Desabilitar discovery/admin do motor para clientes; o catálogo público vem das capacidades do Broker.

O plano do Codex inclui estas alterações. O YAML é verificável como configuração, mas sua sintaxe válida não comprova que a implementação futura já funciona.

O `history-import-worker` deixa de ser opcional no alvo com journal obrigatório: sua lane LIVE deve consumir origem independentemente de `HISTORY_SYNC_V2_ENABLED`. Essa separação exige implementação. Provisionamento e conexão continuam nas sagas de instâncias/reconciliação; o lifecycle-worker é responsável por cleanup/deprovision/expurgo.
