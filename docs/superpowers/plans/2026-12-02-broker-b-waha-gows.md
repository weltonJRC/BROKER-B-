# Broker-B WAHA/GOWS Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Importar o Broker JRC completo e acrescentar WAHA/GOWS como transporte QR para vários clientes, preservando todos os módulos, os contratos com JRConversa e as garantias de idempotência, isolamento e custódia demonstradas.

**Architecture:** O provider interno novo é `WAHA_GOWS`, com identificador de adaptador `waha_gows`; a fachada pública continua `QR`, ao lado de Meta e CENTRAL. Portas QR, fleet, sagas, outbox e persistência existentes são generalizados de forma aditiva. A produção exige GOWS JRC com journal PostgreSQL antes da distribuição/ACK aplicável, bridge HTTP privado e consumidor no worker existente, com receipts após COMMIT e cobertura por evento.

**Tech Stack:** Broker TypeScript/Node `24.19.0`, Fastify `5.12.6`, React `19.2.8`, Vite `7.3.7`, Drizzle `0.45.2`; PostgreSQL major 16 e Redis 7.4; WAHA Node/NestJS + GOWS Go/gRPC; JRConversa Rails/Sidekiq/Vue em repositório separado. Pins completos em `config/sources.lock.json`; toolchains do motor são independentes do pin Node do Broker.

**Spec:** [Arquitetura Broker-B](../../broker-b/architecture/system-overview.md), [modelo de dados](../../broker-b/architecture/data-model.md), [ADR 0001](../../adr/0001-broker-b-waha-gows.md), [contrato do journal proposto](../../broker-b/JOURNAL-CONTRATO-PROPOSTO.md), [Dokploy](../../broker-b/DOKPLOY.md), [aceite](../../broker-b/ACEITE.md), [WAHA/GOWS](../../broker-b/WAHA-GOWS.md) e [JRConversa](../../broker-b/JRCONVERSA.md).

**Estado do plano:** R01, 02/12/2026. Todos os passos de implementação estão pendentes. Arquivos marcados **Criar** são propostas deste plano, não recursos presentes no source. Os 301 testes aprovados descritos no fim são da base Evolution; não são testes WAHA. Este documento não executa importação, migrations, build, publicação ou deploy.

## Global Constraints

- Fonte Broker: `029818594b846ed0314d54c79d38239ddf5ec65a`; JRConversa: `45baa3db07587081907140dceaa2cfb63cfecfb9`.
- WAHA `2026.11.1`, SHA `985aa2de9cadd2eb9320418b669da98ed69fba30`; GOWS `v1.0.50`, SHA `b4ef66df58ab5454151b662d81c3f31174e22491`; WhatsMeow efetivo do `replace`: `0ceff98a675edfe6ca39813cb8ad25c381f7b32f`.
- Preservar as funcionalidades existentes e seus testes; substituição de motor não autoriza reescrever SaaS, remover Meta, Flow, Typebot, parceiros, histórico ou grupos.
- Separar família QR, motor WAHA_GOWS e tipo legado BAILEYS; não mascarar GOWS como Baileys.
- Isolar por organization_id, instance_id, geração, conta/inbox e credencial. O nome da sessão nunca é autorização suficiente.
- Persistir antes de reconhecer custódia. Nunca converter resultado incerto em falha reenviável sem conciliação.
- Nunca reutilizar bancos, volumes, credenciais ou sessões produtivos para testes.
- Manter o JRC Conversas como interface de atendimento e o Broker como único caminho de transporte desta integração.
- Não habilitar automaticamente todos os recursos WAHA. Cada capacidade precisa de contrato, permissão, semântica e teste no GOWS e, quando aplicável, no JRConversa.
- Não prometer exactly-once no WhatsApp, capacidade por quantidade de sessões ou imunidade a bloqueios sem evidência.
- Segredos, tokens, QR Codes, pairing codes, estado WhatsApp, conteúdo e identificadores reais de clientes são proibidos em commits, fixtures e logs.
- Preservar licenças e atribuições de todos os componentes.
- Ler o AGENTS original integralmente após a importação. `docs/broker-b/CODEX-RULES.md` complementa suas regras e sobrevive aos conflitos de governança da importação.
- Nenhum passo executa backup/dump/restore ou `ci:verify`. Gates que dependam de recuperação operacional ficam em escopo separado. Exclusão, skip e teste não executado devem aparecer como tais na evidência.
- A edição do código e testes descartáveis pode avançar; publicação, novo Compose, número real e cutover dependem do inventário e da tarefa de release correspondentes.

## Review Focus

1. **ID com underscores, PN/LID e grupo:** preservar raw/serialized ID e direção sem `split('_')[2]`, aliases inventados ou fusão de tenants; testes T05/T08/T18.
2. **ACK/eco antes da resposta e store eventual vazio:** conciliar a tentativa já persistida; ausência em GET não autoriza reenvio nem regressão READ→SENT; testes T06/T09/T12.
3. **Falha agrupada do handler e crash após decriptação:** uma falha anterior não pode ser sobrescrita por sucesso posterior; preservar plaintext e retornar falha até COMMIT; testes T09/T10.
4. **Falha entre commit do enum e DDL dependente:** retomar sem editar migrations passadas, recriar banco ou fingir aplicação; testes T02.
5. **Revogação/suspensão/owner change durante I/O:** revalidar QR, catálogo, mídia e envio na fronteira correta; nenhum resultado de outra geração pode se tornar autorizado; testes T03/T04/T07/T18.

---

## 1. Organização do trabalho e evidência

Executar em branch isolada do destino `weltonJRC/BROKER-B-`. Importar pelo procedimento de [BOOTSTRAP](../../broker-b/BOOTSTRAP.md), unindo o histórico completo. Não copiar apenas `apps/api` ou construir um SaaS reduzido. JRConversa permanece em checkout/repositório separado.

A ordem T00–T20 abaixo delimita gates revisáveis. T01/T02 são o núcleo comum; T03 define autoridade; T04–T08 implementam transporte; T09–T11 estabelecem origem/histórico; T12–T14 fecham consumidores; T15–T17 fecham execução/imagens; T18–T20 fecham laboratório, canário e liberação. Após os tipos comuns estarem fixados, módulos independentes podem ser delegados; um único responsável deve editar migrations/probes, `app.ts` e Compose para evitar wiring divergente.

Cada tarefa funcional segue: teste que falha pelo comportamento ausente → implementação mínima → teste focado aprovado → regressões relevantes → diff/staging por arquivo → commit revisável. Não criar testes que apenas reproduzem tabelas deste documento. Para importação e documentação, revisão de árvore, links e diff basta; o baseline funcional verifica o código importado. Mensagens de commit abaixo são sugestões, sem push automático.

**Evidência por tarefa:** registrar SHA, arquivos, comando exato, runtime, total executado/aprovado/falho/pulado e gate. Resultados de mocks, PostgreSQL descartável, imagem local e WhatsApp real são categorias distintas. Atualizar `docs/broker-b/acceptance-matrix.csv` somente com evidência; manter `PENDING` nas linhas não executadas.

### Convenções de arquivos e interfaces

| Unidade | Arquivos novos principais | Responsabilidade |
|---|---|---|
| Contratos QR | `packages/contracts/src/provider-kind.ts`; `packages/providers/src/contracts/qr.ts` | Enum/predicado e portas sem classe Evolution ou Meta na assinatura QR |
| Adaptador | `packages/providers/src/waha-gows/{client,provider-adapter,messaging,workspace,groups,events,identifiers,capabilities}.ts` | Transporte WAHA pinado, validação/erros, lifecycle, identidade e normalização |
| Fleet genérico | `apps/api/src/modules/qr-fleet/{config,runtime,registration,cleanup,errors}.ts` | Seleção de adaptador e autoridade; Evolution mantém compatibilidade e snapshots antigos |
| Ingress WAHA | `apps/api/src/modules/messaging/waha-{ingress,event-inbox,origin-receipt}.ts`; `apps/api/src/http/routes/waha-events.ts` | Autenticação de bytes, scope, persistência e aplicação do evento canônico |
| Fonte Broker | `integrations/waha-gows-origin-journal/src/{bridge-client,journal-adapter,live-codec,history-reader,dispatcher}.mjs` | Implementações dos nomes/interfaces fixados em JOURNAL-CONTRATO-PROPOSTO; nenhuma dependência de dados produtivos |
| Histórico | `apps/api/src/modules/history-import/waha-source.ts`; `apps/api/src/modules/history-sync/waha-source.ts` | V1 snapshot e V2 source separados; origem por provider |
| GOWS JRC | fontes controladas `upstream/gows-plus`, pacote `src/jrcjournal/` e patches em `infra/waha/patches/` | Captura antes de fanout/ACK, replay, receipt, ledger e drenagem |
| WAHA JRC | fontes controladas `upstream/waha`, bridge em `src/api/jrc-origin.controller.ts` e serviço `src/core/jrc-origin/` | HTTP privado → RPC GOWS autenticado; capabilities verificáveis |
| Build/operação | `infra/waha/Dockerfile.jrc`; `apps/api/src/commands/waha-fleet-register.ts`; workflows próprios | Imagens pinadas, provisionamento explícito e os 17 serviços alvo |

As localizações upstream são escolhidas para este plano; ao importá-las, usar submódulos/forks fixados ou árvore vendorizada com manifesto/licenças, sem downloads de branch móvel no build. Patches devem ser reproduzíveis a partir dos SHAs acima. Se outra localização já for adotada no bootstrap, atualizar manifesto e todos os caminhos do plano numa alteração editorial única antes de implementar o motor.

### Cobertura de todos os 31 módulos

O diretório-base de cada linha é `apps/api/src/modules/<módulo>/`. A lista de todos os arquivos encontra-se em `docs/broker-b/evidence/broker-feature-map.json`; o índice semântico principal é `AUDITORIA-BROKER.md`. A coluna de gate exige preservação mesmo quando o módulo não precisa de edição.

| Módulo | Preservação/adaptação | Tarefas/gate |
|---|---|---|
| api-keys | Escopos, hash, revogação; sem chave WAHA no cliente | T06/T13/T18 |
| attendance | HUMAN/BOT, ownership, handoff/resume e ciclos | T05/T12/T13 |
| audit | Atribuição e trilha por tenant, saneamento | T02/T13/T18 |
| auth | Login, refresh, logout, reset, CSRF e revogação | T13/T18 |
| automation-integrations | Vault, HTTP/SQL/IA, sandbox, Typebot/JRC import, pacotes | T07/T13/T15 |
| automations | Editor/runtime, versões, waits, menus, horários, subflows e efeitos | T06/T07/T13/T14 |
| broker | Overview/contagens corretas de QR e engine | T01/T14 |
| channels | Fachada QR/META/CENTRAL e operation profile | T01/T04/T14 |
| commercial-plans | Versões, overrides, quotas/uso existentes | T02/T13/T18 |
| evolution-fleet | Compatibilidade legada, leases/snapshots/deleção | T02/T03/T15 |
| flows | Legacy/native/delegated, grants, editor e executor único | T12/T13/T14 |
| guided-setup | Jornada de onboarding e flags por tenant | T04/T12/T14 |
| history-import | Snapshot V1 e ledger, fonte por provider | T11 |
| history-sync | V2, source/custódia/receipt, progresso/retention | T09/T10/T11/T15 |
| instances | Sagas, lookup, QR/pairing, poll/settings e identidade | T03/T04/T14 |
| integrations | JR controle/onboarding/embed/live/media/campanhas/NICO/grupos | T06/T07/T08/T12/T13 |
| lifecycle | Archive/deletion/deprovision/retention sob lease | T02/T03/T15/T20 |
| media-custody | Bytes/hash, origem privada e KEEP | T07/T10/T11/T18 |
| memberships | Papéis atuais, revogação e limite de usuários | T13/T18 |
| messaging | Todos os produtores e consumidores, ledger, status e UNKNOWN | T05/T06/T07/T10/T12 |
| meta-onboarding | Graph/onboarding/assets/templates/webhooks independentes | T01/T06/T13 |
| observability | Health por engine, lag/custódia/UNKNOWN por tenant | T14/T15/T19 |
| organizations | Isolamento e lifecycle multicliente | T02/T04/T13/T18 |
| partner-events | Eventos assinados, replay/retry autorizado e fairness | T06/T13/T15 |
| platform | Admin, onboarding/planos/limites e auditoria | T04/T13/T14 |
| provider-accounts | Novo default, enums/cursors e contas existentes | T01/T02/T04 |
| reconciliation | Create/connect incerto conciliado por lookup | T03/T04/T06 |
| support | Autorização/diagnóstico sem segredo | T13/T14/T18 |
| tenancy | Suspensão, limites transacionais e locks | T02/T06/T13/T18 |
| users | Identidade, administração e memberships | T13/T18 |
| whatsapp-groups | Catálogo/seleção/automação/eventos/humano/mídia | T08/T12/T13 |

Não interpretar `storageBytes:null`/`aiTokens:null` das views comerciais como billing completo. Não habilitar `sql`, `code` ou `ai-agent` na paleta apenas porque o executor legado existe. A decisão de disponibilidade atual em `packages/contracts/src/automation-node-definitions.ts:36-79` deve continuar explícita.

## 2. Tarefas de implementação

### T00 — Importar a árvore completa e estabelecer G0

**Arquivos:** preservar toda a árvore do SHA Broker, especialmente `AGENTS.md`, `.agents/rules/`, `README.md`, `ROADMAP.md`, `TASKS.md`, `apps/`, `packages/`, `apps/api/drizzle/`, `integrations/`, `infra/`, `scripts/`, `.github/workflows/`, licenças e gitlinks. Preservar todo `docs/broker-b/` e este plano.

**Interfaces:** consome `config/sources.lock.json` e `BOOTSTRAP.md`; produz um merge de dois históricos com runtime ainda idêntico à base.

- [ ] Executar o bootstrap por SHA, lendo AGENTS antes dos scripts. Resolver cada conflito conhecido pelo procedimento documentado; manter o texto completo da origem e acrescentar links Broker-B. Conferir conflitos desconhecidos individualmente.
- [ ] Conferir 31 módulos, migrations até `0098_human_group_ingress.sql`, testes e gitlink Evolution `fa09d37892cdbb1d65a250155d293d92230c5b30`. Inicializar esse submódulo apenas quando o gate o exigir, no SHA exato; não remover teste por dependência ausente.
- [ ] Executar `git diff --check`, `git diff --name-only --diff-filter=U` e `python3 scripts/broker-b/validate_handoff.py`. Esperado: sem conflitos/erros e arquivos B presentes. Nenhum teste artificial de documentação é necessário.
- [ ] Com Node `24.19.0`, executar `npm ci`, `npm run typecheck`, `npm run build` e o baseline focado da seção 3; depois os gates de regressão autorizados. Registrar falhas de baseline separadamente, sem atribuí-las ao WAHA ainda ausente.
- [ ] Revisar diff contra o SHA original: nesta tarefa, apenas pacote B/governança/merge. Concluir o merge com mensagem `chore: import complete Broker baseline for Broker-B`; registrar o novo SHA de implementação sem alterar os pins históricos R01.

### T01 — Taxonomia, contratos e portas QR aditivas — G1

**Modificar:** `packages/contracts/src/instances/schemas.ts:5,19-34,56-90`, `messaging/schemas.ts:61-67`, `broker/schemas.ts:26`, `provider-accounts/schemas.ts`, `channels-v1.ts`, `packages/contracts/src/index.ts`; `packages/providers/src/contracts/{provider,admin,types}.ts`, `registry.ts`, `index.ts`; `apps/api/src/modules/messaging/{types,dispatcher}.ts`.

**Criar:** `packages/contracts/src/provider-kind.ts`; `packages/providers/src/contracts/qr.ts`; `packages/contracts/tests/waha-provider-kind.test.ts`; `packages/providers/tests/qr-port-compatibility.test.ts`.

**Interfaces:** `ProviderKind = 'BAILEYS' | 'META' | 'WAHA_GOWS'`; `QrProviderKind = 'BAILEYS' | 'WAHA_GOWS'`; `isQrProviderKind(kind: ProviderKind): kind is QrProviderKind`. `WahaProviderAdapter` implementará `WhatsAppProvider & WhatsAppProviderAdmin` com as assinaturas existentes de `ProviderContext`. `QrMessagingPort`, `QrWorkspacePort` e `QrGroupsPort` conterão os métodos atuais extraídos de Evolution; tipo `QrEvent` canônico deve sair do codec específico. `QrCapabilities` declara versão e disponibilidade por operação, sem inferir disponibilidade da existência de método.

- [ ] Adicionar casos de contratos: `WAHA_GOWS` aceito nas superfícies legadas explicitamente ampliadas; BAILEYS/META continuam parseando; `/v1/channels` continua respondendo QR. Asserções centrais: `expect(isQrProviderKind('WAHA_GOWS')).toBe(true)`, `expect(isQrProviderKind('META')).toBe(false)`, `expect(channel.provider).toBe('QR')`.
- [ ] Rodar `npx vitest run packages/contracts/tests/waha-provider-kind.test.ts packages/providers/tests/qr-port-compatibility.test.ts --maxWorkers=2`; confirmar falha pelo provider/porta ausente.
- [ ] Implementar enum/predicado único e portas, mantendo exports Evolution/Meta. Separar `sendTemplate/listTemplates` da porta QR; dispatcher seleciona capacidade de template, sem cast de WAHA para `MetaCloudClient`. Não inventar método template WAHA que retorne sucesso vazio.
- [ ] Atualizar switches para seleção exaustiva por kind, com branch explícito para cada provider; nenhuma regra `provider !== 'BAILEYS'` significa Meta. Rodar os testes novos, `packages/contracts/tests/contracts.test.ts` e testes providers existentes; `npm run typecheck` deve acusar consumidor omitido.
- [ ] Registrar expansão de enum/OpenAPI como mudança aditiva visível a clientes estritos. Commit `feat: add explicit WAHA provider contracts and QR ports` após gate funcional.

### T02 — Enum em fase commitada, DDL/RLS e probes — G1/G7

**Modificar:** `apps/api/src/db/{migrate,schema,schema-status,consolidated-runtime-schema,history-source-runtime-schema,history-lifecycle-runtime-schema}.ts`; `infra/app/provision.mjs`; probes de QR/fleet/grupos/delegação afetados. **Criar:** `apps/api/src/db/migration-runner.ts`; migrations aditivas `0099_waha_provider_enum.sql`, `0100_waha_provider_authority.sql` e `0101_waha_origin_and_identity.sql` se esses números ainda forem livres no branch; `apps/api/tests/integration/waha-provider-upgrade.test.ts`, `waha-origin-rls.test.ts`. Não editar as migrations 0001–0098 nem seu histórico aplicado; se outro incremento ocupar um número, preservar a ordem enum → COMMIT → dependências ao renumerar somente os arquivos novos ainda não aplicados.

**Interfaces:** `runCommittedMigrations(client: Client, migrations: MigrationMeta[]): Promise<void>` em `migration-runner.ts`, usando `readMigrationFiles` da versão Drizzle fixada para SQL/hash/ordem. `runMigrations(connectionString)` continua sendo a entrada pública. `providerKind`, `adapterId` e binding/fingerprint passam a integrar a autoridade persistida. As novas inbox/alias/receipt rows carregam organization, instance/channel e generation; raw privado cifrado tem ACL própria.

- [ ] Escrever `clean_install_commits_enum_before_use`, `upgrade_0098_preserves_legacy_rows`, `resume_after_enum_commit` e `concurrent_migrators_are_serialized`. Asserções: `{providers:['BAILEYS','META','WAHA_GOWS']}`, nenhuma linha legada reclassificada, nenhuma outbox nova causada pelo upgrade, retomada idempotente com duas execuções concorrentes.
- [ ] Executar `npm run test:integration -- apps/api/tests/integration/waha-provider-upgrade.test.ts apps/api/tests/integration/waha-origin-rls.test.ts --maxWorkers=1` no PostgreSQL descartável; confirmar falha esperada.
- [ ] Implementar o runner com lock de sessão para a execução inteira e **uma transação por arquivo de migration**, preservando o formato/schema/tabela/hashes do journal Drizzle. Executar SQL e registrar a migration na mesma transação, depois COMMIT; falha faz rollback somente desse arquivo e interrompe. `0099` contém exclusivamente a extensão idempotente do enum; `0100` só começa depois de seu COMMIT. A instalação limpa executa primeiro 0001–0098, incluindo o `CREATE TYPE` incondicional de 0003; não pré-criar esse tipo. A retomada lê o journal real, valida hashes e continua do primeiro arquivo não aplicado. Nunca alterar hashes/linhas de migrations aplicadas ou inserir COMMIT dentro do SQL para enganar o batch antigo.
- [ ] Atualizar em migrations novas os objetos definidos por `0005`, `0010`, `0013`, `0030`, `0032`, `0046`, `0049`, `0055`, `0056`, `0070`, `0072`, `0091`–`0098`, conforme o índice de 150 arquivos: policies de criação, shape QR, resolve/delete, ledger, delegação/campanha, fleet e fonte/retention. Evitar nova outbox concorrente para a mesma intenção.
- [ ] Aplicar FKs compostas e RLS; testar `SET LOCAL app.organization_id` com A/B, app role sem BYPASSRLS e admin/fleet/journal segregados. Fonte origin usa role `jrc_origin_app` sem superuser; provisionamento não exige DB Evolution quando não há engine legada.
- [ ] Atualizar probes para reconhecer o schema novo e falhar por capability ausente; rodar suites novas, `rls.test.ts`, `provider-account-isolation.test.ts`, `channel-facade-isolation.test.ts` e `commercial-plans-upgrade.test.ts`. Commit `feat: migrate WAHA authority with committed enum phase`.

**Decisão do runner:** trocar a atomicidade do lote inteiro pela atomicidade por migration é deliberado. O lock continua impedindo dois migrators; readiness impede iniciar runtime num schema parcial. Testar o histórico aplicado pelo migrator original e comparar hashes/ordem; a mudança não autoriza "marcar aplicada" uma migration sem executar seu SQL. O aceite exige também falha entre as fases, migração repetida e runtime antigo bloqueado de modo explicável quando não conhece linhas WAHA.

### T03 — Fleet multiprovedor, ownership e fencing — G2

**Baseline exato:** `apps/api/src/modules/evolution-fleet/config.ts:5-7,23,54-69`, `runtime.ts:9-22,35-61,79-150`, `cleanup.ts:9-40`, `registration.ts`, `dispatch-trace.ts`; migration `0056_evolution_engine_fleet.sql`. **Criar:** módulo `qr-fleet/` da tabela acima; `apps/api/tests/unit/qr-fleet/waha-runtime.test.ts`; `apps/api/tests/integration/waha-fleet.test.ts`.

**Interfaces:** `createQrFleetRuntime(environment, transact, options)` conserva as operações de capture/assert/acquire/settle e factories do runtime atual. `QrEngineSnapshot` estende os campos atuais de `EngineSnapshot` com `providerKind: QrProviderKind` e `adapterId`; `QrEngineDescriptor` inclui nodeId/generation/origin/key reference/capabilities. APIs públicas nunca recebem descriptor, lease ou engineOperationId arbitrário.

- [ ] Escrever testes `stale_generation_before_io_sends_zero`, `stale_generation_after_io_is_unknown`, `waha_account_cannot_bind_evolution_engine`, `disabled_allows_only_authorized_reconciliation`, `same_session_two_owners_one_wins`. Asserções: zero POST antes do I/O inválido; depois de I/O possível, `retrySafe=false`; um lease ativo; nenhum fallback de nó.
- [ ] Rodar `npx vitest run apps/api/tests/unit/qr-fleet/waha-runtime.test.ts apps/api/tests/unit/evolution-fleet --maxWorkers=2` e o integration novo; confirmar a falha do caso WAHA.
- [ ] Extrair runtime genérico mantendo wrappers/export Evolution compatíveis. Fingerprint novo inclui adaptador/origin/node/generation, sem alterar a interpretação dos fingerprints legados. Pinning de operação, quota por nó, DRAINING/DISABLED e lease permanecem duráveis.
- [ ] Exigir verificação de ownership no motor JRC para mutations/start, coordenada com a lease Broker; um lock só em memória no Broker não impede duas réplicas chamando o mesmo motor. Implementar a parte HTTP/RPC conforme T09/T10; até ela existir, capability de ownership produtivo fica false. Validar snapshot antes e depois do I/O e na transação de conclusão.
- [ ] Generalizar cleanup usando snapshot retido após archive/purge. `deprovision` só remove a sessão identificada, confirma ausência e preserva journal/recibos. Rodar regressão `evolution-fleet.test.ts`, gates novos e ledger; commit `feat: fence QR engines by provider and generation`.

### T04 — Lifecycle WAHA, defaults de tenant e facade QR — G2

**Criar:** `packages/providers/src/waha-gows/{client,provider-adapter,workspace,capabilities}.ts`; testes homônimos em `packages/providers/tests/waha-*.test.ts`; `apps/api/tests/integration/waha-onboarding.test.ts`.

**Modificar:** `apps/api/src/modules/instances/{service,workspace,upstream-key}.ts`, `reconciliation/reconcile-provisioning.ts`, `provider-accounts/{repository,service}.ts`, `platform/service.ts:345`, `channels/facade.ts:85-109,135-144,280-282`, `channels/operation-profile.ts:53-60`, `http/routes/instance-workspace.ts` e registry.

**Interfaces:** `WahaProviderAdapter` implementa `provisionInstance`, `beginConnection`, `getStatus`, `disconnect`, `lookupInstance`, `reconcileProvisioning`, `deprovision`; `WahaWorkspaceClient` implementa `read(context,key)` e `updateSettings(context,key,settings)` pela porta QR. `ensureLogicalProviderAccount(tx, org, kind)` cria default WAHA somente para novos clientes B, preservando helpers/contas legadas.

- [ ] Escrever testes de create repetido, create aceito+timeout+lookup, QR PNG válido/expirado, pairing suportado/indisponível, estado WORKING sem identidade e revogação durante busca de QR. `expect(createCalls).toBe(1)` para mesma operação reconciliada; resposta pública nunca inclui X-Api-Key, session store ou URL administrativa.
- [ ] Rodar `npx vitest run packages/providers/tests/waha-provider-adapter.test.ts packages/providers/tests/waha-workspace.test.ts --maxWorkers=2`; confirmar falha pelo adapter ausente.
- [ ] Implementar origem fixa, `X-Api-Key`, limites de resposta, AbortSignal/deadline e erros saneados. Sessão opaca derivada do UUID, restrita ao slug sem colisão de normalização. Criar com `start:false`; persistir atribuição/ownership e configurar/verificar webhook antes de `/start`. Não repetir create/start em resultado incerto.
- [ ] Mapear explicitamente estados WAHA para CREATED/CONNECTING/AWAITING_ACTION/CONNECTED/DISCONNECTED/ERROR; conservar estado raw para diagnóstico privado. QR vem de `GET /api/{session}/auth/qr` com imagem PNG e converte-se ao contrato BASE64/DATA_URL válido. STOP, logout e delete são operações distintas; reconnect não apaga credenciais por conveniência.
- [ ] Mapear settings por capacidade. Os sete campos Evolution não têm equivalência presumida; unsupported gera erro explícito e capability UI, nunca sucesso vazio. Valores observados desconhecidos ficam `null`; não fabricar `_count` ou owner phone.
- [ ] Generalizar facade e conta lógica: list/create/status de QR com provider real; cursors validam o enum novo; Meta/CENTRAL seguem seus caminhos. Executar `waha-onboarding.test.ts`, `instances.test.ts`, `instance-isolation.test.ts`, `qr-poll-fence.test.ts`, e contrato legado. Commit `feat: provision WAHA sessions through QR lifecycle`.

### T05 — Normalização WAHA e ingresso autenticado — G3

**Criar:** `packages/providers/src/waha-gows/{events,identifiers}.ts`; `apps/api/src/modules/messaging/waha-{ingress,event-inbox}.ts`; `apps/api/src/http/routes/waha-events.ts`; `packages/providers/tests/waha-events.test.ts`; `apps/api/tests/http/waha-events.test.ts`; `apps/api/tests/integration/waha-ingress-isolation.test.ts`.

**Modificar:** `messaging/qr-events.ts:8-42` para export canônico separado, `qr-service.ts:187-333`, `qr-contact-persistence.ts`, `qr-identity.ts`, `qr-connection-order.ts`; preservar o parser Evolution e a porta origin V1 existentes.

**Interfaces:** `normalizeWahaEvent(raw: unknown, context: WahaNormalizationContext): NormalizedQrBatch`; contexto é resolvido pelo servidor com org/channel/instance/provider/generation/owner. `NormalizedQrBatch` contém fatos canônicos e diagnóstico de evento sem suporte, sem liberar material privado. `ingestWahaEvent(authenticatedScope, exactBytes)` persiste inbox/hash e efeitos na transação autorizada; não passa envelope WAHA para `normalizeQrEvent` Evolution.

- [ ] Criar fixtures sintéticas para `fromMe`, `from=chat`, `to=null`, `@c.us`, `@lid`, `@g.us`, participante, PN/LID alternativos, raw IDs com `_`/`__part__`, eco e status. `expect(roundTrip(serialized)).toBe(serialized)`; não extrair telefone de LID; mesmo raw ID em A/B resulta em dois registros isolados.
- [ ] Testar HMAC SHA512 dos bytes exatos com headers WAHA, assinatura inválida, sessão/nó/generation errados, JSON reserializado, evento duplicado e mesmo event ID/hash divergente. Asserções: 401/403/409 conforme contrato, `expect(crossTenantWrites).toBe(0)`, uma aplicação dos efeitos para replay válido. Rodar as suites novas e confirmar falha.
- [ ] Implementar endpoint próprio por integração/binding opaco; tenant não vem do body. Diferenciar request ID de tentativa, event ID e raw/serialized message ID. Dedupe persistente por scope/generation/event e por fato; colisão de chat/direção/autor vai a conflito, nunca fusão silenciosa.
- [ ] Persistir bytes privados cifrados/hash antes do 2xx exigido; aplicar apenas fatos suportados e manter indisponibilidade observável. Ordenar connection/poll por geração e relógio; status desconhecido não vira READ nem mensagem nova. O webhook stock habilita somente o piloto funcional, sem alegação de captura anterior ao Broker.
- [ ] Executar `npx vitest run packages/providers/tests/waha-events.test.ts apps/api/tests/http/waha-events.test.ts apps/api/tests/unit/qr-events.test.ts apps/api/tests/unit/qr-connection-order.test.ts --maxWorkers=2` e o integration novo. Commit `feat: ingest authenticated WAHA events with scoped identity`.

### T06 — Saída completa, tentativas e UNKNOWN — G3

**Modificar:** `messaging/{types,worker,dispatcher,repository,qr-outbound-observation,partner-text,partner-media,partner-authority,service,credentials}.ts`; `integrations/runtime.ts:346-363`; `evolution-fleet/dispatch-trace.ts`/seu equivalente genérico. **Criar:** `packages/providers/src/waha-gows/messaging.ts`; `packages/providers/tests/waha-messaging.test.ts`; `apps/api/tests/unit/waha-dispatcher.test.ts`; `apps/api/tests/integration/waha-outbound-observation.test.ts`.

**Interfaces:** `WahaMessagingClient` implementa `QrMessagingPort`; gerador de ID do motor é consultado e seu raw ID persistido na tentativa antes do POST. Resultado interno guarda raw e serialized IDs; resposta pública conserva `MessageView`. `prepareMedia` continua retornando callback que apenas envia depois da última validação; `complete` permanece fora do catch do provider.

- [ ] Escrever tabela de testes com a mesma intenção entregue três vezes → uma mensagem/tentativa autorizada; duas intenções com texto igual → duas mensagens; quota/revogação antes do send → zero POST; timeout após escrita/5xx/JSON inválido/crash após resposta → UNKNOWN; rejected comprovado antes do efeito → falha com retrySafe correto.
- [ ] Acrescentar `echo_before_http_response_matches_attempt`, `read_before_sent_never_regresses`, `empty_store_after_timeout_remains_unknown`, `media_id_not_supported_disables_preallocation_claim` e grupo com receipt de peer divergente. `expect(newPhysicalAttemptsAfterTimeout).toBe(0)`; ausência no store não é prova negativa.
- [ ] Executar suites novas, observar falha e implementar o ledger na outbox/QR antes do POST. Incluir WAHA em todos os predicados de ledger/recovery/abandonment e em `worker.ts:150-159`; conservar bloqueio por conexão/UNKNOWN, lock order, leases e `retrySafe`.
- [ ] Guardar `provider_raw_id` gerado de forma compatível; não usar UUID de negócio como raw WhatsApp. Conservar request hash e intent ID. A geração de ID não habilita retry automático; o ledger GOWS de T09 complementa o Broker e não elimina a janela incerta física.
- [ ] Classificar respostas com base no contrato observado, nunca todos os 4xx como safe ou todo 2xx como delivered. Templates continuam Meta. Testar TODOS os produtores: UI/humano, bot/Typebot, Flow/native/delegated, automação, parceiro/CCLX, campanha JR, grupo e saudação/CSAT conforme rota atual; todos entram na mesma autoridade e tentativa, sem atalho ao motor.
- [ ] Rodar `npx vitest run packages/providers/tests/waha-messaging.test.ts apps/api/tests/unit/waha-dispatcher.test.ts apps/api/tests/unit/qr-dispatcher.test.ts --maxWorkers=2` e `npm run test:integration -- apps/api/tests/integration/waha-outbound-observation.test.ts apps/api/tests/integration/qr-outbound-observation.test.ts apps/api/tests/integration/qr-outbound-migration-upgrade.test.ts --maxWorkers=1`. Commit `feat: preserve QR attempt and UNKNOWN semantics for WAHA`.

### T07 — Mídia, bytes e custódia — G5

**Modificar:** `packages/providers/src/waha-gows/messaging.ts`; preservar/generalizar `packages/providers/src/{media,media-upload}.ts`, `messaging/{media-store,durable-private-media,partner-media}.ts`, `private-media-*`, `modules/media-custody/`, `integrations/chatwoot-runtime-media.ts`. **Criar:** `packages/providers/tests/waha-media.test.ts`; `apps/api/tests/integration/waha-media-custody.test.ts`.

**Interfaces:** a porta retorna `BinaryMedia` validado e referência privada de origem, nunca URL administrativa para browser/JR. Manifesto registra SHA256 calculado dos bytes, MIME, nome, tamanho e estado de custódia. `media_state` do journal e estado de mensagem são dimensões diferentes.

- [ ] Escrever matriz de entrada/saída × individual/grupo × Broker/JR/parceiro/automação com JPEG/PNG, Ogg/Opus, vídeo, PDF, Office, CSV, ZIP e sticker onde permitido. Testar vazio, MIME falso, byte parcial, tamanho exato/acima, legenda e nome. Limites baseline: 16 MiB geral, 5 MiB imagem, 500 KiB sticker; upload de parceiro aceita subconjunto, não todos os MIME internos.
- [ ] Testar `hasMedia=true` com URL null, URL expirada, origem/redirect proibidos, credencial revogada, hash divergente e erro após upload. `expect(custody.state).not.toBe('READY')` quando bytes faltam; `expect(downloaded.sha256).toBe(stored.sha256)` no sucesso.
- [ ] Implementar download autenticado/allowlist, limite antes de materializar, timeout/cancelamento e storage privado. Não copiar a correção `image.jpg` específica da Evolution. Preservar Opus e nome de arquivo; transformação só com contrato e comparação real.
- [ ] Usar bytes/base64 ou mecanismo de URL assinada restrita no envio para WAHA; o provider não busca arbitrariamente uma URL privada fornecida por cliente. Adaptar tratamento de mídia do JR para receipt `MEDIA_PENDING`→`PERSISTED`; custódia pendente nunca vira delivered.
- [ ] Rodar `npx vitest run packages/providers/tests/waha-media.test.ts packages/providers/tests/messaging-media.test.ts apps/api/tests/unit/chatwoot-safe-http-socket.test.ts --maxWorkers=2`; integration de custódia e suites `chatwoot-media-matrix`, `chatwoot-private-media-retry`. Usar o gate storage/MinIO existente apenas com credenciais descartáveis. Commit `feat: preserve private media custody through WAHA`.

### T08 — Grupos e participantes — G5

**Modificar:** `whatsapp-groups/{service,events,webhook-configuration,automation-runtime,automation-authority,human-ingress}.ts`; `messaging/qr-group-events.ts`; integrações humanas/JR. **Criar:** `packages/providers/src/waha-gows/groups.ts`; `packages/providers/tests/waha-groups.test.ts`; `apps/api/tests/integration/waha-group-journey.test.ts`.

**Interfaces:** `WahaGroupsClient.list(context,key)` satisfaz o catálogo genérico; envio recebe `{kind:'GROUP', groupJid}` e receipt que identifica grupo e própria direção. Metadados ausentes são desconhecidos, nunca contagem zero artificial.

- [ ] Escrever testes de catálogo paginado, dono/grupo mudando durante I/O, snapshot expirado, seleção bulk com expected revision, participante LID/PN, mixed sender-key, grupo humano/mídia, ACK parcial por participante e evento repetido. `expect(individualSenderCalls).toBe(0)` para grupo; leitura de um participante não marca todo grupo lido.
- [ ] Executar suites novas e confirmar falha. Implementar catálogo/settings/eventos GOWS com validação de identidade antes/depois e transação de seleção; não transformar `@g.us` em telefone.
- [ ] Manter seleção e permissões atuais de automação/atendimento. Registrar resultado por participante quando o método upstream o fornecer. Recursos extras de criar/remover/admin só são expostos se contrato Broker/JR e gate próprios existirem; preservar o catálogo atual não obriga criar todos os botões WAHA.
- [ ] Rodar `npx vitest run packages/providers/tests/waha-groups.test.ts packages/contracts/tests/whatsapp-groups.test.ts apps/api/tests/http/whatsapp-groups.test.ts apps/web/src/pages/WhatsAppGroups.test.tsx --maxWorkers=2` e `npm run test:integration -- apps/api/tests/integration/waha-group-journey.test.ts apps/api/tests/integration/whatsapp-group-catalog.test.ts apps/api/tests/integration/whatsapp-group-automation-journey.test.ts apps/api/tests/integration/whatsapp-group-events.test.ts apps/api/tests/integration/whatsapp-group-central.test.ts --maxWorkers=1`.
- [ ] Commit `feat: support WAHA groups with scoped selection and receipts`; conservar pending os casos físicos/mistos ainda não demonstrados.

### T09 — Produtor GOWS: journal, ACK e ledger — G4

**Fontes fixadas a modificar por patch:** `upstream/gows-plus/src/gows/gows.go:163-177,348-417,470-548` (`BuildSession`, `Start`, `handleEvent`, `SendMessage`, `Stop`), `src/gows/storage_event_handler.go`, `src/server/{events,messages,session,grpc}.go`, `proto/gows.proto`, `src/go.mod` e `src/go.sum` somente para patches/dependências explícitos. No fork WhatsMeow efetivo, revisar o caminho `decryptMessages`/`handleReceipt` identificado em WAHA-GOWS, preservando o pin e declarando qualquer patch próprio.

**Criar:** `upstream/gows-plus/src/jrcjournal/{journal,postgres,codec,ownership,commands,media,health}.go`; testes `journal_test.go`, `crash_test.go`, `ownership_test.go`, `commands_test.go`; `infra/waha/patches/manifest.json` e patches reproduzíveis; schema origin separado do store de sessões. Esses nomes são layout proposto, não classes presentes no fornecedor.

**Interfaces:** as mensagens/RPCs novos são os de `JOURNAL-CONTRATO-PROPOSTO.md`. `handleEvent(event any) bool` só retorna sucesso para classe coberta depois do COMMIT de origem. `JournalCapabilities` anuncia versão/codec/eventos e garantias realmente testados; não retorna um booleano universal de durabilidade. `JRC_GOWS_JOURNAL_DATABASE_URL`, `JRC_GOWS_JOURNAL_REQUIRED` e `JRC_GOWS_JOURNAL_ENCRYPTION_KEY` são configuração **JRC nova**.

- [ ] Escrever testes de falha antes/depois de append/COMMIT, store indisponível, disco/DB cheio, concorrência de sequência, duplicata/hash divergente, restart Go/Node, stream cheio e proprietário antigo. Asserções: `handlerSuccess == false` quando o COMMIT falha; sequência/event ID/payload hash estáveis no replay; nenhum fanout precede o COMMIT exigido; generation antiga não executa envio.
- [ ] Escrever `batched_receipt_failure_cannot_be_overwritten`: primeiro participante falha, o seguinte tem sucesso, resultado agregado continua false. Exercitar `SynchronousAck`, `EnableDecryptedEventBuffer` e retorno de `AddEventHandlerWithSuccessStatus` na versão fixada, inclusive crash após decriptação/avanço do ratchet; evidenciar retenção do plaintext até sucesso.
- [ ] Rodar `go -C upstream/gows-plus/src test ./jrcjournal ./gows ./server` no ambiente de build pinado; novos testes falham antes do patch. Preservar o conjunto upstream; não atualizar a dependência para um master que faça o teste passar.
- [ ] Implementar journal PostgreSQL dedicado com confirmação síncrona/COMMIT, sequence por sessão/geração, evento estável, raw versionado e hash. Cifrar raw/protobuf/material de mídia; key version, AAD com scope/event e ACL precisam ser testados. Nunca guardar somente o DTO público já transformado/filtrado pelo WAHA: ele perde material de identidade/redownload e não representa todos os eventos.
- [ ] Instalar os flags/handler e capturar antes de `go reissueEvent`, canais ou projeção assíncrona. Depois do commit, consumidores de store/stream avançam por cursor; falha/overflow deixa obrigação durável. Classe ainda não coberta fica explicitamente fora da capability ou bloqueia a sessão quando exigida; não transformar descarte em sucesso.
- [ ] Implementar ledger de comandos no motor: chave `(session_generation, provider_raw_id)`, fingerprint, request capturado, dispatch_started, server_confirmed, response e UNKNOWN. Mesmo ID/corpo igual consulta estado; ID igual/corpo diferente conflita. Crash depois do efeito físico e antes de confirmação permanece UNKNOWN. O envio sintético hoje feito por goroutine após `SendMessage` não substitui esse ledger.
- [ ] Provar/implementar `id` no DTO público de mídia WAHA e sua propagação gRPC antes de habilitar pré-alocação nessa capability. O ID pré-alocado não garante por si deduplicação física.
- [ ] Implementar shutdown com drenagem/checkpoint do journal e tratamento do timeout interno de 3 s do subprocesso; `stop_grace_period=60s` isoladamente não resolve. Logout/delete da sessão não apaga journal/ledger/obrigações de mídia.
- [ ] Rodar testes do pacote, upstream e race/concurrency nos pontos de journal/ownership; registrar cobertura por texto, mídia, grupo, receipt, history e eventos adicionais. Commit de patch `feat: persist GOWS origin events before acknowledged fanout`; imagem e capacidade produtiva permanecem pendentes até T16–T19.

### T10 — Bridge privado e consumidor durável no Broker — G4

**Criar:** no WAHA, `src/api/jrc-origin.controller.ts` e `src/core/jrc-origin/{service,contracts}.ts`; gerar clientes protobuf pelo build pinado. No Broker, `integrations/waha-gows-origin-journal/src/{bridge-client,journal-adapter,live-codec,dispatcher}.mjs`, testes `tests/{contract,receipt,crash,authority}.test.mjs`; `messaging/waha-origin-receipt.ts` e `apps/api/tests/integration/waha-origin-receipt.test.ts`.

**Modificar:** `upstream/waha/src/core/engines/gows/{clients,session.gows.core,GowsSubprocess}.ts`; `apps/api/src/modules/history-sync/runtime.ts`, `commands/history-import-worker.ts`, `messaging/qr-service.ts` e persistência canônica; `integrations/evolution-origin-journal/src/dispatcher.mjs` somente para extrair habilitação/porta genérica sem quebrar callers Evolution.

**Interfaces fixadas no documento de contrato:** `createWahaOriginBridgeClient`; `createWahaOriginJournalAdapter` expondo `claim(binding,{leaseMs})` e `finish(claim,outcome)` compatíveis com o dispatcher; codec privado `waha-gows-live-to-qr-v2`. O prefixo HTTP novo é `/api/jrc/origin/v1`, autenticado por `X-Api-Key` e assignment durável. Rotas de capabilities/claims/finish/events/acknowledgements/history/media e formatos completos são os do documento; **não existem no stock WAHA** e não devem ser documentadas como API do fornecedor.

- [ ] Escrever teste de contrato cliente↔bridge↔Go usando bytes brutos sintéticos reais e hashes, lease e scope. Exercitar mudança de assignment entre claim/delivery/finish, deadline, replay, lacuna de seq, ACK alta sem receipts intermediários, mesmo evento/hash divergente, resposta 2xx vazia e receipt de outro tenant. `expect(finishDelivered).toBe(false)` para 2xx sem `sourceEventId` correlacionado e `durablyAccepted:true`.
- [ ] Rodar `node --test --test-concurrency=1 integrations/waha-gows-origin-journal/tests/contract.test.mjs integrations/waha-gows-origin-journal/tests/receipt.test.mjs`; confirmar falha antes da implementação. Testes de DB/crash usam apenas o laboratório e os guards equivalentes ao journal antigo.
- [ ] Implementar bridge com validação de schema/limites, origem fixa, sem redirect e TLS verificável quando HTTPS. A admin key não basta: cada operação compara sessão/node/generation/lease/assignment; body não escolhe tenant. Nenhuma porta gRPC/admin adicional fica pública. Gerar proto de fontes pinadas, sem fetch remoto móvel no build.
- [ ] Implementar adapter `claim/finish` com estados DELIVERED/RETRY/BLOCKED e settlement fenceado. O dispatcher precisa encaminhar o **receipt real validado** ao contexto privado da tentativa ou ao parâmetro aditivo do adapter; `outcome.type='DELIVERED'` sozinho não autoriza inventar receipt. `JournalRead`/HTTP events é replay de journal com cursor real; GET do store por timestamp não substitui essa interface. ACK é por receipt contíguo ou lacunas explícitas, nunca descarte por maior seq visto.
- [ ] Persistir inbox raw cifrada/hash e fato canônico/receipt na mesma transação de autoridade. Para mensagens cobertas, o codec privado pode produzir **exatamente a projeção mínima V2 existente** para preservar seus hashes/receipts; isso é compatibilidade de formato interno, sem expor BAILEYS como provider nem enviar raw WAHA à rota pública V1. `origin-receipt.ts` V1 individual TEXT permanece inalterado. ACK/edit/revoke/control precisam de receipt privado versionado próprio e respectivo fato persistido, não mensagem V2 fictícia.
- [ ] Distinguir fronteiras: ACK do protocolo após envelope raw durável no produtor; receipt de envelope/fato no Broker; recibo de bytes de mídia após verificação/persistência; receipt JR após custódia/publicação segundo protocolo. Usar os campos do contrato; uma confirmação de envelope não libera GC de arquivo/obrigação ainda pendente. Material de redownload é segredo operacional cifrado, não mídia já preservada.
- [ ] Extrair ativação genérica do dispatcher (`enabled` explícito ou factory própria), mantendo wrapper e env Evolution dos callers antigos. Não exigir `JRC_EVOLUTION_ORIGIN_JOURNAL_ENABLED` artificialmente num runtime WAHA.
- [ ] Inicializar lane LIVE do consumer pelo requisito de origem, independentemente de `HISTORY_SYNC_V2_ENABLED`, seleção histórica ou estado RUNNING. Se `WAHA_ORIGIN_JOURNAL_ENABLED=true` e capability/consumer estão ausentes, readiness falha fechada. O worker permanece ativo mesmo quando importação histórica está pausada/desabilitada.
- [ ] Rodar testes novos, `node --test --test-concurrency=1 integrations/evolution-origin-journal/tests/transport.test.mjs`, e integration `waha-origin-receipt`, `qr-origin-receipt`, `qr-origin-receipt-readiness`. Executar crash depois de ambos os commits e perda do receipt; esperado replay sem novo efeito. Commit `feat: bridge GOWS journal to durable Broker receipts`.

### T11 — Histórico V1/V2, identidade e retenção — G5

**Modificar:** `apps/api/src/modules/history-import/{runtime,postgres-source,contract,service,qr-writer}.ts`; `history-sync/{runtime,authority,source,worker,store,writer,projector,delivery-store,live-fact,connection-admission}.ts`; probes/catalogue/retention relacionados. **Criar:** `history-import/waha-source.ts`, `history-sync/waha-source.ts`, `integrations/waha-gows-origin-journal/src/history-reader.mjs`; `apps/api/tests/integration/waha-history-v1.test.ts`, `waha-history-v2.test.ts`; `apps/api/tests/unit/waha-history-worker-composition.test.ts`.

**Interfaces:** `WahaHistorySnapshotSource implements HistorySnapshotSource` de `history-import/types.ts`: `capability`, `createSnapshot`, `readPage`, `bindingFingerprint` com assinaturas existentes. `WahaHistorySourceReader implements HistorySourceReader` de `history-sync/worker.ts`: `pending(scope,{limit:1,runId})` e `acknowledge(scope,pending,receipt)`. `acceptHistorySourceChunk` continua emitindo `jrc-history-source/2`, scopeKey/payloadHash/checksum; GAP tem `durablyAccepted:false`.

- [ ] Escrever V1 snapshot imutável com páginas/hash/watermark, mensagens simultâneas inseridas no store, timestamps iguais e PN/LID duplicados. O snapshot local captura os registros/manifesto autorizados; paginação offset do store eventual não prova completude. `expect(capability.available).toBe(false)` quando o motor não oferece a fonte necessária; não consultar tabelas Evolution num provider WAHA.
- [ ] Escrever V2 live-before-history/history-before-live, mesmo ID com corpo diferente, chunk repetido/GAP, mídia tardia, owner trocado, reconexão do mesmo owner, pausa histórica com LIVE ativo. Asserções: um fato/mensagem/recibo, nenhuma automação/campanha/callback humano disparada pelo replay e nenhum ACK de chunk ausente.
- [ ] Rodar suites novas e confirmar falha. Implementar fonte de acordo com capabilities concretas do bridge; preservar V1 PostgreSQL Evolution para contas legadas. Separar captura de histórico disponível no WhatsApp da migração do histórico já existente no Broker.
- [ ] Substituir `createBaileysHistoryMediaDownloader` no caminho WAHA por referência privada/bytes do bridge; conservar a implementação Baileys no legado. Verificar hash/tamanho/owner na custódia e reconciliação live/history. Histórico não obtém credencial arbitrária nem raw private via browser.
- [ ] Adaptar authority/schema/cleanup: provider real, identity scope, epoch e binding/generation válidos até COMMIT. Progresso distingue fim observado, GAP e capacidade parcial. KEEP/journal/receipts sobrevivem a logout, archive e troca de motor.
- [ ] Rodar `npm run test:integration -- apps/api/tests/integration/waha-history-v1.test.ts apps/api/tests/integration/waha-history-v2.test.ts apps/api/tests/integration/history-import-ledger.test.ts apps/api/tests/integration/history-sync-source.test.ts apps/api/tests/integration/history-sync-authority.test.ts apps/api/tests/integration/history-sync-writer.test.ts apps/api/tests/integration/history-source-media-sink.test.ts --maxWorkers=1` e unidade de composição. Commit `feat: adapt historical sources and custody to GOWS`.

### T12 — Contratos completos JRConversa e account piloto — G6

**Broker modificar:** `integrations/{runtime,chatwoot-onboarding,chatwoot-control-service,chatwoot-worker,chatwoot-human-intent,chatwoot-live-ingress,chatwoot-live-dispatch,chatwoot-client,chatwoot-group-worker,chatwoot-campaign-service,chatwoot-campaign-authority}.ts`; `http/routes/{chatwoot-control,chatwoot-embed,integrations,nico-takeovers}.ts`; usar portas T01 sem reescrever o protocolo JR.

**JR preservar/testar no checkout próprio:** `app/models/{jrc_broker_integration,jrc_broker_inbox_binding,jrc_broker_webhook_obligation}.rb`; `app/services/jrc_broker/{configuration,context,live_ingress,live_ingress_contract,outbound_receipt}.rb`; jobs/control/campaigns/Flow especificados na auditoria. **Criar no Broker:** `apps/api/tests/integration/waha-chatwoot-contract.test.ts` e fixtures sintéticas compartilhadas de canonicalização; mudanças JR ficam em PR próprio se necessárias.

**Interfaces públicas preservadas:** `/v1/integrations/chatwoot/control`; callback HMAC SHA256 `timestamp + '.' + raw_body` com janela de 300 s; `jrc-live-ingress/1`; `jrc-history-sync/2`; `chatwoot-campaigns/v1`; `broker_delivery` versão 1. WAHA é detalhe interno do Broker. Token de controle, callback inbox e Flow são credenciais distintas.

- [ ] Escrever onboarding NEW/EXISTING, timeout/reload/duplo clique com uma intenção, pairing expirado/role revogado, conta/inbox erradas e revision divergente. Testar unicidade de account: segunda origem na mesma account deve retornar conflito, mesmo com inbox diferente. Piloto usa account dedicada; não apagar binding/receipt para contornar a trava.
- [ ] No JR compartilhado existente, preservar `JRC_BROKER_CREDENTIAL_KEY` global e `FRONTEND_URL`; acrescentar a origem B à allowlist sem remover A. Nova account B não é autorização para rotacionar a chave global. Gerar outra chave apenas numa instalação JR nova ou numa operação explícita de rotação/migração, fora deste onboarding.
- [ ] Escrever ida/volta texto/anexo/grupo/humano/external-observed, eco antes/depois de ACK, nota privada sem envio, CSAT/saudação, campanha, mudança de agente/time e NICO. Asserções: uma intenção → uma mensagem Broker; nota interna → zero WhatsApp sends; observed próprio não retorna ao motor.
- [ ] Testar receipt perdido: consultar endpoint de recibo com scope/hash; jamais usar fallback genérico depois de uma tentativa nativa incerta. Preservar `PERSISTED` com message_id positivo e `MEDIA_PENDING` com message_id null; teto live de 16 MiB e escrow pendente de 64 MiB/account. Não confundir callback `200 accepted`, receipt de publicação JR e delivery físico.
- [ ] Rodar suites novas e implementar apenas mudanças necessárias nos consumidores QR. `broker_delivery.provider_message_id` precisa manter o mesmo ID canônico escolhido; raw/serialized ficam internamente relacionados sem trocar identidade após o primeiro receipt. ACKs monotônicos, erro tardio separado e mídia pendente preservada.
- [ ] Rodar no Broker `npx vitest run apps/api/tests/http/chatwoot-control.test.ts apps/api/tests/http/chatwoot-pair.test.ts apps/api/tests/http/chatwoot-attendance.test.ts apps/api/tests/unit/chatwoot-live-ingress.test.ts apps/api/tests/unit/chatwoot-live-dispatch.test.ts apps/api/tests/unit/chatwoot-human-intent.test.ts apps/api/tests/unit/chatwoot-delivery-receipt.test.ts --maxWorkers=2`.
- [ ] Rodar integrações `waha-chatwoot-contract`, `chatwoot-onboarding`, `chatwoot-control-auth`, `chatwoot-tenants`, `chatwoot-human-intents`, `chatwoot-live-receipts`, `chatwoot-conversation-cycles`, `chatwoot-campaign-intents`, `chatwoot-group-live-lab2`, `history-sync-lab2` no laboratório correspondente, nunca tratando skip por ausência de JR como aprovação.
- [ ] No checkout JR com rbenv/ambiente definidos pelo AGENTS dele, executar `bundle exec rspec spec/models/jrc_broker_integration_spec.rb spec/models/jrc_broker_webhook_obligation_spec.rb spec/requests/jrc_broker_live_ingress_spec.rb spec/requests/jrc_broker_delivery_receipt_spec.rb spec/services/jrc_broker/live_ingress_concurrency_spec.rb spec/services/jrc_broker/outbound_receipt_spec.rb spec/services/jrc_broker/live_history_interop_spec.rb`. Complementar suítes de controle, histórico, campanha e Flow inventariadas em JRCONVERSA.
- [ ] Corrigir/revalidar as falhas conhecidas de UI/manifesto/lint da CI JR do SHA auditado antes de liberar o conjunto; não atribuir um build aprovado ao gate coordenado que falhou. Commit Broker `feat: preserve JR contracts with WAHA transport`; PR JR separado se houver alteração.

### T13 — Flow, automação, parceiros e SaaS integral — G1/G6

**Modificar onde há acoplamento:** `flows/delegation/registration/core.ts`, `flows/delegation/native-context.ts`, `flows/delegation/cutover.ts`; `automations/{conversation-media,conversation-runtime,availability,engine,repository}.ts`; `automation-integrations/`; `tenancy/operational-limits.ts`, `commercial-plans/service.ts`, `platform/service.ts`, parceiros e demais módulos da matriz. **Criar:** `apps/api/tests/integration/waha-product-preservation.test.ts` e casos focados nos testes existentes.

**Interfaces:** providers QR fornecem capacidades à autoridade de destino; assinatura/target/owner de Flow permanece a existente. Planos contam a instância WAHA uma única vez; pending inclui UNKNOWN. Flags de automação/Flow e permissões vigentes continuam obrigatórias.

- [ ] Escrever jornada com fluxo legado importado, Typebot, Flow nativo e delegado, draft/publish/version, media, menu/input, horário, wait/restart, subflow, HTTP/IA e handoff/retomada. Revogar grant/owner durante efeito deve impedir novo dispatch ou conservar UNKNOWN conforme a fronteira atravessada. `expect(activeExecutorsForConversation).toBe(1)`.
- [ ] Escrever A/B com planos diferentes, concorrência no limite de instâncias/usuários/mensagens/pendências, suspensão e revogação de API key durante I/O. Testar primeira mensagem de parceiro, upload/reuso de mídia, endpoint de eventos assinado e campanhas; quotas não podem ser evitadas escolhendo WAHA.
- [ ] Rodar teste novo e confirmar falha dos predicados BAILEYS. Generalizar somente a elegibilidade QR; manter contratos CENTRAL/Meta, cofre, sandbox, importadores, domínio CRM, notas/etiquetas/atributos/resolução e disponibilidade da paleta atual. Não apagar módulo ou suite para simplificar o fork.
- [ ] Rodar `npm run test:integration -- apps/api/tests/integration/waha-product-preservation.test.ts apps/api/tests/integration/commercial-plans.test.ts apps/api/tests/integration/tenant-operational-limits.test.ts apps/api/tests/integration/tenant-logical-capacity.test.ts apps/api/tests/integration/flow-native-installation.test.ts apps/api/tests/integration/flow-origin-capability.test.ts apps/api/tests/integration/flow-lifecycle-composition.test.ts --maxWorkers=1`; rodar HTTP Flow, packages/contracts e suites dos módulos alterados.
- [ ] Completar a matriz de 31 módulos com evidência de preservação: auth/users/memberships/audit/support sem alteração funcional ainda precisam de suas regressões de acesso e isolamento. Registrar storage/AI metering não implementado quando a view segue null. Commit `feat: preserve full product capabilities across QR providers`.

### T14 — UI, contratos legados e capabilities honestas — G1/G5/G6

**Modificar:** `apps/web/src/connections/api.ts:35,68`, `connections/components/InstanceWorkspace.tsx:8,18-23,70`, `pages/{ConnectionDetail,Connections,NewConnection,Channels,ChannelDetail,Messaging,WhatsAppGroups,WhatsAppGroupAutomation,WhatsAppGroupEventsConfiguration,Platform,Providers,OperationalHealth,Usage,AutomationStudio,Flows}.tsx`, `broker/{labels,demo}.ts`; `apps/api/src/modules/{broker/overview,observability/service}.ts`; contratos e OpenAPI gerado.

**Criar testes:** `apps/web/src/pages/WahaChannelJourney.test.tsx`, `WahaCapabilities.test.tsx`; ampliar testes de ConnectionDetail/Messaging/Settings e página QR UNKNOWN já existentes. Novos campos de capability devem ter schema público estrito versionado e exemplos sintéticos.

**Interfaces:** família exibida ao cliente é QR; diagnóstico autorizado mostra WAHA_GOWS/GOWS real. Capabilities vêm do servidor autorizado e pin/revisão do nó, nunca de uma lista de métodos do WAHA no browser. UI não recebe key administrativa nem material raw.

- [ ] Escrever jornada criar conta/canal WAHA → QR → conectado → envio → UNKNOWN visível → revisão/abandonment autorizado. `expect(providerLabel).toBe('QR')` na família; indicador de engine correto no diagnóstico. Clientes de rotas legadas reconhecem o enum novo; registros antigos continuam iguais.
- [ ] Testar capacidade indisponível (pairing/settings/grupo/history/recurso adicional), capability desatualizada e role revogado. Esperado: opção explicada/desabilitada e backend nega tentativa direta; não só esconder botão. Unknown counts continuam null/desconhecidos.
- [ ] Implementar UI por capability e predicado QR. Revisar painéis atualmente condicionados a BAILEYS em `Messaging.tsx:745,959-962`; WAHA precisa das mesmas ferramentas de conciliação, sem retry automático novo.
- [ ] Cobrir as 35 categorias da matriz WAHA com estado explícito. Recursos extras (edit/delete/reaction/poll/contato/localização/presença/labels/status/newsletter/profile/proxy/chamadas) só recebem exposição quando contrato/permissão/retorno e representação JR forem definidos e testados; `NotImplemented` não vira botão funcional.
- [ ] Rodar `npx vitest run apps/web/src/pages/WahaChannelJourney.test.tsx apps/web/src/pages/WahaCapabilities.test.tsx apps/web/src/pages/ConnectionDetail.test.tsx apps/web/src/pages/Messaging.test.tsx apps/web/src/pages/Settings.test.tsx apps/web/src/pages/Channels.test.tsx --maxWorkers=2`, `npm run build:web`, `npm run test:web:bundle` e geração/revisão OpenAPI. Commit `feat: expose QR provider capabilities in Broker-B UI`.

### T15 — Configuração comum e todos os entrypoints — G7

**Modificar:** `apps/api/src/config/env.ts:40-41`, `app.ts:484-548`, `modules/integrations/runtime.ts:70-85`; `commands/{messaging-worker,automation-worker,automation-io-worker,scheduler-worker,history-import-worker,lifecycle-worker,partner-events-worker,messaging-channel-create,operational-status}.ts`; `commands/bootstrap.ts`; `infra/app/Dockerfile`, `provision.mjs` e `vitest.compiled.config.ts` para incluir o gate novo. **Criar:** `apps/api/src/config/qr-provider.ts`, `commands/waha-fleet-register.ts`; `apps/api/tests/unit/waha-worker-composition.test.ts`, `tests/waha-compiled-entrypoints.test.mjs`.

**Interfaces:** `loadQrProviderConfiguration(environment)` fornece default interno e descriptors efetivamente configurados; todas as composições chamam a mesma factory `createQrFleetRuntime`. `QR_ENGINE_KIND=WAHA_GOWS`, `WAHA_BASE_URL/API_KEY/NODE_ID/WEBHOOK_ORIGIN/WEBHOOK_HMAC_KEY`, `WAHA_ORIGIN_JOURNAL_ENABLED` e `HISTORY_SOURCE_KIND` são consumidos por código novo, não apenas declarados no YAML. Para múltiplos nós, acrescentar descriptor privado versionado à configuração fleet, reutilizando key references sem segredos em JSON de inventário; não trocar URL global para mover sessões.

- [ ] Criar matriz de boot com somente WAHA configurado, somente legado, ambos e configuração inválida. `expect(requiredEvolutionSecrets).toHaveLength(0)` no caso WAHA-only; nenhum factory Evolution pode ser chamado por uma sessão WAHA. Testar scheduler executando webhook/política de grupo e lifecycle resolvendo snapshot de deprovision.
- [ ] Testar `WAHA_ORIGIN_JOURNAL_ENABLED=true` com histórico false: lane LIVE é construída e executável, lane HISTORY permanece desabilitada. `HISTORY_SYNC_SOURCE_KEY` é o nome existente correto; não introduzir `HISTORY_SYNC_V2_SOURCE_KEY`. `JRC_GOWS_JOURNAL_ENCRYPTION_KEY` pertence somente ao Go; não enviá-la ao painel, JR ou processos Broker.
- [ ] Implementar schemas condicionais e composição comum; ausência de capability de journal obrigatório bloqueia readiness. Habilitar default de novas contas por config não reatribui contas/snapshots antigos. Separar status de API, banco/schema, motor, journal e consumers.
- [ ] Preservar allowlists/shards por organization, varredura paginada e pools de cada worker. No baseline, live-mirror lane é estreita/por tenant; não convertê-la em worker global ou emissor WhatsApp. Partner webhook é fila distinta do journal de origem. Automation sandbox não recebe chave WAHA.
- [ ] Implementar `waha-fleet-register.ts` como CLI maintenance: validar configuração, pin/engine/version, autenticação, schema/role, capabilities e commit funcional do journal com evento sintético administrativo separado de mensagens; registrar descriptor sem imprimir segredo. A presença da imagem ou `/ping` não torna nó elegível.
- [ ] Rodar `npx vitest run apps/api/tests/unit/waha-worker-composition.test.ts apps/api/tests/unit/history-worker-composition.test.ts apps/api/tests/unit/history-source-runtime.test.ts --maxWorkers=2`; depois build e `npx vitest run --config vitest.compiled.config.ts tests/waha-compiled-entrypoints.test.mjs tests/compiled-entrypoint.test.mjs tests/compiled-workspace-resolution.test.mjs`. Gate deve carregar cada comando compilado com config sintética e comprovar composição sem efeitos produtivos. Commit `feat: compose WAHA consistently across all Broker processes`.

### T16 — Fechar a composição dos 17 serviços — G7

**Modificar:** `deploy/broker-b/{compose.target.yaml,.env.example,services.csv}`, `deploy/waha/{compose.yaml,.env.example}`, `infra/app/provision.mjs`, `config/environment.inventory.example.json`, `docs/broker-b/DOKPLOY.md`. Preservar Compose Evolution legado para seu uso explícito. **Testar:** `tests/dokploy-compose-config.test.mjs`, `database-pool-compose.test.mjs`, `partner-worker-compose.test.mjs`; criar `tests/broker-b-compose.test.mjs` para wiring funcional e fronteiras reais.

**Interfaces:** composição alvo com serviços e responsabilidades abaixo. Perfis de manutenção/parceiros/canário continuam explícitos. O consumidor LIVE obrigatório **não** fica atrás de profile histórico opcional; flags de importação controlam apenas histórico.

| Serviço | Entrada/contrato a verificar |
|---|---|
| web | Imagem web própria; proxy mesma origem; única ligação Traefik pública |
| api | HTTP/auth/ingress/control; schema pronto e config provider consistente |
| worker | `messaging-worker.js --watch`; outbox/UNKNOWN/espelhos/mídia/grupos |
| live-mirror-worker | `extends worker`, profile `live-mirror-canary`; resolver a herança na verificação |
| automation-worker | `automation-worker.js --watch`; runtime/claims/owner |
| automation-io-worker | `automation-io-worker.js --watch`; effects/vault e rede sandbox |
| partner-events-worker | `partner-events-worker.js --watch`, profile `partner-api` |
| scheduler-worker | `scheduler-worker.js --watch`; waits e configuração/política de grupos via resolver WAHA |
| history-import-worker | `history-import-worker.js --watch`; lane LIVE obrigatória quando journal requerido; HISTORY por flag |
| lifecycle-worker | `lifecycle-worker.js --watch`; archive/deprovision/cleanup/retention; sagas provision/connect permanecem nos serviços apropriados |
| automation-sandbox | Processo isolado existente; token próprio e nenhum segredo do motor |
| migrate | `infra/app/provision.mjs`, profile `maintenance`; migration runner em fases, roles Broker/origin |
| engine-register | `waha-fleet-register.js`, profile `maintenance`; validar e registrar o nó |
| postgres | Broker DB/roles/RLS, volume próprio; major 16 com candidato pinado homologado |
| redis | Auxiliar Broker, AOF/noeviction conforme base; volume/credencial próprios |
| waha | Imagem JRC WAHA+GOWS; sessões/mídia privadas, autostart desligado e journal requerido |
| origin-postgres | PostgreSQL dedicado ao journal; runtime sem superuser, migrations via manutenção |

- [ ] Escrever testes que falhem por configuração ausente/divergente: scheduler sem WAHA, consumer LIVE desabilitado, secret origin distribuído a Broker, engine com autostart, WAHA no router público, migrations implícitas no boot, uso de volumes externos do stack antigo. Essas verificações provam fronteiras; não testar apenas uma cópia literal do YAML.
- [ ] Validar Compose com variáveis sintéticas via `python3 scripts/broker-b/validate_handoff.py`; executar também `docker compose --env-file CAMINHO_DO_ENV_SINTETICO -f deploy/broker-b/compose.target.yaml --profile maintenance --profile partner-api --profile live-mirror-canary config --quiet` no laboratório. `CAMINHO_DO_ENV_SINTETICO` é arquivo temporário criado pelo teste com valores fictícios, não env produtivo. Não imprimir `docker compose config` expandido com credenciais reais.
- [ ] Conferir redes backend/sandbox internas, egress necessário, volumes independentes, logging limitado, healthchecks, read-only/cap_drop e usuário efetivo. Somar pools por processo/réplica e origem; `pg_isready` não prova roles/schema. Node old-space, Go e ffmpeg/native memory cabem no cgroup medido, não apenas na soma nominal de heaps.
- [ ] Provisionar roles Broker e origin com senhas/keys apenas do secret store do laboratório. `migrate` é operação explícita antes do runtime, não inicia automaticamente por existir no profile. Confirmar que branch WAHA-only não cria/exige DB Evolution. Namespace/sessão local tem um único escritor e autostart/worker restart desabilitados até ownership.
- [ ] Garantir `WHATSAPP_FILES_FOLDER`/lifetime coerentes com `/app/.media`; lifetime `0` exige quotas/alertas/GC posterior a receipts, sem apagar obrigações. Não declarar retenção ilimitada aprovada.
- [ ] Rodar tests Compose e `npm run test:capacity-budget`. Atualizar `services.csv` de modo que a herança live-mirror não seja interpretada como imagem/env ausentes. Commit `chore: wire complete Broker-B service composition`; sintaxe válida permanece evidência de configuração, não runtime homologado.

### T17 — Fontes, patches, imagens e CI do destino — G7

**Modificar:** `.github/workflows/{ci,images,engine-image,delivery-regression,delivery-lab2-e2e,schema-0098-compat}.yml` conforme a responsabilidade, `infra/app/Dockerfile`, build web; **Criar:** `infra/waha/Dockerfile.jrc`, `infra/waha/patches/manifest.json`, workflow `.github/workflows/waha-jrc-image.yml` e testes de imagem/contrato em `integrations/waha-gows-origin-journal/tests/image.test.mjs`. `deploy/waha/Dockerfile` stock continua marcado `durable-origin=not-implemented`.

**Interfaces:** imagem API+workers deriva de um SHA B; imagem web deriva do mesmo SHA; imagem motor JRC carrega pin WAHA/GOWS/WhatsMeow e patches versionados. `BROKER_B_API_IMAGE`, `BROKER_B_WEB_IMAGE`, `BROKER_B_WAHA_IMAGE` recebem digests reais somente depois de build/publicação comprovados.

- [ ] Fixar fontes e toolchains/dependências/protobuf generators por versão/checksum. O Dockerfile WAHA upstream baixa binário GOWS publicado; a receita JRC deve compilar o Go alterado e copiar esse binário, sem substituir por download stock em outro stage. Não manter `@latest` nos geradores e afirmar build reproduzível.
- [ ] Preservar licenças, notices, source/patch manifest e lockfiles. Separar pin Node Broker `24.19.0` de toolchain WAHA e Go auditados. Construir GOWS sem Chromium e registrar arquitetura; tag AMD64 stock não é imagem ARM64. Conservar dashboard provenance mesmo desativado.
- [ ] Corrigir o sender HTTPS auditado para validação TLS, autenticar bridge/RPC e comprovar shutdown. Criar teste imagem final que consulta capabilities/engine/version, executa journal sintético e usa o binário compilado correto; labels sozinhas não passam.
- [ ] Executar testes upstream explicitamente: `go -C upstream/gows-plus/src test ./...`; no checkout WAHA `yarn test:unit --runInBand`; stage Docker de testes quando aplicável, pois não faz parte automática do release upstream. Rodar suites JRC de contract/crash/ownership/media e todos os entrypoints Broker compilados.
- [ ] Construir localmente, sem publicar, `docker build --file infra/waha/Dockerfile.jrc --tag broker-b-waha:test .`, `docker build --file infra/app/Dockerfile --target runtime --tag broker-b-api:test .` e `docker build --file infra/app/Dockerfile --target web --tag broker-b-web:test .` após confirmar os targets preservados do Dockerfile importado. Se o target web tiver outro nome no pin, usar o nome real registrado no workflow; não criar target vazio para fazer comando passar.
- [ ] Atualizar workflows para o repositório/registry do destino, auditando referências fixas antigas, environments, permissões, branch triggers e jobs de maintenance. `images.yml` já deriva IMAGE_BASE de `github.repository`; preservar isso e revisar os demais. Publicação permanece desligada durante PR; backup/restore continuam fora de escopo. CI deve testar os commits finais exatos e não um SHA vizinho.
- [ ] Homologar candidatos PostgreSQL `16.16-alpine3.24` e Redis `7.4.12-alpine3.22` do lock, inclusive diferenças Alpine, migrations/extensões e testes de storage/coordenação. Pins verificados por registry não significam compatibilidade já aprovada. Registrar SBOM/proveniência quando disponível.
- [ ] Commit `build: produce pinned Broker-B and GOWS journal images`; guardar logs sanitizados/digests locais. Publicar apenas no gate de release autorizado e registrar os digests retornados pelo registry, sem inventá-los no Compose.

### T18 — Segurança adversarial e regressão transversal — G0–G7

**Criar:** `apps/api/tests/integration/waha-two-tenant-adversarial.test.ts`, `waha-failure-boundaries.test.ts`, `waha-fairness.test.ts`; ampliar suites de RLS/contratos existentes, testes de imagem e fixtures de JR. **Consumir:** portas, schema, motor e bridge concluídos; laboratório com PostgreSQL/Redis/storage/JR descartáveis e dois tenants ativos A/B, além de C suspenso.

- [ ] Preparar A/B com duas sessões em A, nomes de exibição iguais, contatos/grupos/IDs raw repetidos, inboxes/contas JR distintas e scopes parecidos. Tokens reais de clientes são proibidos. Testar troca isolada de organization/channel/instance/session/node/generation/lease/actor/account/inbox/destination revision/media reference; cada troca deve causar recusa sem leitura/efeito em B.
- [ ] Testar ataques pelas superfícies auxiliares: QR/pairing, catálogo, pesquisa/cursor, export/histórico, retry/abandonment, suporte/delegação, mídia e logs. Conexão com role app não pode ler outra org nem acessar raw/journal por query sem scope. Revogação durante I/O revalida autoridade conforme o ponto de commit/efeito.
- [ ] Executar concorrência com A ruidoso e B pequeno, rate limit e engine failure em A. Medir que B continua progredindo, sem aumentar pools/concurrency ilimitadamente. Retenção de UNKNOWN e BLOCKED não vira retry; filas de receipt/ACK continuam observáveis.
- [ ] Executar matriz de crashes: antes/depois de decriptação, COMMIT origin, claim, POST provider, COMMIT Broker, receipt Broker, media storage, live ingress JR e receipt JR. Repetir com dois consumers/dispatchers. Asserções quantitativas: nenhuma perda dentro da fronteira anunciada; uma aplicação canônica por origem; zero novo envio causado por reentrega; lacunas/conflitos permanecem visíveis.
- [ ] Rodar `npm run test:integration -- apps/api/tests/integration/waha-two-tenant-adversarial.test.ts apps/api/tests/integration/waha-failure-boundaries.test.ts apps/api/tests/integration/waha-fairness.test.ts apps/api/tests/integration/rls.test.ts apps/api/tests/integration/instance-isolation.test.ts apps/api/tests/integration/provider-account-isolation.test.ts apps/api/tests/integration/chatwoot-worker-isolation.test.ts --maxWorkers=1` e suites de origem/mídia específicas.
- [ ] Executar typecheck/build, testes autorizados completos da aplicação, web/e2e, OpenAPI/contracts/notices/submodules e gates storage/compiled/container relevantes. Uma falha real deve ser corrigida ou bloquear o gate; não atualizar snapshot para esconder alteração semântica, desabilitar suite ou tratar skip como aprovação.
- [ ] Atualizar evidências e matriz por recurso/evento/fronteira, com falhas e limitações explícitas. Commit `test: prove WAHA tenant and failure boundaries` somente depois dos testes realmente executados.

### T19 — Runtime real descartável, desempenho e canário físico — G8

**Arquivos de registro:** `config/environment.inventory.example.json` continua template; criar inventário sanitizado da execução e evidência em `docs/broker-b/evidence/` ou local operacional autorizado. Não registrar dados/segredos reais de clientes no Git. Usar `DOKPLOY.md`, `ACEITE.md`, `CUTOVER.md` e matriz existente; não é uma autorização de deploy nesta revisão.

**Pré-condições:** T00–T18 aprovados no SHA final; domínio/Compose URL/host/arquitetura/certresolver e digests definidos; capacidade e armazenamento conhecidos; JR Rails+Sidekiq com mesma revisão validada; account piloto dedicada, usuário/grants/inbox/integração/número de teste autorizados. Enquanto qualquer dado desse inventário estiver ausente, concluir código/artefatos e deixar o deploy **PENDING**.

- [ ] Validar o inventário e a tarefa de liberação. Preparar infraestrutura vazia isolada, provisionar migrations/roles, iniciar motor sem sessões, executar engine-register e só então API/consumers. Confirmar engine GOWS e capabilities por HTTP autenticado, DB roles/schema, commit/replay de origem e heartbeat de cada processo; `/ping`, `/ready` superficial e `WORKING` isolados não bastam.
- [ ] Configurar o JR de teste com origem HTTPS exata, controle/contexto/account/inbox corretos e callbacks assinados; manter a app Chatwoot interna WAHA desativada. Parear apenas o número de teste aprovado e confirmar identidade; conferir que nenhuma sessão foi iniciada automaticamente antes do ownership.
- [ ] Executar ponta a ponta: mensagem de entrada → journal → Broker → JR; saída humana/automação/parceiro/campanha → intenção → tentativa → WAHA → ACK → JR. Repetir mídia/formato, participante de grupo, reconexão, logout/delete, owner change, revisão/UNKNOWN, histórico e restart. Correlacionar IDs internos/raw/serialized/receipts em evidência sanitizada; relato visual isolado não passa o gate.
- [ ] Medir carga com taxa, duração, distribuição por tenant, número de sessões ativas, proporção de mídia e reconexões previamente declarados. Fixar metas de p50/p95/p99/backlog/UNKNOWN e recursos antes de aprovar a execução. Comparar com baseline sob a mesma carga; registrar CPU/RSS/Go/V8/native/ffmpeg, OOM, DB connections, disco, custódia pendente e fairness. Não converter número de mensagens sem janela em capacidade de sessões.
- [ ] Rodar falhas reais de processo/transporte/DB/store em ambiente descartável e verificar o replay. Conferir fronteiras por tipo de evento e limites documentados; nenhum resultado sintético libera promessa de ACK ou mídia ainda não exercitada.
- [ ] Encerrar G8 somente quando a matriz tiver evidência física válida, nenhuma fuga entre tenants, nenhum retry cego e limites de operação aceitos. Se parcial, documentar exatamente quais capacidades continuam indisponíveis e impedir que o runtime as anuncie.

### T20 — Release, migração por account e retorno controlado

**Arquivos:** manifesto de release, pins de imagens aprovadas, inventário sanitizado, `docs/broker-b/{CUTOVER,VERIFICACAO,ROADMAP,TASKS}.md`; PRs Broker/JR/engine conforme os componentes alterados. **Interfaces:** operação de migração durável por account/org/instância com owner/generation/watermark e mapeamento de IDs/recibos.

- [ ] Fechar revisão de código/CI exata e documentação; registrar separadamente fonte, build, publicação, implantação e aceite. Atualizar somente digests verificados do release aprovado; nenhuma alteração em source A/servidor A é implícita.
- [ ] Para clientes, inventariar toda a account JR afetada: origem única atual impede A/B simultâneos em inboxes distintas sem evolução explícita do JR. Escolher account nova ou migração coordenada; não editar constraints/apagar bindings para contornar a restrição.
- [ ] Ensaiar em dados sintéticos a pausa de admissão/execução no escopo, drain seguro, preservação de entradas/receipts/custódia e conciliação de UNKNOWN. Transferir ownership/fencing e revisões/control/callback/Flow de forma coordenada; somente um emissor ativo. Estado auth Evolution não é sessão GOWS.
- [ ] Provar retorno por fase. Se B já recebeu/enviou, preservar journal, arquivos, receipts e ledger antes de mudar rota; não reiniciar A e B como escritores nem reenviar UNKNOWN. Binário antigo não pode ser usado contra WAHA_GOWS sem gate de compatibilidade. Voltar imagem não desfaz fatos WhatsApp ou bindings JR.
- [ ] Preparar a ação de publicação/deploy/migração concreta para a tarefa de liberação correspondente, mantendo pendente se inventário/aprovação operacional não estiverem completos. Não executar backup/dump/restore para marcar este plano concluído; procedimentos de recuperação seguem escopo próprio autorizado.

## 3. Comandos e baseline: o que já foi verificado

### Evidência observada nesta preparação

Source Broker limpo no SHA fixado. Node usado na auditoria: `24.22.3`, npm `11.19.1`, Vitest `4.1.12`; o pin de desenvolvimento continua `24.19.0`. Foram **301 testes em 24 arquivos distintos**, todos da base existente, nos comandos abaixo:

```bash
npx vitest run packages/providers/tests/evolution-provider-adapter.test.ts packages/providers/tests/evolution-messaging.test.ts packages/providers/tests/evolution-workspace.test.ts packages/providers/tests/evolution-groups.test.ts packages/providers/tests/evolution-group-media.test.ts packages/providers/tests/messaging-media.test.ts packages/contracts/tests/contracts.test.ts packages/contracts/tests/whatsapp-groups.test.ts apps/api/tests/unit/qr-events.test.ts apps/api/tests/http/whatsapp-groups.test.ts apps/web/src/pages/WhatsAppGroups.test.tsx --maxWorkers=2
```

Resultado observado: 233 testes, 11 arquivos, 18,42 s.

```bash
npx vitest run apps/api/tests/unit/qr-dispatcher.test.ts apps/api/tests/unit/qr-connection-order.test.ts apps/api/tests/http/qr-origin-receipt.test.ts apps/api/tests/unit/evolution-fleet --maxWorkers=2
```

Resultado observado: 61 testes, 12 arquivos, 5,55 s.

```bash
node --test --test-concurrency=1 integrations/evolution-origin-journal/tests/transport.test.mjs
```

Resultado observado: 7 testes, 1 arquivo, 436,77 ms; HTTP apenas loopback sintético. Não houve build completo, PostgreSQL/Redis/storage, WAHA/GOWS, JR real ou WhatsApp físico nesta auditoria. O gitlink Evolution ainda não estava inicializado. Esses limites não são falhas do produto e tampouco são evidência de suporte WAHA.

### Regras de execução no Codex

- `npm ci`, `npm run typecheck`, `npm run build`, testes focados e regressão autorizada por incremento. Rodar `npm run openapi:generate` somente após build e revisar o diff gerado. `git diff --check` antes de staging.
- Suites PostgreSQL exigem `TEST_DATABASE_ADMIN_URL`/URLs de teste guardadas fora do source e instâncias descartáveis. `db:migrate:test` tem fallback para DATABASE_URL; não executá-lo num shell com DSN produtiva. Helpers origin exigem adicionalmente host/nome de laboratório; respeitar os guards existentes.
- Suites exclusivas de media/partner exigem os flags e cluster dedicado documentados no próprio helper, conforme workflows existentes. Não forçar flags contra ambiente compartilhado.
- No escopo sem recuperação, seguir o comportamento já presente em `.github/workflows/images.yml`: `npm test -- --exclude tests/backup.test.mjs --exclude tests/recovery.test.mjs --exclude tests/security-audit-artifacts.test.mjs --exclude tests/security-audit-pdf-verification.test.mjs`; rodar as duas suítes de artefatos/PDF separadamente conforme o workflow depois de conferir que são apenas verificação. Registrar exclusões. Isso não é `ci:verify` completo.
- Gates adicionais quando suas dependências descartáveis estiverem prontas: `npm run test:integration`, `npm run test:storage:ci`, `npm run test:origin-journal`, `npm run test:engine-artifact`, `npm run test:capacity-budget`, `npm run test:e2e`, `npm run test:web:bundle`, `npm run security:contracts`, `npm run security:notices`, `npm run security:submodule` e testes novos deste plano. Inspecionar cada script herdado antes da primeira execução; não substituir por agregador que acione recuperação fora do escopo.
- Testes novos citados em T01–T18 só podem ser executados depois de criados na tarefa correspondente. Um arquivo de teste ainda inexistente não deve ser descrito como suite já portada/aprovada.

## 4. Critério de conclusão e auto-revisão do plano

O trabalho de código conclui quando há base completa e revisável, enum/predicado/portas coerentes, migrations retomáveis, todos os consumidores do provider resolvidos, matriz dos 31 módulos preservada, imagem JRC com origem/ledger demonstrados nas classes anunciadas e gates de laboratório aprovados. A entrega para clientes conclui depois dos gates físicos, inventário e release/cutover específicos. São marcos diferentes.

Checklist para o executor/revisor:

- [ ] Cada referência a BAILEYS/Evolution nos 150 arquivos do índice foi classificada como legado preservado, contrato estendido, codec isolado, provider port ou migration histórica; nenhuma substituição global.
- [ ] Nenhum switch binário restantes em UI/worker/template/mídia/fleet trata WAHA como Meta; tipos/enum/SQL/probes correspondem.
- [ ] Todas as 31 linhas da matriz apontam para testes/regressões realmente executados ou limitação explícita que bloqueia sua liberação.
- [ ] Raw do produtor, projeção canônica, receipt Broker e receipt JR têm hashes/identidades/fronteiras distintos e rastreáveis; V1 público não foi alargado silenciosamente.
- [ ] O journal não depende do stream gRPC best effort nem do store eventual, e a lane LIVE não depende de histórico RUNNING/profile opcional.
- [ ] Enum possui COMMIT real; instalação limpa respeita CREATE TYPE original; migrations e dados antigos permanecem.
- [ ] Todos os 17 serviços e seus profiles/entrypoints foram compostos/testados, incluindo scheduler, origin DB e engine-register; JR/storage externos foram inventariados sem duplicação implícita.
- [ ] Nenhuma credencial/QR/payload privado apareceu em source, fixture, bundle, log ou relatório; keys por domínio permanecem distintas.
- [ ] UNKNOWN, LIVE/HISTORY e ownership não foram simplificados para fazer a demo passar; testes de falha/concorrência cobrem as cinco linhas de Review Focus.
- [ ] Plano, fonte, testes, imagens, CI, publicação, deploy e aceite estão registrados pelo SHA/digest correto e sem afirmar que um marco comprova o próximo.

**Handoff de execução:** seguir este plano no Codex, em incrementos revisáveis. A recomendação é revisão independente por unidade de autoridade/transporte/origem, porque um erro atravessa efeitos físicos e múltiplos serviços. Não iniciar operação externa enquanto `config/environment.inventory.example.json` não tiver seus campos operacionais resolvidos em inventário autorizado e os gates correspondentes não estiverem aprovados.
