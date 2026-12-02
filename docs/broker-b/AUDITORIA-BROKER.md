# Broker-B — auditoria de acoplamento Evolution e preservação funcional

## 1. Escopo e evidência

Auditoria somente leitura da origem `ClaudioHideki/BrokerJRCIA`, commit `029818594b846ed0314d54c79d38239ddf5ec65a`, checkout `checkout do Broker no SHA fixado`. Destino de desenvolvimento indicado: repositório novo `weltonJRC/BROKER-B-`. Nenhuma implementação, migração, pareamento, envio, publicação ou acesso a produção foi executado nesta auditoria.

Foram lidos `AGENTS.md`, `README.md`, `CONTINUE-AQUI.md`, `ROADMAP.md`, `TASKS.md`, `.agents/rules/operational-governance.md`, visão arquitetural/modelo de dados e regras de domínio. As regras existentes exigem preservar contratos, licenças, isolamento, idempotência, evidências e UNKNOWN; mudanças funcionais exigem TDD. O comando agregado `ci:verify` inclui `test:restore-drill` e não deve ser usado nesta tarefa: AGENTS exclui backup/dump/restore e comandos que os acionem.

As referências `arquivo:linha` abaixo são relativas a esse commit. Fonte navegável fixa: `https://github.com/ClaudioHideki/BrokerJRCIA/blob/029818594b846ed0314d54c79d38239ddf5ec65a/<arquivo>#L<linha>`.

**Profundidade:** interfaces QR, lifecycle, ingress/egress, fleet, schema, histórico, mídia e wiring foram inspecionados no código. Os demais módulos aparecem no inventário de preservação funcional; sua presença não é uma declaração de homologação completa. O relatório não valida capacidade operacional, WhatsApp real, edição/licença ou versão implantada do WAHA/GOWS. A evidência específica de WAHA/GOWS pertence ao relatório paralelo.

### Baseline observado

| Item | Evidência |
|---|---|
| Node declarado | `24.19.0` em `package.json`, `.node-version`, `.nvmrc`; imagens Node também fixadas |
| Runtime desta auditoria | Node `24.22.3`, npm `11.19.1`, Vitest `4.1.12`; divergência de patch registrada |
| Dependências declaradas | Fastify `5.12.6`, React `19.2.8`, Vite `7.3.7`, Drizzle `0.45.2`, TypeScript `7.0.2` nos manifests |
| Evolution upstream | gitlink `fa09d37892cdbb1d65a250155d293d92230c5b30`; submódulo não inicializado neste checkout |
| Última migration | `0098_human_group_ingress.sql`; não renumerar nem reescrever as anteriores |
| Banco de testes | `TEST_DATABASE_ADMIN_URL` e `TEST_DATABASE_URL` ausentes; nenhuma suíte PostgreSQL executada |
| Fonte depois da análise | `git status --short` vazio; testes não modificaram fonte rastreada |
| Validação executada | 301 testes aprovados, 24 arquivos distintos; detalhe/comandos na seção 11 |

## 2. Decisão de desenho para o handoff

**Desenho escolhido pelo coordenador:** Broker-B adotará `WAHA_GOWS` como novo `providerKind` interno e `waha_gows` como identificador do adaptador/configuração. `BAILEYS` e `META` continuam válidos para registros e caminhos legados. A API canônica de canais conserva `provider: "QR"`. Os enums das rotas legadas recebem expansão explícita, acompanhada de atualização dos clientes/UI Broker-B e testes de compatibilidade. Não substituir globalmente `BAILEYS` por `QR` e não declarar GOWS como Baileys.

Esse desenho ainda precisa ser implementado. Nenhum arquivo WAHA existe no baseline auditado.

### Achados que determinam a implementação

1. **A abstração atual é parcial.** `WhatsAppProvider` cobre apenas lifecycle (`packages/providers/src/contracts/provider.ts:11-33`), e `kind` aceita somente BAILEYS/META. Mensageria, identidade/settings, grupos e mídia são clientes Evolution concretos injetados por `evolution-fleet/runtime.ts:17-22,72-76`. Não basta implementar uma classe de lifecycle.
2. **A família pública QR já existe.** `packages/contracts/src/channels-v1.ts:63-109` distingue QR/META/CENTRAL sem expor a engine. Porém `instances/schemas.ts:5`, `messaging/schemas.ts:65` e `broker/schemas.ts:26` ainda expõem BAILEYS/META. A extensão tem impacto em clientes antigos com validação fechada.
3. **Garantias de saída dependem de caminhos especiais BAILEYS.** Workers, transações, filtros SQL e ledger QR usam esse literal. Se WAHA cair no ramo Meta, pode perder classificação UNKNOWN, tentativas QR e reconciliação; referências na seção 5.
4. **O Broker possui uma fronteira de durabilidade na origem.** O journal da engine antecede a fila volátil, e seu dispatcher só entrega responsabilidade com recibo correlacionado após COMMIT. Um receptor que só recebe webhooks não prova durabilidade anterior à chegada ao Broker. O caminho é opt-in e tem cobertura específica; não se deve afirmar que todo evento do produto já está protegido.
5. **Histórico tem dois caminhos diferentes.** V1 consulta diretamente `"Instance"`/`"Message"` da Evolution; V2 usa captura de fonte, journal, ownership, lotes, mídia cifrada e recibos. Ambos precisam de adaptadores WAHA explícitos.
6. **Fleet é autoridade persistente, não um mapa de URLs.** Sessões e operações se prendem a engineId, generation, fingerprint, quota, estado e lease. Trocar a URL global silenciosamente invalidaria essas provas.
7. **Compose não representa só API+engine.** Há 15 serviços na base e outro no overlay fleet, além de S3/JRC externos. O serviço de histórico não recebe hoje todas as configurações V2/fleet necessárias. A nova composição deve abranger todos os processos.
8. **Migração de enum tem uma armadilha real.** O migrator Drizzle instalado executa todas as migrations pendentes na mesma transação. Dois arquivos diferentes não criam COMMIT intermediário para o novo enum; detalhes na seção 7.

## 3. Compatibilidade externa e separação da engine

| Superfície | Baseline | Mudança para Broker-B |
|---|---|---|
| `/v1/channels`, criar/parear/reconectar/desconectar | QR/META/CENTRAL, `ChannelV1`, operação/idempotência/desafio | Preservar rotas, payloads, IDs e semântica; resolver providerAccount efetivo e engine WAHA internamente |
| `/v1/instances` | `ProviderKindSchema = BAILEYS|META` | Expandir explicitamente para WAHA_GOWS; aceitar BAILEYS/META existentes; contrato de novo valor documentado/testado |
| `/v1/provider-accounts` | Filtro/cursor fechado BAILEYS/META | Expandir schema, tipo de row e cursor; criar conta lógica WAHA_GOWS para novos tenants Broker-B |
| Canais de mensageria e ativação QR | `MessagingChannelViewSchema.provider` BAILEYS/META | Expandir enum; preservar ownerRevision, botPublicId e instanceId |
| Challenge | QR PNG em DATA_URL/BASE64, pairing code com expiração, NONE | Mapear resposta real WAHA para esse contrato; não retornar QR textual bruto como BASE64; pairing só se comprovado |
| Texto/mídia parceiro | Admissão idempotente à outbox; envio é posterior | Preservar HTTP/status público, escopos e erro de conflito; admitir WAHA_GOWS como capacidade QR |
| Ingress legado Evolution | `event`, `instance`, `data`; token por canal | Continuar para Evolution; adicionar parser WAHA separado, autenticando sessão/canal/motor antes da normalização |
| Recibo origin V1 | Dois headers correlacionados; só projeção TEXT individual | Preservar contrato. Ampliar V2 somente em porta privada/versionada com provas equivalentes |
| Grupos/settings/histórico | Funcionalidades de UI com guardas atuais | Expor capacidades reais; indisponibilidade explícita por engine, nunca retornar sucesso fictício para satisfazer UI |

O adaptador deve traduzir respostas WAHA para eventos canônicos do domínio. Não deve fabricar um envelope Evolution completo para atravessar parsers Baileys como solução permanente. Extração dos tipos canônicos pode manter compatibilidade com o adaptador Evolution existente.

Arquivos novos propostos, nomes ainda de desenho:

- `packages/providers/src/waha-gows/client.ts`: autenticação servidor-servidor, origem fixa, timeout, AbortSignal, limites de bytes e erros saneados.
- `.../waha-gows/provider-adapter.ts`: lifecycle + lookup/reconcile/deprovision; kind WAHA_GOWS.
- `.../waha-gows/messaging.ts`: envio texto/mídia e recuperação de mídia com classificação antes/depois do despacho.
- `.../waha-gows/workspace.ts`, `groups.ts`: identidade/status/configurações e catálogo observados, sem inventar contagens/settings ausentes.
- `.../waha-gows/events.ts`: eventos WAHA para union canônica; IDs e ACKs preservados com escopo.
- `packages/providers/src/contracts/qr.ts`: portas genéricas QR para lifecycle, identidade, messaging, grupos, settings/capabilities; tipos atuais de Meta/Evolution deixam de ser a assinatura da porta genérica.
- `apps/api/src/modules/qr-fleet/*`: runtime/autoridade multiprovedor, ou generalização compatível do módulo fleet atual. Persistência pode manter nomes legados inicialmente; o tipo de engine precisa entrar na autoridade, seleção e fingerprint.
- `integrations/waha-gows-origin-journal/*`: fronteira de captura durável do produtor e codec canônico, segundo o desenho de origem do relatório WAHA; não ativar uma garantia que o binário stock não fornece.

## 4. Mapa de mudanças: lifecycle, contratos, plataforma e UI

| Arquivo e ponto | Fato no baseline | Trabalho necessário |
|---|---|---|
| `packages/providers/src/contracts/provider.ts:11-33` | kind BAILEYS/META; 4 operações | Adicionar WAHA_GOWS e separar lifecycle das outras capacidades QR |
| `packages/providers/src/contracts/admin.ts:9-24` | lookup, reconcileProvisioning, deprovision | Implementar no adaptador WAHA, preservando reconciliação em vez de repetir criação incerta |
| `packages/providers/src/contracts/types.ts:33-65` | deadline/signal e engineOperationId/engineIntent privados | Manter limites/cancelamento e IDs de operação; nenhum desses campos pode vir de webhook/browser |
| `packages/providers/src/registry.ts:19-56` | Map por provider kind e duplicata rejeitada | Registrar WAHA e manter Evolution/Meta; seleção explícita por conta/binding |
| `packages/providers/src/evolution/evolution-provider-adapter.ts:69-223` | kind BAILEYS; `/instance/*`; `WHATSAPP-BAILEYS` | Preservar adaptador legado; usar como contrato comportamental, sem reaproveitar endpoints nem integração falsa |
| `packages/providers/src/evolution/client.ts` e `mappers.ts` | Transporte e interpretação Evolution | Manter legado; extrair apenas primitivas independentes se testes provarem equivalência |
| `packages/providers/src/index.ts:1-18` | Exporta todos os tipos concretos Evolution | Exportar novos tipos genéricos e WAHA sem remover exports existentes |
| `packages/contracts/src/instances/schemas.ts:5,19-34,56-90` | Enum público e challenges | Expansão compatível documentada; mesmas regras/limites de challenge |
| `packages/contracts/src/messaging/schemas.ts:61-67,130-153` | Enum público e estados incluindo UNKNOWN | Ampliar provider; preservar estados e retrySafe; não confundir HTTP 202 com SENT/DELIVERED |
| `packages/contracts/src/broker/schemas.ts:26` | Resumo por BAILEYS/META | Adicionar nova categoria ou agregação QR explicitamente contratada |
| `packages/contracts/src/channels-v1.ts:63-109` | Família QR já pública | Preservar; default interno é escolhido pela conta e configuração Broker-B |
| `apps/api/src/modules/provider-accounts/repository.ts:11,64-82` | `ensureLogicalBaileysAccount`, default BAILEYS | Generalizar criação de conta por provider, manter helper legado se necessário; default Broker-B WAHA_GOWS |
| `apps/api/src/modules/provider-accounts/service.ts:58-81` | Cursor valida provider por lista manual | Atualizar validação/cursor; teste replay e cursor de outro tenant/filtro |
| `apps/api/src/modules/platform/service.ts:345` | Onboarding administrativo insere BAILEYS diretamente | Default WAHA_GOWS para novos clientes; não reclassificar contas existentes |
| `apps/api/src/modules/instances/upstream-key.ts:3-7` | Nome interno derivado de UUID | Preservar identidade estável e opaca; não usar nome de exibição como sessão WAHA |
| `apps/api/src/modules/instances/service.ts:171-181,326-458,580-585,690-803,822-928,1072-1173` | Saga idempotente, desafio, poll, timeout/UNKNOWN e guardOperation | Reusar saga; revisar novos erros/estados WAHA; conexão em andamento não autoriza outra chamada cega |
| `apps/api/src/modules/reconciliation/reconcile-provisioning.ts` | Reconciliação de provisionamento via admin provider | Adicionar fixture WAHA: create aceito + timeout + lookup existente = não criar segunda sessão |
| `apps/api/src/modules/instances/workspace.ts:12-29,42-67` | Tipo fleet Evolution, bloqueio não BAILEYS, provider read/update | Porta genérica e predicate QR; capacidades de settings e identidade reais |
| `apps/api/src/http/routes/instance-workspace.ts:8-27` | Sete settings fixos Evolution | Estratégia aditiva de capacidades; recusar setting não suportado, preservar contrato existente |
| `packages/providers/src/evolution/workspace.ts:4-18,79-121` | Settings, profile `ownerJid`, estado `open`, contagens Prisma | Mapear WAHA sem depender de `_count`, `Setting`, `open`, `wavoipToken`; separar observado vs desconhecido |
| `apps/api/src/modules/channels/facade.ts:34,85-109,135-144,280-282` | QR identificado e criado por BAILEYS hardcoded | Aceitar ambos providers QR, usar provider real em fromInstance/query/create; manter view QR |
| `apps/api/src/modules/channels/operation-profile.ts:53-60` | Join QR só BAILEYS | Incluir WAHA; continuar independência entre readiness configuracional e entrega física |
| `apps/api/src/modules/broker/overview.ts:4,18,89` | Agregação BAILEYS | Contagem compatível para WAHA sem zerar dashboard |
| `apps/api/src/modules/observability/service.ts:8,42,73` | Todas instances online viram componente EVOLUTION | Métrica por engine QR; não anunciar Evolution saudável para GOWS |
| `apps/web/src/connections/api.ts:35,68` | Lista contas e cria com BAILEYS | Usar conta efetiva/novo default; testar create/list antigo e novo |
| `apps/web/src/connections/components/InstanceWorkspace.tsx:8,18-23,70` | Settings Evolution hardcoded | Exibir editar conforme capacidade; histórico completo continua sem promessa de todo celular |
| `apps/web/src/pages/ConnectionDetail.tsx:33,218-225` | Escolha QR/pairing | Preservar UX; pairing só se suportado pelo WAHA pin |
| `apps/web/src/pages/Messaging.tsx:745,959-962` | Label e painéis UNKNOWN apenas BAILEYS | Predicate QR inclui WAHA; reconciliação continua visível |
| `apps/web/src/broker/labels.ts:1-7`, `demo.ts` | Substitui rótulos Evolution/Baileys | Rótulos genéricos QR e fixtures WAHA; não mascarar engine em diagnóstico interno |

## 5. Mapa de mudanças: mensageria, ACK, mídia e grupos

### Saída e idempotência

`MessagingWorker` reivindica uma mensagem por vez com lease de 120 s (`messaging/worker.ts:139-179`). O dispatcher faz preflight e valida a elegibilidade imediatamente antes do efeito físico (`dispatcher.ts:265-285`). A resposta do provedor fornece um ID e produz SENT; entrega/leitura vêm de eventos posteriores. A falha de persistência depois da resposta fica fora do catch do provider: ela não se transforma em rejeição segura.

`providerOutcome` (`dispatcher.ts:167-184`) trata rate limit e rejeição conhecida separadamente e mantém o restante UNKNOWN. Esse comportamento deve existir no WAHA: o transporte não pode repetir POST de envio por timeout, desconexão, JSON inválido ou perda de ACK. Um ID de idempotência no Broker não cria automaticamente idempotência física no provedor.

| Arquivo e ponto | Acoplamento / garantia | Adaptação |
|---|---|---|
| `messaging/types.ts:40-68` | Tipo MessagingChannel META/BAILEYS; CENTRAL separado | Expandir provider; manter transport e CENTRAL independente |
| `messaging/worker.ts:150-159` | Só BAILEYS captura binding e resolve QR | Incluir WAHA antes da seleção; nunca cair em resolveMetaClient |
| `messaging/dispatcher.ts:167-195` | QR reconhecido por BAILEYS; erro prefixado EVOLUTION_ENGINE | Predicate QR genérico; erro de engine independente mantendo uncertain/retrySafe |
| `messaging/repository.ts:1190-1192,1292-1312,1510,1579-1627` | Expiração QR separada, bloqueio por desconexão/UNKNOWN, lock canal, status adiantado | Generalizar filtros sem mudar ordenação, lock order ou bloqueio por incerteza |
| `messaging/qr-outbound-observation.ts:131-167` | Ledger criado somente se `c.provider='BAILEYS'`; expiry vira UNKNOWN e remove outbox | WAHA deve gravar ledger antes de dispatch; preservar uma tentativa e nenhuma repetição pós-crash |
| `messaging/partner-text.ts:26-44` | Primeiro contato livre só BAILEYS; advisory lock+hash idempotência | Permitir WAHA QR por capacidade; preservar conflito para mesmo key/body diferente |
| `messaging/partner-media.ts:53-83` e `partner-authority.ts:29-54` | Escopos atuais e canal aberto com BAILEYS | Ampliar predicado e manter revogação revalidada até COMMIT e antes de dispatch |
| `messaging/service.ts:204`, `credentials.ts:31` | Templates/credenciais distinguem BAILEYS de Meta | Templates continuam exclusivamente capability Meta; WAHA sem registry token Meta |
| `integrations/runtime.ts:346-363` | Mídia BAILEYS usa QR; resto upload Meta | Incluir WAHA com callback send-only após validação final |
| `evolution-fleet/dispatch-trace.ts` | Prova física por binding/peer/owner/provider ID | Conservar escopo no novo motor; ID WAHA serializado e ID nativo não podem ser truncados/arbitrariamente equiparados |

### Entrada

`qr-service.ts:187-333` autentica token do binding, confere instance/canal/tenant, normaliza e persiste transacionalmente; receipt opt-in é devolvido depois da transação. `qr-events.ts` é um parser Evolution/Baileys, apesar do nome genérico:

- Linhas 103-126: exige `envelope.instance`, eventos Evolution e connection state `open/close`.
- Linhas 133-166: ACKs numéricos/Evolution e prova física condicionada a key própria, direção e peer.
- Linhas 169-195: grupos com JID e participante próprios, tratamento restrito de sender-key misto.
- Linhas 202-207: PN/LID e fila de identidade pendente; LID não é número de telefone.
- Linhas 217-287: wrappers Baileys, mídia `*Message`, sourceKey/descriptor e mensagem externa observada.
- Linhas 73-94: `messages.set` histórico individual TEXT; não inferir histórico pela idade da mensagem.

Criar normalizador WAHA separado e reaproveitar persistência canônica (`qr-contact-persistence.ts`, `qr-identity.ts`, `qr-outbound-observation.ts`). Separar o tipo canônico do codec Evolution. Códigos desconhecidos não devem ser convertidos automaticamente em READ ou em entrada nova. `qr-connection-order.ts:6-31` impede que poll/evento antigo sobreponha relógio conhecido; preservar esse fence com relógio/generation apropriados do WAHA.

### Mídia

`EvolutionMessagingClient` (`packages/providers/src/evolution/messaging.ts:179-250`) baixa base64 pelo ID da mensagem, valida limite, MIME, nome e bytes; envio atual aplica uma correção JPEG específica da Evolution. Essa correção não pode ser copiada cegamente para GOWS. Novo provider deve trabalhar com `BinaryMedia` e os mesmos limites/validações, preservar áudio Opus, PDF/nome, imagem/legenda, vídeo e sticker conforme capacidade comprovada.

Preservar `packages/providers/src/media.ts`, `media-upload.ts`, `messaging/media-store.ts`, `durable-private-media.ts`, `private-media-*`, `partner-media.ts` e `modules/media-custody/`. Referências remotas WAHA precisam de origem permitida, autenticação privada, cancelamento, limite antes de materializar, hash/tamanho e erro saneado; não virar URL livre de usuário. Custódia READY exige bytes realmente persistidos/checados, não só URL recebida. KEEP e recibos não podem ser apagados no rollback.

Há limites por superfície, e a homologação deve respeitá-los. `packages/providers/src/media.ts:1-46,67-89` aceita imagem, áudio, vídeo, documento e sticker; o teto geral é 16 MiB, com imagem até 5 MiB e sticker até 500 KiB. Esse contrato interno contém MIME adicionais, como ZIP, CSV e Office. Já `media-upload.ts:2,18` admite um conjunto menor no upload, e `packages/contracts/src/messaging/schemas.ts:18-23` expõe image/audio/video/document na mídia de parceiro. A presença de sticker em `MessageViewSchema` não libera automaticamente seu upload em todas as rotas. Criar matriz formato × direção × individual/grupo × Broker/JRC/parceiro/automação; cada célula anunciada precisa passar com bytes reais no ambiente de teste.

### Grupos

| Arquivo | Mudança necessária |
|---|---|
| `packages/providers/src/evolution/groups.ts:13-22,111-121` | Tipo catálogo genérico; adaptar formato WAHA, paginação/fim de catálogo e ausência de metadados sem falso zero |
| `.../group-text.ts:5-44`, `group-media.ts:8-46` | Preservar envio explícito GROUP e receipt que identifica próprio envio e grupo; nenhum retry interno pós-despacho |
| `whatsapp-groups/service.ts:31-35,116-118,176-212,244-286,308,326` | Porta identity/catalog genérica e predicados WAHA; preservar identidade antes/depois, expiração, revisão e seleção em transação |
| `whatsapp-groups/events.ts:18` | Admissão por família QR; mapper WAHA para eventos de participação e catálogo |
| `whatsapp-groups/webhook-configuration.ts:11,39` | Configuração/verificação do webhook por engine; WAHA não usa `webhookByEvents/webhookBase64` Evolution |
| `whatsapp-groups/automation-runtime.ts:33,92,160-191,425` | Capabilities texto/mídia/grupos, bindings genéricos; manter owner/participante/humano/pausa |
| `whatsapp-groups/automation-authority.ts:28`, `human-ingress.ts:23` | Expandir filtro QR mantendo tenant, executor e transporte |
| `qr-service.ts:299-310`, `qr-group-events.ts` | Não transformar grupo/participante em telefone individual; cobertura de mixed sender-key precisa ser explicitamente homologada |

## 6. Journal na origem e histórico: o requisito mais difícil

### O que o código realmente oferece

`integrations/evolution-origin-journal/src/engine-overlay.mjs:45-58` instala um `await captureOriginBatch` antes de `eventProcessingQueue` e gates antes de `createClient`/auth. `journal.mjs:19-22` faz `synchronous_commit=on` e COMMIT; `:45-54` cifra payload mínimo; `:68-90` aceita lote e verifica identidade/conteúdo; `:93-121` serializa claims por source_sequence, preserva BLOCKED e aplica fencing. `dispatcher.mjs:25-53` verifica binding antes/depois, exige ID estável + `durablyAccepted`, retém incerteza e esgota em BLOCKED em vez de descartar.

No receptor, `origin-receipt.ts:22-46` grava receipt imutável na mesma transação dos efeitos e também força commit síncrono. `qr-service.ts:239-246,310,328-333` recusa ACK sem fato persistido e retorna após a transação. `http/routes/integrations.ts:408-447` confere SHA256 dos bytes HTTP exatos, dois headers juntos e receipt correlacionado.

Há uma diferença relevante de versões: a porta HTTP pública só admite V1 TEXT individual (`origin-receipt.ts:16-34`). O caminho V2 interno é composto por `history-sync/runtime.ts:105-130`, usa journal v2 e invoca `qr.ingest` com `projectionVersion:2`, identidade autorizada e mídia preparada. Não se pode enviar toda a carga WAHA para os headers V1 e considerar isso V2.

### O que não está provado

Ativação é opt-in. `infra/evolution/Dockerfile:19-23` fixa captura desabilitada e ownership UNPROVEN; código/checkpoints históricos não provam o runtime atual. README desse pacote preserva fases antigas e não deve ser lido isoladamente para declarar ausência da composição V2 posterior.

`live-projection.mjs:10` seleciona notify upsert, e `:21` exclui protocol/edited/reaction/senderKeyDistributionMessage. Portanto não há prova universal para status, reações, edições, todos os grupos ou todos os originais mistos. A matriz do novo motor deve distinguir cada evento e fronteira de ACK. O parser live QR aceita um subconjunto misto sob piloto, o que não equivale a ownership do journal para esse caso.

**Consequência para WAHA/GOWS:** stock webhook/Redis/outbox no receptor não substitui essa captura. O relatório paralelo identificou uma possível fronteira de ACK WhatsMeow/GOWS para patch durável. Codex deve implementá-la e prová-la na revisão pinada, aguardando COMMIT antes de fanout/ACK. Este relatório não certifica o patch. Se a capacidade não estiver pronta, o sistema deve declarar a cobertura limitada, e histórico/custódia dependentes não podem aparecer como completos.

### Dois importadores a preservar/adaptar

| Caminho | Fonte no baseline | Alteração |
|---|---|---|
| V1 snapshot | `history-import/runtime.ts:11-38` cria pools read-only Evolution; `postgres-source.ts:30-70` consulta tabelas `Instance/Message`, ownerJid/open, texto/key Baileys | Implementar `HistorySnapshotSource` WAHA ou marcar indisponível enquanto falta fonte; preservar snapshot imutável, limite, cursor/hash e identidade do dono |
| V2 capture/journal | `history-sync/runtime.ts:31-46,105-157`, `authority.ts:17-63`, `connection-admission.ts` | Adaptar source authority a WAHA/generation; codec/provider do journal independente; manter live separado do estado RUNNING histórico |
| Mídia V2 | Importa `createBaileysHistoryMediaDownloader`/derive keys (`runtime.ts:40-41,147`) | Novo downloader/referência WAHA; a descriptografia Baileys não é intercambiável por nome |
| Receiver histórico | `history-sync/source.ts:9-19`, `store.ts`, `writer.ts`, `projector.ts`, `delivery-store.ts` | Preservar ACK de chunk somente depois de stage e hashes; preservar convergência live/history e recibos de destino |
| Cleanup/retention | migrations 0094/0095; probes history-source/history-lifecycle | Cobrir novo source schema/tabelas no catálogo e guardas de retenção sem apagar legado/provas |

Aceites obrigatórios: crash depois de COMMIT de origem; perda do ACK do Broker; duplicata concorrente; mesmo ID/corpo divergente; mudança de binding durante I/O; reconexão do mesmo dono e troca de dono; lote incompleto/GAP; mídia antes/depois do texto; recaptura com novas referências; pausa do histórico sem pausar live; nenhum envio físico provocado por importação.

## 7. Persistência, migrations e fleet

### Enum e migrations existentes

`db/schema.ts:46` e `0003_providers_and_instances.sql:1` definem provider_kind BAILEYS/META. Criar migration aditiva para WAHA_GOWS e revisar constraints/functions/RLS relacionadas. O índice de ocorrências acompanhante identifica todos os arquivos afetados; estes são os pontos semânticos de maior risco:

| Migration histórica | Responsabilidade que a nova migration precisa atualizar |
|---|---|
| `0003:16-45` | Conta única por org/provider, sessão e chave upstream; novo provider não deve colidir com legado |
| `0005:3-10`, `0010:43` | Policies de onboarding permitem só BAILEYS; ampliar explicitamente mantendo roles/sem credencial arbitrária |
| `0013:1-18`, `0046:13` | Shape físico: QR exige instance e não Meta IDs; atualizar para novo kind sem afetar CENTRAL |
| `0030:25`, `0032:192` | Arquivamento e resolve_qr_channel/deleção |
| `0049:54` | Backfill/ledger de observações QR; não criar envios/replay ao migrar |
| `0055:31,142` | Contratos persistidos de delegação/targets aceitam só BAILEYS |
| `0056:3-56,112-203,205-434` | Fleet, RLS, pinning de operações, I/O leases, cleanup e snapshots QR |
| `0070:92` | Evento parceiro de mudança de instance grava provider BAILEYS hardcoded |
| `0072:45` | Elegibilidade de campanha QR |
| `0091:100-110,160-161` | Fonte histórica exige BAILEYS e evolution_assert_binding |
| `0092` | Schema jrc_evolution_origin e policies de escopo; decidir coexistência/novo namespace sem destruir legado |
| `0094/0095` | Cleanup/retention dos registros de fonte e mídia |
| `0097` | Trilha de receipt físico QR; mesma semântica com IDs WAHA |
| `0098` | Ingress humano de grupos e preservação da seleção/identidade |

Atualizar também probes, não só DDL: `db/consolidated-runtime-schema.ts:20-27,48`, `history-source-runtime-schema.ts:6-42`, `history-lifecycle-runtime-schema.ts`, `schema-status.ts` e respectivos testes. Um binário com probe antigo pode rejeitar um schema novo mesmo se as tabelas estiverem corretas.

**Transação do enum:** `apps/api/src/db/migrate.ts:34-38` usa Drizzle. A dependência instalada `node_modules/drizzle-orm/pg-core/dialect.js:60-71` envolve todas as migrations pendentes num único `session.transaction`. A documentação PostgreSQL 16 exige commit antes de usar um valor acrescentado por ADD VALUE: [ALTER TYPE, Notes](https://www.postgresql.org/docs/16/sql-altertype.html). Assim, separar em dois arquivos não resolve por si. Planejar fase committed do enum/runner explícito, ou desenho que só use o valor depois do commit; provar instalação limpa e upgrade do schema 0098. Não inserir COMMIT arbitrário em SQL para enganar o migrator.

### Fleet a generalizar

`evolution-fleet/config.ts:5-7` exige nomes EVOLUTION_*; `:23` produz fingerprint `evolution-engine:v1`; `:54-69` sempre cria engine legacy e exige base/key Evolution. `runtime.ts:35-61` chama funções SQL evolution_*; `:79-108` retém geração, fingerprint, estado, lease e uncertainty. `:111-150` encapsula operações, messaging, grupos e webhook; as factories são concretas Evolution.

No Broker-B, o descriptor deve identificar o adaptador e a engine real. O provider escolhido tem de coincidir com a conta/instância e a engine selecionada; uma engine WAHA não pode receber conta BAILEYS por menor carga. O mesmo engineId com generation/destination/adapter diferentes invalida o snapshot. Novas sessões podem receber novo default; backlog, operações UNKNOWN e recibos antigos ficam presos à origem original. Nenhum fallback automático para outra engine depois do despacho.

`cleanup.ts:9-40` conserva contexto durável de deleção e resolve adapter mesmo depois da remoção de registros. Substituir a classe concreta e propagar engine kind no snapshot antes do expurgo; deprovision e instanceExists não podem usar sempre Evolution. Preservar confirmação de ausência, quota, lease e regras de retenção.

## 8. Composição de todos os serviços Dokploy

Inventário estático de `infra/dokploy/compose.yaml` e `compose.fleet.yaml`, não estado observado de um host. O serviço extra live-mirror usa `extends: worker`; a ausência de image direta nele é herança, não erro.

| Serviço / linha base | Responsabilidade | Plano Broker-B |
|---|---|---|
| `web:104` | Console React/proxy para API | Preservar e publicar imagem própria Broker-B; UI entende novo provider e capabilities |
| `api:151` | HTTP, auth, tenant, lifecycle admission e integrações | Nova composição registry/fleet; mesmas guards/RLS/limites/contratos |
| `worker:211` | Mensagens, bots, groups, mirrors, mídia | Propagar WAHA config; manter shard/tenant, ledger UNKNOWN, filas independentes |
| `live-mirror-worker:275` | Lane opcional, profile live-mirror-canary | Preservar escopo estreito e um tenant; não transformar em worker global ou disparador WhatsApp |
| `automation-worker:288` | Runtime e execução de automações | Preservar flags, orçamento, leases e heartbeat; provider genérico no que consultar QR |
| `automation-io-worker:314` | Efeitos/HTTP/IA e sandbox | Preservar rede/credenciais/isolamento, mapping de saída QR e guards |
| `partner-events-worker:346` | Webhooks parceiros, profile partner-api | Preservar ACK/retry/assinatura e ampliar provider nos eventos documentados |
| `scheduler-worker:370` | Esperas/timers/release e configuração de grupos | Usar configurationScope genérico e mesma autoridade multi-tenant |
| `history-import-worker:395` | V1 e, no código, V2/live source dispatcher | Wiring novo obrigatório: fonte, journal, keys, origins, storage e fleet por provider |
| `lifecycle-worker:420` | Deprovision/cleanup/expurgo sob lease | Resolver adapter do snapshot, preservar KEEP/recibos e legado |
| `automation-sandbox:464` | Processo isolado para scripts | Preservar token privado, memória, rede e executor; sem credencial de WhatsApp |
| `migrate:490` | Maintenance one-shot | Separar provisionamento Broker-B da criação incondicional do DB Evolution |
| `postgres:518` | Banco Broker e roles; base fixa PostgreSQL16.4 | Banco/volume próprio Broker-B; RLS, quotas e durability; não usar DB clientes como teste |
| `redis:544` | Rate limits/cache/coordenação; AOF/noeviction | Volume/namespaces próprios; Redis não substitui journal durável PostgreSQL |
| `evolution:580` | Motor legado, volume próprio de instances | Deixar opcional/legado; adicionar serviço WAHA/GOWS pinado separado, sem reusar auth state Evolution |
| `fleet-register`, overlay:20 | Registro de engines via maintenance | Generalizar CLI/descriptor e gerar cadastro por adapter; não rodar implicitamente no startup |

Redes declaradas: edge, backend, egress, sandbox, dokploy-network (`compose.yaml:625-639`). Volumes: postgres_data, redis_data, engine_instances (`:641-647`). Preservar segmentação e limites/read-only/cap_drop; novo serviço WAHA e journal precisam storage próprio e egress/control plane explícitos. A engine e o painel de administração WAHA não devem virar URLs públicas de clientes.

S3/media e JRC Conversas são dependências externas deste Compose, configuradas por ambiente; não há MinIO nem Rails/Sidekiq como serviços no Compose Broker. A instalação Broker-B deve integrar seus endpoints e capacidades, e o pacote JR paralelo deve declarar os serviços próprios dele.

**Gaps de wiring encontrados:**

- `config/env.ts:40-41` exige Evolution mesmo se o único motor desejado for WAHA; `loadIntegrationConfig` em `integrations/runtime.ts:70-85` também. Tornar a configuração condicional por provider explicitamente, sem valores Evolution falsos.
- `app.ts:484-548` monta Evolution diretamente, e `commands/messaging-worker.ts:151,172-178`, `scheduler-worker.ts:19`, `lifecycle-worker.ts:18` fazem composições próprias. Refatorar todos os entrypoints, não apenas o servidor HTTP.
- `compose.fleet.yaml:8-19` não aplica fleet-env a history-import-worker. `compose.yaml:395-418` expõe só o legado nesse worker, sem HISTORY_SYNC_V2_ENABLED/SOURCE_KEY e contexto QR/public/media necessário ao código V2. Isso é gap do arquivo declarativo, não prova do ambiente real.
- `infra/app/provision.mjs:17-23` exige EVOLUTION_DB_PASSWORD e cria role/database Evolution sempre. Novo provisionamento precisa branch explícito para motor escolhido; preservar role/DB legado quando houver legado.
- API/workers usam a mesma imagem Broker; `infra/app/Dockerfile` copia módulos de journal específicos. Pacote novo deve copiar novas fontes/runtime/testes/licenças do WAHA/journal e verificar boot de cada entrypoint.

## 9. Preservação de todas as funcionalidades e multi-tenant

A matriz acompanhante `broker-feature-map.json` cobre cada um dos 31 diretórios de `apps/api/src/modules`, mais desdobramentos funcionais de integração e operação. Não retirar módulos do fork para obter um protótipo de envio: o objetivo é conservar o Broker completo com transporte substituível.

| Família | Fonte principal | Preservação e homologação |
|---|---|---|
| SaaS/organizações/onboarding | organizations, tenancy, provider-accounts, platform | Cadastro de múltiplas empresas, default WAHA apenas no novo produto, limites transacionais e suspensão efetiva |
| Auth/RBAC/usuários/chaves | auth, memberships, users, api-keys; tenant-transaction | Login/refresh/logout, CSRF, rate limits, role atual e key revogada continuam revalidados; tenant não é aceito do webhook |
| Planos/uso | commercial-plans, tenancy, broker | Limites de canais/usuários/mensagens/pendências, versões/overrides, sem contagem duplicada WAHA; storageBytes/aiTokens atualmente null nas views não são metering completo |
| QR e Meta | instances, reconciliation, meta-onboarding, providers | Novo QR WAHA + Evolution legado; Meta onboarding/Graph/templates/webhooks permanece funcional e independente |
| Mensagens/contatos/conversas | messaging, attendance | Entrada/saída texto+mídia, estado, histórico, external observed, humano/bot, pausa/retomada e transferência nativa |
| Grupos | whatsapp-groups | Catálogo, participação/identidade, seleção em lote, grupos atuais, automação, entrada humana e mídia |
| Histórico/custódia | history-import, history-sync, media-custody | V1/V2, paginação, live/history, byte/hash/KEEP e sem disparar automações retroativas |
| Flow/Typebot/Automações | flows, automations, automation-integrations | Editor, versões/publicação/importação/pacotes, subflows, IA/HTTP/SQL, mídia, horário, URA/times/agentes, waits e sandbox |
| JRC Conversas | integrations e flows/delegation | Conta/caixa/agentes, onboarding, QR control, embed, recibos, inbound/outbound, HUMAN/automation handoff, campanha e grupos; relatório paralelo aprofunda |
| Parceiros/API/webhooks | api-keys, partner-events, messaging/partner-* | Escopos, assinatura, eventos, replay controlado, chave idempotente, canais/cotas multi-tenant |
| Administração/monitoramento/suporte | platform, observability, broker, support, audit | Não ocultar falha de engine nem reportar Evolution para WAHA; planos, usuários, suporte e trilha continuam |
| Lifecycle/retention | lifecycle, migrations 0094/0095 | Arquivar, excluir conexão, deprovision e expurgo com regras separadas; não perder arquivos/recibos/UNKNOWN |

O catálogo de automação distingue criação disponível de compatibilidade com versões já publicadas. `packages/contracts/src/automation-node-definitions.ts:36-79` marca `sql`, `code` e `ai-agent` como indisponíveis na paleta de criação, mantendo o suporte aos grafos existentes. O fork deve conservar essa distinção. A presença de executor/importador não autoriza anunciar disponibilidade irrestrita da funcionalidade. O catálogo também inclui captura/menu, dados/JSON/expressões, HTTP, IA, espera/subflow, horário, atendimento humano, mídia, etiquetas/atributos/notas/resolução e comandos de domínio CRM.

### Invariantes multi-tenant concretos

`db/tenant-transaction.ts:16-45` exige conexão direta jrc_app, seta `app.organization_id` local à transação e só retorna depois de COMMIT. `tenancy/operational-limits.ts:4-37` consulta atividade no banco, não confia só no JWT. `instances/upstream-key.ts:3-7` gera chave opaca pelo UUID. `commands/messaging-worker.ts:34-91` possui allowlist/automatic e hash de organização para shards; `:64-72` limita lanes de espelho a um tenant. Esses mecanismos devem permanecer.

O aceite multi-cliente deve executar, no mínimo, três organizações sintéticas: A e B ativas, C suspensa; pelo menos duas sessões numa organização; contas/caixas JRC distintas; sessão WAHA com mesmo nome de exibição em tenants diferentes; eventos fora de ordem; workers concorrentes e reiniciados. Verificar:

1. Token/canal/sessão/engine de A usados em B não admitem evento, mídia, grupo ou status.
2. Revogação de usuário/API key, suspensão, archive e mudança de dono durante I/O impedem commit/dispatch indevido.
3. Mesmo provider message ID em tenants/canais/epochs diferentes não colide; ID WAHA opaco e receipt físico mantêm escopo.
4. Credenciais/logs/URLs de administração engine não aparecem no browser/API pública.
5. Um tenant com backlog/UNKNOWN/rate limit não bloqueia a varredura dos demais; quota, pool e budgets por engine são respeitados.
6. Grupo e LID nunca se tornam telefone inventado; seleção/grupo de A não é usada por B.
7. URL/mídia privada de A não pode ser baixada por B; hash e nome preservados.
8. Migração limpa e upgrade de 0098 retêm BAILEYS/META/UNKNOWN/recibos; novo default não reenvia nada.
9. Rollback de binário mantém schema compatível e objetos de custódia; nenhuma migração DOWN destrutiva.
10. Sessão a partir de GOWS precisa pareamento/estado próprios; copiar auth Evolution não é uma etapa do plano.

## 10. Sequência de implementação recomendada para Codex

1. Importar fonte/história/licenças no destino aprovado e fixar pins. Registrar ADR de WAHA_GOWS, contrato legado expandido, paridade por capacidade e fronteira de durabilidade.
2. Adicionar testes de contrato e migration com fixtures BAILEYS, META, WAHA_GOWS; resolver enum/Drizzle e probes antes do wiring produtivo.
3. Extrair portas QR genéricas e predicate comum, mantendo Evolution passante. Não fazer busca/substituição cega de literals: cada ocorrência é de contrato, negócio, codec, migration histórica ou relatório.
4. Implementar adaptadores WAHA no pin escolhido: lifecycle, identidade, texto, ACK, mídia, grupos e settings; flags de capacidades explícitas; sem retries de POST ambíguo.
5. Compor API e todos os workers/CLIs; atualizar defaults de novas organizações, UI e OpenAPI; provar regressões Meta/SaaS/Flow/parceiros.
6. Implementar fonte durável GOWS e matriz de eventos/ACK; conectar journal/live/history/media e custódia; manter opt-in até gates específicos passarem.
7. Preparar Compose completo com imagens/digests Broker-B e WAHA, storage/roles/volumes/redes próprios, profiles de maintenance/partner, probes e healthchecks por processo. Nenhum serviço de produção existente é alterado nesta etapa de desenvolvimento.
8. Homologar em ambiente descartável com múltiplos tenants, engine real de teste e JRC real de teste: receber/enviar texto, áudio, imagem, vídeo, documento, grupos, estado e histórico; executar crash/loss/restart. Teste sintético aprovado não é aceite físico.
9. Fechar task/roadmap/evidências por SHA, CI, imagem, runtime e aceite distintos; preparar rollback que conserva dados e UNKNOWN.

## 11. Testes executados e gates ainda necessários

### Executados nesta auditoria

```bash
npx vitest run packages/providers/tests/evolution-provider-adapter.test.ts packages/providers/tests/evolution-messaging.test.ts packages/providers/tests/evolution-workspace.test.ts packages/providers/tests/evolution-groups.test.ts packages/providers/tests/evolution-group-media.test.ts packages/providers/tests/messaging-media.test.ts packages/contracts/tests/contracts.test.ts packages/contracts/tests/whatsapp-groups.test.ts apps/api/tests/unit/qr-events.test.ts apps/api/tests/http/whatsapp-groups.test.ts apps/web/src/pages/WhatsAppGroups.test.tsx --maxWorkers=2
```

Resultado: 11 arquivos, 233 testes aprovados, 18,42 s.

```bash
npx vitest run apps/api/tests/unit/qr-dispatcher.test.ts apps/api/tests/unit/qr-connection-order.test.ts apps/api/tests/http/qr-origin-receipt.test.ts apps/api/tests/unit/evolution-fleet --maxWorkers=2
```

Resultado: 12 arquivos, 61 testes aprovados, 5,55 s.

```bash
node --test --test-concurrency=1 integrations/evolution-origin-journal/tests/transport.test.mjs
```

Resultado: 7 testes aprovados em um arquivo, 436,77 ms; HTTP real apenas loopback sintético. Total não sobreposto: 301 testes em 24 arquivos. Neste conjunto do agente não houve npm test completo, build/typecheck, PostgreSQL, Redis, storage S3, imagem, WAHA, Evolution real, JRC real ou WhatsApp real. O coordenador executou `npm run typecheck` separadamente com exit 0, conforme [VERIFICACAO.md](VERIFICACAO.md).

### Suítes existentes úteis para a implementação

| Gate | Arquivos existentes |
|---|---|
| Lifecycle/QR/challenge | `apps/api/tests/http/instances.test.ts`, `tests/integration/connection-leases.test.ts`, `qr-poll-fence.test.ts`; UI ConnectionDetail, ChallengePanel, InstanceWorkspace, connections/api |
| Fleet/uncertainty | `apps/api/tests/unit/evolution-fleet/*`; integração `evolution-fleet.test.ts` |
| Envio/observação/queda | `tests/unit/qr-dispatcher.test.ts`; integração `qr-outbound-observation.test.ts`, `qr-outbound-migration-upgrade.test.ts` |
| Receipt de origem | `tests/http/qr-origin-receipt.test.ts`; integração `qr-origin-receipt.test.ts`, `qr-origin-receipt-readiness.test.ts`; origin-journal transport/crash/broker-crash/postgres/ownership/provenance |
| Identidade/PN/LID | integração `qr-identity-resolution.test.ts`, `qr-identity-upgrade.test.ts`, `qr-poll-fence.test.ts` |
| Grupos | contracts/whatsapp-groups, HTTP/whatsapp-groups, UI/WhatsAppGroups; integração `whatsapp-group-catalog.test.ts`, `whatsapp-group-automation-journey.test.ts`, `whatsapp-group-events.test.ts`, `whatsapp-group-central.test.ts` |
| Mídia | providers/messaging-media e evolution-group-media; HTTP/partner-media; integração partner-media-send/store, media-custody; regressão safe-http-socket exigida por AGENTS |
| Histórico | unidade history-sync-* / history-source-runtime; integração history-sync-source-host/source/store/writer/authority/catalogue/progress-service; source-media-sink; origin-journal history-* |
| Multi-tenant/SaaS | integração `rls.test.ts`, `instance-isolation.test.ts`, `provider-account-isolation.test.ts`, `channel-facade-isolation.test.ts`, `tenant-operational-limits.test.ts`, `tenant-logical-capacity.test.ts`, `commercial-plans.test.ts`, `commercial-plans-upgrade.test.ts`, `user-auth-revocation.test.ts`, `chatwoot-worker-isolation.test.ts` |
| JRC completo | integração chatwoot-live-receipts/human-intents/onboarding/conversation-cycles, partner-messaging, central-cutover; coordenar suíte Rails/Vue do relatório JR |
| Operação | tests repository-baseline/compose-pins, compiled-workspace/entrypoint, runtime-schema/schema-status; build e bundle-security; executar checks individualmente sem restore-drill |

Suítes PostgreSQL usam `requireTestDatabaseAdminUrl` (`tests/integration/helpers/postgres.ts:19-24`) e criam DBs aleatórios jrc_test_*. O helper origin-journal ainda exige host loopback e nome admin lab_/jrc_test_. Preparar banco descartável explícito; não invocar `db:migrate:test` sem conferir URL: `db/migrate.ts:52` tem fallback para DATABASE_URL.

Exemplo de gate depois de provisionar exclusivamente o laboratório e configurar `TEST_DATABASE_ADMIN_URL` fora do source:

```bash
npm run test:integration -- apps/api/tests/integration/evolution-fleet.test.ts apps/api/tests/integration/qr-outbound-observation.test.ts apps/api/tests/integration/qr-origin-receipt.test.ts apps/api/tests/integration/whatsapp-group-catalog.test.ts apps/api/tests/integration/channel-facade-isolation.test.ts
```

Acrescentar equivalentes WAHA e gates de crash do motor pinado. As suites que importam upstream Evolution precisam do submódulo no commit exato; não registrar sua ausência como falha do produto nem remover os testes para obter verde.

## 12. Entrega e limites desta auditoria

| Artefato acompanhante | Conteúdo |
|---|---|
| `broker-provider-coupling-index.json` | 150 arquivos com 870 linhas contendo referências Evolution/Baileys; inclui migrations históricas, sem copiar segredos. É índice de revisão, não lista de substituição automática. |
| `broker-feature-map.json` | 31 módulos com preservação, trabalho proposto e aceite; arquivos de rotas, UI, commands e contratos; inventário estático de rotas e catálogo de automação. |
| `broker-dokploy-service-inventory.json` | 15 serviços base + fleet-register, dependências, volumes/redes, perfis/entrypoints e nomes de variáveis; valores de ambiente não são incluídos. |
| `build-broker-audit-indexes.py` | Gerador somente leitura dos índices sanitizados, fixado ao checkout auditado. Não executa Docker nem abre env_file. |

A auditoria demonstra o trabalho de preservação necessário e um baseline limitado aprovado. Não demonstra paridade total WAHA/GOWS nem implantação. O fechamento do Broker-B requer gates por recurso, por evento e por fronteira de durabilidade, além da homologação com vários clientes e JRC Conversas.
