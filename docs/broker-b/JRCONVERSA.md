# Auditoria de integração Broker ↔ JRConversa para Broker B

Data da análise: 2026-12-02. Escopo: leitura de fontes e evidências de CI; especificação para desenvolvimento posterior no Codex. Não houve implementação, alteração dos repositórios de origem, publicação, operação em produção, pareamento ou envio real.

## 1. Conclusões que condicionam o desenho

1. **Uma account JRConversa admite uma única origem/organização do Broker.** Não basta criar outra inbox dentro da mesma account para conectar Broker A e Broker B em paralelo. Há validação Rails, índice único no banco e bloqueio explícito de troca de origem/organização. O piloto de menor impacto é uma account dedicada ao Broker B. A alternativa é uma migração coordenada da account inteira. Suporte futuro a vários Brokers por account é um projeto adicional.
2. **O protocolo JRConversa pode ser preservado enquanto o transporte WhatsApp muda.** Controle, callback assinado, live ingress, recibos, histórico e Flow possuem contratos próprios. O JRConversa não precisa conhecer o payload bruto WAHA/GOWS se o Broker B normalizar corretamente os eventos e conservar identidade, deduplicação, revisões e estados.
3. **Há acoplamento do onboarding Broker à classificação `BAILEYS`.** `/control/resources` filtra provedores/instâncias/conexões por `BAILEYS`; o onboarding também cria e valida instâncias com esse valor. A decisão consolidada do handoff é introduzir `ProviderKind=WAHA_GOWS`, adapter/config `waha_gows`, preservando `BAILEYS` e `META` históricos. A seleção alcança descoberta, provisionamento, enums, rotas legadas explícitas e UI Broker B, além do adapter físico. A API canônica `/v1/channels` continua com a família lógica QR.
4. **Três confirmações diferentes precisam continuar separadas:** HTTP `200 {status:"accepted"}` no callback significa aceite da requisição pelo Broker; `PERSISTED` no live ingress significa mensagem persistida no JRConversa; `broker_delivery` com ID do provedor e estado `SENT`/`DELIVERED`/`READ` comprova o avanço de transporte. `MEDIA_PENDING` conserva custódia dos bytes, mas ainda não confirma mensagem publicada.
5. **Os caminhos diretos Evolution existem no JRConversa e precisam ser inventariados.** Campanhas Evolution, callbacks legados, marcadores `WAID:`, recuperação e projeção de recibos têm regras próprias. Alguns já são mutuamente excluídos pelo webhook exato e pelos bindings; remover esses guards ou ativar outro conector em paralelo pode reintroduzir envio duplicado.
6. **O commit JRConversa selecionado não está integralmente verde em CI.** O build/GHCR informado pela auditoria coordenada passou, mas os logs examinados identificam uma falha de teste frontend, um manifesto de Flow desatualizado e falhas de lint. A existência de imagem publicada não comprova gates completos nem versão em execução.

## 2. Fontes fixadas e referências

| Código | Repositório e revisão auditada | Pasta de leitura |
|---|---|---|
| Broker A | `ClaudioHideki/BrokerJRCIA` em `029818594b846ed0314d54c79d38239ddf5ec65a` | `checkout do Broker no SHA fixado` |
| JRConversa | `ClaudioHideki/jrc-conversas-lab2` em `45baa3db07587081907140dceaa2cfb63cfecfb9` | `checkout do JRConversa no SHA fixado` |
| Destino solicitado | `weltonJRC/BROKER-B-`, vazio conforme inventário da auditoria coordenada | Nenhum código publicado nesta auditoria |

As referências `B:path:linha` e `J:path:linha` abaixo se referem estritamente a essas duas revisões. Links fixos de navegação:

- [Broker A, árvore da revisão](https://github.com/ClaudioHideki/BrokerJRCIA/tree/029818594b846ed0314d54c79d38239ddf5ec65a).
- [JRConversa, árvore da revisão](https://github.com/ClaudioHideki/jrc-conversas-lab2/tree/45baa3db07587081907140dceaa2cfb63cfecfb9).
- [Contrato de controle do Broker](https://github.com/ClaudioHideki/BrokerJRCIA/blob/029818594b846ed0314d54c79d38239ddf5ec65a/packages/contracts/src/integrations/control.ts).
- [Contrato live ingress do Broker](https://github.com/ClaudioHideki/BrokerJRCIA/blob/029818594b846ed0314d54c79d38239ddf5ec65a/apps/api/src/modules/integrations/chatwoot-live-ingress.ts).
- [Contrato live ingress do JRConversa](https://github.com/ClaudioHideki/jrc-conversas-lab2/blob/45baa3db07587081907140dceaa2cfb63cfecfb9/app/services/jrc_broker/live_ingress_contract.rb).
- [Configuração e trava por account](https://github.com/ClaudioHideki/jrc-conversas-lab2/blob/45baa3db07587081907140dceaa2cfb63cfecfb9/app/services/jrc_broker/configuration.rb).

## 3. Conta, organização, inbox e identidade

### 3.1 Restrições existentes

`JrcBrokerIntegration` valida `account_id` único e `organization_id` único dentro de `broker_origin` (`J:app/models/jrc_broker_integration.rb:5–8`). O índice de `account_id` é único desde a migration de criação (`J:db/migrate/20260916163000_create_jrc_broker_integration_tables.rb:12`).

`Configuration.configure!` faz a leitura remota de `/context`, compara account, organização e origem JR, cifra o token vinculado à account e então, sob lock da account, procura **o** registro por account. Se um registro já existir com outra origem ou organização, retorna `JRC_BROKER_ALREADY_BOUND` (`J:app/services/jrc_broker/configuration.rb:33–58`).

O vínculo da inbox tem `inbox_id` único e `integration_id` único dentro da account. A inbox precisa ser `Channel::Api` e pertencer à account (`J:app/models/jrc_broker_inbox_binding.rb:6–9,41–42`). `Context.assign_binding!` também rejeita trocar a integração de uma inbox já vinculada (`J:app/services/jrc_broker/context.rb:167–173`).

O contexto lê `JrcBrokerIntegration` por account e mantém um snapshot de `broker_origin`, `organization_id`, `destination_revision` e credencial cifrada. Se a revisão remota mudou, falha com `JRC_BROKER_CONTEXT_CHANGED`. Essa revisão não pode ser inventada ou reutilizada para um destino diferente (`J:app/services/jrc_broker/context.rb:7–14,68–74,146–173`).

### 3.2 Escolhas para o projeto

| Estratégia | Compatibilidade atual | Requisito |
|---|---|---|
| Piloto Broker B em account dedicada JR | Compatível com a modelagem atual | Nova account, usuários/grants, integração, inboxes, credenciais, callbacks e dados sintéticos próprios |
| Trocar toda uma account A para B | Não é simples edição de configuração | Plano revisado de drenagem/reconciliação, preservação de custódia, alteração coordenada de bindings/revisões/Flow, corte e retorno |
| A e B na mesma account, inboxes diferentes | Não suportado pelo código atual | Novo modelo multi-Broker, migração, resolução de origem por binding, UI e protocolos novos |
| Usar apenas mais uma URL na allowlist | Insuficiente | Autoriza o destino HTTPS; não remove a unicidade nem as travas de binding |

Uma migração coordenada deve tratar mensagens incertas, `JrcBrokerWebhookObligation`, recibos live/history, tentativas em andamento, credenciais, sessões/instalações Flow, automações, grants e retenção. Apagar o binding ou a account não constitui um procedimento validado; os mecanismos de retenção bloqueiam a destruição de várias provas persistidas.

## 4. Matriz de autenticação e configuração

| Fluxo | Autenticação | Escopo/validação que deve permanecer |
|---|---|---|
| Navegador JR → Rails controle | Autenticação Rails atual; CSRF para cookies; header token/API reconhecido | `jrc_broker` habilitado globalmente e na account; policy e membership atuais; nenhuma credencial Broker no navegador |
| Rails → Broker controle | `X-JRC-API-Key`, `X-JRC-External-Actor`; `Idempotency-Key` nas mutações | Token com escopos `chatwoot:read/manage/pair/disconnect`, organização, account, destination revision, expiração/revogação |
| Rails → Broker callback | `X-Chatwoot-Timestamp`, `X-Chatwoot-Signature`, `X-Chatwoot-Delivery` | HMAC SHA256 de `timestamp + "." + raw_body`, secret da inbox e janela de 300 segundos |
| Broker → JR REST/live/history | `api_access_token` | User ativo e confirmado, admin da account, account ativa, API/webhooks habilitados; live/history revalidam autoridade dentro da transação |
| JR → Broker Flow nativo | `Authorization: Bearer <43 caracteres base64url>`; challenge e idempotency quando aplicável | Credencial/registro/sessão próprios de Flow; origem allowlisted; targets e scopes autorizados |
| Broker → JR introspection/ownership Flow | Bearer de callback registrado | Digest da credencial, registration atual, account/org/origin/revision e inboxes dentro dos targets |

Configurações a registrar como **nomes e requisitos**, nunca valores secretos:

- `JRC_BROKER_ENABLED=true`, e feature `jrc_broker` habilitada na account piloto.
- `JRC_BROKER_ALLOWED_ORIGINS`: lista de origens HTTPS exatas. Origem deve ter formato `https://host`, porta efetiva 443, sem barra final, porta explícita, path, query, fragmento ou userinfo. A origem B é adicionada ao inventário sem substituir implicitamente A (`Configuration:14–30`).
- `JRC_BROKER_CREDENTIAL_KEY`: Base64 que decodifica para exatamente 32 bytes; Rails cifra a credencial com AES-256-GCM e propósito vinculado à account. Quando a integração está habilitada, o initializer valida o credential store durante o boot (`J:config/initializers/jrc_broker.rb:1–3`; `J:app/services/jrc_broker/credential_store.rb:4–20`).
- `FRONTEND_URL`: origem canônica JRConversa que precisa coincidir com `chatwootOrigin` recebido do Broker (`Configuration:53–57`).
- `JRC_HISTORY_SYNC_V2_ENABLED=true` somente quando a capacidade histórica foi implementada e homologada. Live ingress é independente dessa flag; não anunciar histórico completo apenas porque live está funcionando (`HistorySyncV2:107–116`).
- API token do usuário de serviço JR, credencial de controle Broker, secrets HMAC de inbox e credenciais Flow são materiais diferentes.
- Credenciais Flow são cifradas por uma chave derivada de `Rails.application.key_generator` com propósito e revisão próprios (`J:app/services/jrc_flows/native_credential_store.rb:3–7,20–45`). Não é a mesma chave de configuração do Broker.
- `JRC_CAMPAIGNS_EVOLUTION_CONNECTORS` é configuração de um caminho direto legado. Não reutilizar esse conector para representar o Broker B.

O client de controle não faz retry automático de HTTP: connect 3 s, read 15 s, write 10 s e `max_retries=0`; aceita respostas 200/201/202 e limita corpo a 2.100.000 bytes (`J:app/services/jrc_broker/client.rb:14–16,144–188`). Repetição de uma mutação usa a mesma intenção e sua chave; não criar nova chave para contornar timeout.

## 5. Controle e onboarding: contrato que o Broker B deve expor

Prefixo: `/v1/integrations/chatwoot/control`.

| Método/caminho relativo | Entrada principal | Resposta/observação |
|---|---|---|
| `GET /context` | Sem query | `organizationId`, `accountId`, `destinationRevision`, `chatwootOrigin`, capabilities com `SUPPORTED/UNSUPPORTED/UNVERIFIED` |
| `GET /resources` | Sem query | `providers[{id,name}]`, `instances[{id,name,status}]`, `connections[{integrationId,inboxId,instanceId,name}]`; até 500 por lista |
| `GET /routing-context` | `integrationIds` UUIDs únicos separados por vírgula, até 100 | Binding account/org/revision + `schemaVersion:1`, `checkedAt`, rows `integrationId/channelId/inboxId/state/ownerRevision/bindingRevision` |
| `GET /onboarding` | Query opcional `includeHumanAttendance=true` | `data`, até 50 operações |
| `POST /onboarding` | Payload abaixo + idempotency | HTTP 202 e operação durável |
| `GET /onboarding/:operationId` | UUID | Operação, sem repetir a criação |
| `POST /onboarding/:operationId/recover` | `{action:"RETRY"|"RECONCILE"|"CANCEL"}` + idempotency | HTTP 202; recuperação da operação existente |
| `GET /connections/:integrationId/status` | UUID | `ConnectionHealthSchema` |
| `POST /connections/:integrationId/pair` | `{}` + idempotency | 200/202; desafio/estado; respeitar revogação antes de liberar QR |
| `GET /connections/:integrationId/pair-operations/:operationId` | UUIDs | Estado durável e ação temporária de uso único quando disponível |
| `POST /connections/:integrationId/disconnect` | `{}` + idempotency | 200/202 |
| `POST /connections/:integrationId/confirm-identity` | `{observedRevision: integer>0}` + idempotency | `{ok:true}` |
| `PUT /connections/:integrationId/agents` | `{agentIds:[positive integer]}` + idempotency | `{ok:true}`, IDs únicos, até 100 |
| `GET /connections/:integrationId/history-sync/v2/progress` | Sem query | Progresso histórico com escopo validado |
| `GET /connections/:integrationId/campaign-transport` | Sem query | `chatwoot-campaigns/v1`, ready e razão/binding/identity/owner revisions |
| `POST /connections/:integrationId/campaign-intents` | `CampaignIntentInputSchema`, ator externo numérico, idempotency | 200/201; reservar a intenção antes do callback |
| `GET /connections/:integrationId/conversations/:conversationId/campaign-messages/:messageId` | IDs positivos | Recibo `queued/sent/delivered/read/failed/blocked/unknown` |

O client Rails também usa o grupo `/connections/:id/conversations/:conversationId/attendance` e `takeovers` (create/get/complete/cancel). Preservar a fachada de atendimento e NICO junto do plano de controle; não substituir toda a pasta de integração por um adapter de mensagens mínimo. Evidência: `J:app/services/jrc_broker/client.rb:104–122`.

Payload exato de onboarding (objetos estritos; campos desconhecidos rejeitados no Broker):

```json
{
  "name": "Piloto Broker B",
  "source": {
    "kind": "NEW",
    "instanceName": "broker-b-piloto",
    "providerAccountId": "11111111-1111-4111-8111-111111111111"
  },
  "agentIds": [101],
  "replaceExistingWebhook": false,
  "humanAttendance": true
}
```

Alternativa de source: `{"kind":"EXISTING","instanceId":"<UUID>"}`. `inboxId` é opcional e positivo. `humanAttendance`, se enviado, é literalmente `true`; sua omissão é distinta da modalidade habilitada. `name` e `instanceName` têm 1–100 caracteres. `Idempotency-Key` contém 8–128 caracteres de `[A-Za-z0-9:_-]` (`B:packages/contracts/src/integrations/control.ts:42–68`).

Operação: `operationId`, `state` em `PENDING/RUNNING/FAILED/UNKNOWN/SUCCEEDED`; `stage` em `INSTANCE/ACTIVATE_CHANNEL/LINK_INBOX/ASSIGN_AGENTS/VERIFY/DONE`; `instanceId/integrationId/inboxId` anuláveis; `lastError` sanitizado. A UI consulta a mesma operação. Só vincula a inbox após `SUCCEEDED`, leitura remota com `integrationStatus=READY` e igualdade de integração/inbox/instance (`J:app/services/jrc_broker/context.rb:21–35`).

Health: inclui `integrationStatus`, `instanceStatus`, `callbackVerifiedAt`, `lastSuccessfulInboundAt`, `lastSuccessfulOutboundAt`, `transportStatus`, `checkedAt`, `lastError`, `allowedActions`, `identityStatus`, `identityRevision`, `identityApproved`, `observedNumberSuffix` e opcionais telefone/connectedAt/lastSyncAt. Uma sessão conectada não torna automaticamente o transporte `OPERATIONAL`. Estados e ações são os do schema, não os nomes brutos WAHA/GOWS (`B:packages/contracts/src/integrations/control.ts:72–102`).

### Mudança necessária no Broker

`B:apps/api/src/modules/integrations/chatwoot-control-auth.ts:116–129` restringe a descoberta a `provider='BAILEYS'`. `B:apps/api/src/modules/integrations/chatwoot-onboarding.ts:88,151–157` cria/valida apenas essa família. A implementação deve admitir explicitamente `WAHA_GOWS` a partir do novo registro de providers/capabilities, conservar `BAILEYS`/`META` para dados históricos e rotas compatíveis, expandir os enums e testar a UI Broker B. A API canônica `/v1/channels` mantém a família QR. O payload Rails pode permanecer igual porque transporta `providerAccountId` e `instanceId`, não URL/secret do provider; o Broker resolve o tipo correto pela provider account, em vez de hardcode BAILEYS no onboarding.

## 6. JRConversa → Broker: resposta humana, mídia e callback

Endpoint: `POST /v1/integrations/chatwoot/:integrationId/events`. A rota usa corpo bruto de até 1.048.576 bytes e repassa timestamp e assinatura para `ingest`; retorna `200 {"status":"accepted"}` após o aceite (`B:apps/api/src/http/routes/integrations.ts:451–474`).

Assinatura: `sha256=` seguido de 64 hex minúsculos; timestamp decimal 10–12 dígitos; diferença absoluta máxima de 300.000 ms. O hash cobre os bytes exatos do corpo. Re-serializar JSON antes de verificar a assinatura quebra esse contrato (`B:apps/api/src/modules/integrations/secrets.ts:51–73`; `J:lib/webhooks/trigger.rb:156–162`).

**Detalhe de deduplicação:** Rails envia `X-Chatwoot-Delivery`, mas a rota Broker auditada não o repassa para `ingest`. A intenção humana durável está em `content_attributes.jrc_broker_outbound.intent_id`. O desenho B não deve assumir que apenas o header de delivery é a autoridade atual de envio.

Campos de callback utilizados pelo parser: `event`, `id` da mensagem, `account.id`, `inbox.id`, `conversation.id` (número público `display_id`, não PK interno), `conversation.inbox_id` opcional, `message_type`, `private`, `content`, `content_attributes`, `attachments`, `sender`, `source_id` (`B:chatwoot-events.ts:3–20`).

Para resposta pública: `event=message_created`, `message_type=outgoing` ou `1`, `private=false`, account/inbox iguais ao binding. Texto: 1–4096 caracteres. Mídia: até 10 anexos com IDs positivos únicos e `file_type=image/audio/video/file` (file normalizado para document), legenda até 4096. Não usar as URLs do webhook como autoridade irrestrita para baixar mídia; o fluxo humano relê a mensagem persistida e suas referências ActiveStorage (`B:chatwoot-events.ts:21–76`; `B:chatwoot-human-intent.ts:24–40,51–80`).

Antes de enfileirar o envio, o Broker confirma por GET a mesma mensagem, conversa, inbox, account, usuário remetente, conteúdo e anexos. A intenção precisa estar `PENDING`, version 1, com `intent_id`, `integration_id`, `inbox_id` corretos. Notas privadas, histórico, mensagens de automação/campanha sem a autorização própria e espelhos não viram uma nova resposta humana (`B:chatwoot-human-intent.ts:9,43–80`).

`JrcBrokerWebhookObligation.capture!` grava a obrigação junto da criação da mensagem e marca `jrc_broker_outbound={version:1,state:PENDING,intent_id,integration_id,inbox_id}`. Preserva o conteúdo literal humano e recupera `display_id` persistido se a associação estava em cache com nil (`J:app/models/jrc_broker_webhook_obligation.rb:5–46`).

Worker da obrigação: lease de 5 min, até 8 tentativas, backoff limitado; contexto do binding/callback revalidado antes de HTTP. O listener genérico pula `message_created` que já tem obrigação, evitando um segundo emissor. Retornos incertos não autorizam uma nova mensagem. O botão de retry genérico retorna conflito para mensagem com obrigação/recibo (`J:app/jobs/jrc_broker/webhook_obligation_job.rb:22–79`; `J:app/listeners/webhook_listener.rb:123–135`; `J:app/controllers/api/v1/accounts/conversations/messages_controller.rb:38–57`).

O parser também possui trilhas explícitas para CSAT nativo e saudação quando habilitada. Elas precisam permanecer testadas; não classificar todas as mensagens sem usuário como erro nem liberá-las genericamente (`B:chatwoot-events.ts:33–43`).

## 7. Broker → JRConversa: live ingress, mídia e recibos

Prefixo: `/api/v1/accounts/:accountId/jrc_broker/inboxes/:inboxId/live-ingress/v1`.

| Endpoint | Entrada | Saída |
|---|---|---|
| `POST /capability` | Scope + `protocol` | Scope ecoado + account/inbox, `supports_text/media/occurred_at=true`, `max_media_bytes=16777216` |
| `POST /messages` | JSON envelope para texto; multipart `envelope` JSON + `file` para mídia | Recibo nativo `PERSISTED` ou `MEDIA_PENDING` |
| `POST /receipts/:brokerMessageId` | Scope + `protocol` + `request_hash` | Mesmo recibo; 404 se ainda não existe, 409 se conflito |

Scope obrigatório: `organization_id`, `integration_id`, `instance_id` UUIDs e `destination_revision` inteiro positivo. `protocol` é literalmente `jrc-live-ingress/1`.

Envelope exato:

```text
protocol, organization_id, integration_id, instance_id, destination_revision,
broker_message_id, conversation_id, message_type, message_origin,
content, media, request_hash, [occurred_at]
```

`broker_message_id` é UUID canônico Broker. `conversation_id` é `display_id` JR, inteiro positivo seguro para JavaScript. `message_type` é `incoming|outgoing`; `message_origin` é `LIVE|EXTERNAL_OBSERVED`; observado externo só é permitido em outgoing. `content` é UTF-8 até 65.536 **bytes**. Texto sem mídia não pode estar vazio. `occurred_at` opcional é epoch em segundos, entre zero e `now+300`, limitado a MAX_SAFE_INTEGER. Hora de publicação recebida do chamador não é aceita como prova de custódia (`J:live_ingress_contract.rb:10–59`).

`request_hash = SHA256(JSON UTF-8 canônico do envelope sem request_hash)`. Ordenar recursivamente as chaves; manter arrays na mesma ordem; não usar JSON HTML-safe Ruby. O contrato TS e Rails implementa essa mesma canonicalização (`B:chatwoot-live-ingress.ts:34–36,58–74`; `J:live_ingress_contract.rb:32–33,62–66`).

Mídia é `null` ou exatamente `{filename,mime_type,byte_size,sha256}`. Nome de 1–255 bytes sem controle/separador de diretório; MIME em minúsculas válido; bytes de 1 até 16 MiB; hash SHA256 hex minúsculo. Multipart exige apenas `envelope` e `file`; query vazia. O middleware limita JSON de wire a 512 KiB e multipart a 16 MiB + 512 KiB antes do parser, com read timeout de 10 s (`J:live_ingress_contract.rb:69–80`; `J:live_ingress_body_limit.rb:10–14,38–64`; controller:30–45).

Recibo contém: scope, `protocol`, `account_id`, `inbox_id`, `broker_message_id`, `conversation_id`, `receipt_id` UUID, `request_hash`, `state`, `message_id`. Em `PERSISTED`, `message_id` é inteiro positivo; em `MEDIA_PENDING`, nil. O Broker valida igualdade de todos os componentes antes de aceitar a resposta (`B:chatwoot-live-ingress.ts:20–25,63–69`).

A primeira gravação é serializada por account/inbox/org/integration/message; replay com mesmo hash retorna a prova existente; payload diferente para mesma chave conflita. Texto e recibo são commitados juntos. Mídia fica em escrow durável de até 64 MiB pendentes por account; scheduler recupera falha entre commit e enqueue. O executor revalida token/autoridade e bytes físicos antes de publicar. Marcador editável de mensagem legado não pode ser adotado como recibo. Há integração live/history para a mesma mensagem, sem duplicá-la (`J:live_ingress.rb:35–63,70–81,113–154`; `J:ingress_identity.rb:1–15`).

Erros: 403 `JRC_LIVE_FORBIDDEN`; 409 `JRC_LIVE_CONFLICT`; 404 `JRC_LIVE_RECEIPT_NOT_FOUND`; 429 `JRC_LIVE_MEDIA_BACKPRESSURE`; middleware pode devolver 400/408/413 `JRC_LIVE_BODY_INVALID`. O fallback genérico só é escolhido antes do despacho, quando a capability retorna 404/405. Depois de tentativa nativa incerta, consultar recibo; não alternar para POST genérico para escapar da incerteza (`B:chatwoot-live-ingress.ts:76–109`).

### ACK e status de entrega

Broker atualiza via `PATCH /api/v1/accounts/:accountId/conversations/:displayId/messages/:messageId`:

```json
{
  "status": "delivered",
  "broker_delivery": {
    "version": 1,
    "canonical_message_id": "22222222-2222-4222-8222-222222222222",
    "provider_message_id": "synthetic-provider-message-001",
    "state": "DELIVERED"
  }
}
```

Os quatro campos de `broker_delivery` são exatos; `state` precisa corresponder ao status em maiúsculas. ID do provedor é string sem whitespace/controles, até 512 caracteres; null só permitido para failed. Prova exige admin e obrigação/binding atual. Identidades canônica e provider não podem mudar. Estados avançam monotonicamente; falha tardia não rebaixa delivered/read. Erro de mídia no espelho não é apagado por ACK de transporte (`B:chatwoot-client.ts:1115–1131`; `J:conversations/messages_controller.rb:16–28`; `J:outbound_receipt.rb:5–10,50–98`).

## 8. Grupos e isolamento

Grupo é destinatário `GROUP` com JID `digits[-digits]@g.us`, sem coerção para telefone individual. `groupCentralEnvelope` calcula scope que inclui organização/canal/integração/destino/instance/identidade; contato e source têm `jrc-group-<scopehash>` e nome de exibição `Grupo · ...`. Preservar esse hash e o mapa de conversa; nome ou JID isolados não substituem o escopo (`B:apps/api/src/modules/whatsapp-groups/group-central-identity.ts:13–22`).

O worker separa história de live; não espelha estados de saída ainda `ACCEPTED/SENDING/UNKNOWN`. Valida política, identidade atual, revisão da credencial e destino antes/depois das chamadas remotas. Para grupo em modo recepção apenas, exige native live ingress. Mensagem recebida inclui apresentação do participante; saída externa recebe marcador de observação. Anexos sem legenda são apresentados com `[Anexo]` (`B:chatwoot-group-worker.ts:32–59,101–168`; `J:ingress_presentation.rb:1–22`).

Resposta humana em grupo usa `attendanceObservationId`, `attendanceKind=HUMAN_PUBLIC`, destination revision, IDs da mensagem/conversa. Texto até 4096. Mídia exige `outboundIntentId`, até 10 anexos e legenda de até 1024 neste contrato específico, menor que o limite geral do callback (`B:apps/api/src/modules/whatsapp-groups/bridge-policy.ts:3–7`).

No JR, contatos de grupos seguem acesso da conversa/inbox; o identificador e os recibos duráveis impedem tornar grupo privado público apenas editando o display. Grupos não podem passar a ser contatos globais comuns do CRM (`J:app/services/jrc_broker/group_contact_access.rb:1–34`).

Para WAHA/GOWS, homologar entrada/saída/mídia/status com grupo real de teste, participante, identidade do próprio número e reconexão. O catálogo e o conhecimento de grupo não podem ser simulados com valores hardcoded só para liberar o runtime. A migração do provider precisa preservar as condições do policy engine e não habilitar grupos automaticamente.

## 9. Histórico: protocolo separado do tráfego ao vivo

Prefixo: `/api/v1/accounts/:accountId/jrc_history_sync/v2/inboxes/:inboxId`.

| Método | Caminho | Contrato |
|---|---|---|
| GET | raiz | Capability; query com scope |
| POST | `/bootstrap` | Cria/valida contato e conversa silenciosos, com recibo |
| POST | `/messages` | Mensagem histórica canônica e recibo |
| POST | `/media` | Multipart exatamente `scope`, `metadata`, `file` |
| GET | `/receipts/:receiptId` | Consulta por receipt UUID com scope query |

Scope: `organization_id`, `integration_id`, `instance_id`, `destination_revision`, `history_account_identity` (UUID de identidade histórica, não número telefônico). Resposta anuncia `protocol=jrc-history-sync/2`. Requests JSON são limitados a 32.768 bytes; strings JSON de scope/metadata multipart a 16.384 bytes cada (`J:jrc_history_syncs_controller.rb:7–47`; `J:history_sync_contract.rb:2–5`).

Bootstrap acrescenta `broker_contact_id`, `broker_conversation_id`, `recipient`, `occurred_at`, `conversation_id` (positivo ou null). Recipient individual: `{kind:"INDIVIDUAL",jid,name}`; grupo acrescenta `group_scope` SHA256. JIDs individuais incluem `@s.whatsapp.net` e `@lid`; grupos `@g.us`. Não adivinhar uma conversa existente se o Broker não forneceu o mapeamento. Conversa histórica nova nasce `resolved`, preserva timestamp e não dispara o fluxo normal de atendimento (`J:history_sync_bootstrap.rb:5–6,27–46,49–75,112–128`).

Mensagem acrescenta `broker_conversation_id`, `broker_message_id`, `provider_message_id` (1–256), `content`, `direction=incoming|outgoing`, `participant_jid`, `occurred_at` (epoch até now), `status=sent|delivered|read|failed`. Texto é `{type:"TEXT",text}` com até 4096 caracteres. Mídia acrescenta `type:"MEDIA",caption` aos campos `reference_id,media_type,filename,mime_type,byte_size,sha256`; tipos IMAGE/AUDIO/VIDEO/DOCUMENT/STICKER, até 16 MiB (`J:history_sync_contract.rb:41–73`; `J:history_sync_media.rb:5–21`).

O hash semântico histórico exclui `status`, `instance_id` e `destination_revision`, permitindo progressão de status sem outra mensagem, mas a autoridade atual ainda verifica instance/revisão antes de cada operação. Recibo preserva custódia por account/inbox/org/integração/history identity. Importação/live compartilham lock e evidência para impedir duplicata (`J:history_sync_contract.rb:9–22`; `J:history_sync_v2.rb:85–129,143–167`).

Mídia é primeiro reservada/subida e verificada em armazenamento privado, depois vinculada à mensagem e finalizada. Hash, MIME real, tamanho e autoridade são rechecados. Limite de 200 intents históricas de mídia não prontas por account (`J:history_sync_media.rb:34–71,123–145`).

Ainda há rotas antigas `jrc_history_import/inboxes/:id` e `conversations/:id/jrc_history_import` (`J:config/routes.rb:583–590`). Não declarar equivalência ao V2. O handoff B deve escolher o contrato e registrar a capacidade real do engine para captura de histórico, relógio de origem, mídia e replay. Sincronizar QR não prova captura completa do histórico anterior.

## 10. Flow, handoff e dono da execução

O transporte de mensagens e o motor Flow têm credenciais e ciclos de vida separados. `NativeConfiguration` também é por account; mudar configuração é recusado enquanto houver registro `PENDING`, `CHALLENGE_VERIFIED` ou `ACTIVE` (`J:app/services/jrc_flows/native_configuration.rb:10–33`).

JR → Broker usa `/v1/flow-delegations` para `native-context`, challenges, `native-registrations`, `native-sessions`, grants/installations/renew/revoke. Challenge usa `X-JRC-Flow-Challenge`; editor usa `Idempotency-Key` UUID. Todos usam Bearer de 43 caracteres, origem HTTPS exata allowlisted, TLS peer verification, sem redirect e sem retry; deadline global 10 s (`J:native_client.rb:15–27,40–78,104–160`; `B:apps/api/src/http/routes/flow-native.ts:77–128`).

Editor delegado usa `/v1/delegated-flows`. Preservar listar/criar/editar, validation/simulation, publish/versions, bindings, targets, status, executions, catálogos de HTTP/AI/subflow/mídia/handoff e cutover. Scopes são `flow:read`, `flow:edit`, `flow:publish`, `flow:bind`, `flow:executions:read`. Requests de grafo até 2.200.000 bytes; controle até 16.384. Upload de mídia por canal usa octet-stream de até 16 MiB com `X-JRC-Media-Mime`, `X-JRC-Media-Kind`, `X-JRC-Media-Name` (`J:native_editor_operation.rb:8–55`; `J:native_client.rb:81–92`).

Broker → JR usa `POST /api/v1/jrc_flow_native/introspect`, `/registration-challenge`, `/installation-challenge` e `/ownership/fence|observe|retire|rollback` (`J:config/routes.rb:101–107`). Callback valida digest Bearer, registro atual e inboxes dentro do conjunto de targets; repete validação da identidade do registro depois da introspection (`J:native_callback.rb:12–36`).

Efeitos e comandos de domínio em JR: `GET /api/v1/accounts/:id/jrc_flow_effects/capabilities`, `GET /conversations/:display/jrc_flow_effects/context`, POST/GET por operação de `jrc_flow_effects`; equivalentes `jrc_domain_commands/capabilities` e create/show. Não escrever diretamente em tabelas de atendimento para substituir esses comandos (`J:config/routes.rb:591–597`).

A troca de provider deve manter o único dono da execução, revisões de ownership/profile/binding, fences e drenagem de efeitos. Estados de cutover incluem REQUESTED/FENCED/DRAINED/ACTIVATED/UNKNOWN/ROLLED_BACK/ROLLBACK_DRAINING. Um erro de ownership não deve virar fallback para outro executor. A coexistência de AgentBot/callbacks nativos e Broker exige a prova aprovada de cutover (`B:packages/contracts/src/flow-delegation.ts:53–68`; `J:app/services/jrc_flows/native_responders.rb`).

## 11. Caminhos Evolution diretos e risco de duplicidade

| Caminho | Evidência atual | Decisão a registrar para B |
|---|---|---|
| Campanhas diretas Evolution | `JrcCampaigns::EvolutionConnector` lê `JRC_CAMPAIGNS_EVOLUTION_CONNECTORS` por account/inbox e exige webhook `base_url/chatwoot/webhook/instance` | Não associar esse conector à inbox Broker B; manter o callback de B como dono do envio |
| Campanhas via Broker | `BrokerConnector` exige binding e webhook exato `broker_origin/v1/integrations/chatwoot/:integration/events`; protocolo `chatwoot-campaigns/v1` | Preservar reserve intent, callback e consulta de receipt; não usar o client Evolution como atalho |
| Mensagem já enviada por campanha Evolution | Listener e `SendReplyJob` pulam `jrc_campaign_evolution=true` | Preservar a exclusão para mensagens legadas; removê-la pode reenviar |
| Callback genérico + obrigação durável | Listener pula mensagem que já possui `JrcBrokerWebhookObligation` | Manter um único emissor; não criar simultaneamente obrigação e WebhookJob independente |
| `WAID:`/direct receipt | `DirectWaidRetryGuard`, `UnboundProviderReceipt` e `ProjectionReceipt` possuem regras separadas | `WAID:` sozinho não é prova de entrega; não normalizar tudo como envio humano novo |
| Recovery Evolution específico | `ProjectionReceipt` lê `payload.directEvolutionReceipt`; exige identidade/custódia | Criar prova equivalente de provider somente se necessária e homologada; nunca produzir um receipt Evolution fictício para WAHA |
| Integração nativa Chatwoot do engine | Não inspecionada nesta fonte porque pertence à instalação WAHA/GOWS | No piloto o engine deve encaminhar ao Broker B; ativar envio direto engine→JR exigiria outro desenho e dedupe compartilhado |

Referências: `J:app/services/jrc_campaigns/evolution_connector.rb:5–42`; `J:app/services/jrc_campaigns/broker_connector.rb:9–25,44–76`; `J:app/listeners/webhook_listener.rb:123–135`; `J:app/jobs/send_reply_job.rb:41–52`; `J:app/services/jrc_broker/unbound_provider_receipt.rb:14–27`; `J:app/services/jrc_broker/projection_receipt.rb:121–142`.

Os guards existentes tornam vários caminhos incompatíveis por configuração. A auditoria não demonstra um bug atual de envio duplicado. Ela identifica superfícies que precisam ser mantidas mutuamente exclusivas durante o desenvolvimento e o corte.

## 12. Gates e evidências atuais de CI

Consulta read-only de jobs e logs dos workflows no exact SHA JR `45baa3db07587081907140dceaa2cfb63cfecfb9`:

| Run/job | Resultado observado | Causa demonstrada / limite |
|---|---|---|
| [NICO e Broker 46902935300 / 143537198156](https://github.com/ClaudioHideki/jrc-conversas-lab2/actions/runs/46902935300/job/143537198156) | FAILURE | Etapa “Configuracao administrativa da distribuicao humana”; `ConnectionsPage.spec.js:495:22`, caso `keeps the existing flow single intent after an uncertain explicit submission`; esperado spy 1 chamada, observado 0. Etapa: 35 testes, 34 passed, 1 failed; Rails seguintes skipped |
| [Flow QR 46902935181 / 143537197514](https://github.com/ClaudioHideki/jrc-conversas-lab2/actions/runs/46902935181/job/143537197514) | FAILURE | Etapa de observador/manifestos: `Manifest is stale: config/jrc_flow_ownership_guards.json`; erro em `script/jrc_native_module_manifest.mjs:71:91`; Rails seguintes skipped |
| [Flow QR, conversation-effects / 143537197294](https://github.com/ClaudioHideki/jrc-conversas-lab2/actions/runs/46902935181/job/143537197294) | SUCCESS | Esse job passou; o workflow agregado permaneceu vermelho devido ao outro job |
| [Projetos/Portal 46902935318 / 143537198120](https://github.com/ClaudioHideki/jrc-conversas-lab2/actions/runs/46902935318/job/143537198120) | FAILURE | RuboCop Lint: 1.279 arquivos, 8 offenses (6 autocorrigíveis); AmbiguousOperatorPrecedence, NonLocalExitFromIterator, AmbiguousBlockAssociation. RSpec posteriores skipped |
| [Backoffice 46902935451 / 143537199547](https://github.com/ClaudioHideki/jrc-conversas-lab2/actions/runs/46902935451/job/143537199547) | FAILURE | Job Broker/distribuição/Flow/reconciliação falhou pelo mesmo manifesto desatualizado, antes da suite Rails |
| [Backoffice, commercial-flow / 143537200287](https://github.com/ClaudioHideki/jrc-conversas-lab2/actions/runs/46902935451/job/143537200287) | SUCCESS | Job comercial passou; não substitui os gates Broker skipped |

O agente principal verificou separadamente [build/GHCR 46898228182](https://github.com/ClaudioHideki/jrc-conversas-lab2/actions/runs/46898228182) SUCCESS e [Broker A CI 46671236870](https://github.com/ClaudioHideki/BrokerJRCIA/actions/runs/46671236870) SUCCESS. Esta subauditoria não voltou a executar essas duas consultas e não confirma runtime. Logs examinados não sustentam atribuir as falhas listadas a infraestrutura; sustentam falha de teste/gate/lint. Não foram reexecutados workflows nem alterados manifestos para fazer o gate passar.

## 13. Arquivos e testes que devem compor o handoff Codex

### Preservar contratos e comportamento

| Área | Broker | JRConversa |
|---|---|---|
| Controle/onboarding | `packages/contracts/src/integrations/control.ts`; `chatwoot-control.ts`; `chatwoot-control-auth.ts`; `chatwoot-onboarding.ts`; `chatwoot-control-service.ts` | `jrc_broker/{client,configuration,context,control,response}.rb`; controller; integration/binding/grants |
| Callbacks/intenção | `chatwoot-events.ts`, `chatwoot-human-intent.ts`, `chatwoot-runtime-event.ts`, `secrets.ts` | `jrc_broker_webhook_obligation.rb`; obligation/recovery jobs; `lib/webhooks/trigger.rb`; listener |
| Live/mídia/recibos | `chatwoot-live-ingress.ts`, `chatwoot-live-dispatch.ts`, `chatwoot-client.ts`, workers/context/media | `live_ingress*`, `ingress_identity`, `history_scope`, `jrc_broker_live_receipt`, `outbound_receipt`, `projection_receipt` |
| Histórico | `modules/history-sync/*`; contracts `history-sync-v2.ts`; legacy import se mantido | `history_sync_*`, `history_retention`, `live_history_custody`, receipts/media jobs |
| Grupos | `chatwoot-group-worker.ts`, `whatsapp-groups/{bridge-policy,group-central-identity,central-group-store,automation-runtime}.ts` | `group_contact_access`, `ingress_presentation`, RBAC/contacts e history group receipts |
| Flow/atendimento | `flow-native.ts`, `flow-delegation.ts`, modules de delegação e atendimento | `jrc_flows/native_*`, `jrc_flow_effects`, `jrc_domain_commands`, manifests/migrations ownership |

### Suítes mínimas a portar/rodar na implementação

Broker (paths completos a partir da raiz):

- `apps/api/tests/http/chatwoot-control.test.ts`, `chatwoot-pair.test.ts`, `chatwoot-attendance.test.ts`.
- `apps/api/tests/unit/chatwoot-client.test.ts`, `chatwoot-live-ingress.test.ts`, `chatwoot-live-dispatch.test.ts`, `chatwoot-human-intent.test.ts`, `chatwoot-delivery-receipt.test.ts`, `chatwoot-safe-http-socket.test.ts`.
- `apps/api/tests/integration/chatwoot-onboarding.test.ts`, `chatwoot-control-auth.test.ts`, `chatwoot-tenants.test.ts`, `chatwoot-human-intents.test.ts`, `chatwoot-live-receipts.test.ts`, `chatwoot-conversation-cycles.test.ts`, `qr-outbound-observation.test.ts`.
- `apps/api/tests/integration/chatwoot-media-matrix.test.ts`, `chatwoot-outbound-media-lab2.test.ts`, `chatwoot-private-media-retry.test.ts`, `chatwoot-group-live-lab2.test.ts`.
- `apps/api/tests/integration/history-sync-lab2.test.ts`, `history-sync-writer.test.ts`, `history-sync-authority.test.ts`, `history-source-media-sink.test.ts`; `packages/contracts/tests/history-sync-v2.test.ts`.
- `apps/api/tests/http/flow-native-http.test.ts`, `flow-native-registration-http.test.ts`, `flow-delegation.test.ts`; `apps/api/tests/integration/flow-native-installation.test.ts`, `flow-origin-capability.test.ts` e `flow-lifecycle-composition.test.ts`.

JRConversa:

- `spec/services/jrc_broker/configuration_spec.rb`, `client_spec.rb`, `context_sync_spec.rb`, `access_spec.rb`; `spec/models/jrc_broker_integration_spec.rb`.
- `spec/requests/api/v1/accounts/jrc_broker_contract_spec.rb`, `jrc_broker_spec.rb`, `jrc_broker_inbox_spec.rb`.
- `spec/models/jrc_broker_webhook_obligation_spec.rb`; `spec/jobs/jrc_broker_webhook_job_spec.rb`; `spec/services/jrc_broker/webhook_delivery_spec.rb`.
- `spec/requests/jrc_broker_live_ingress_spec.rb`, `jrc_broker_delivery_receipt_spec.rb`; `spec/services/jrc_broker/live_ingress_concurrency_spec.rb`, `outbound_receipt_spec.rb`, `live_history_interop_spec.rb`.
- `spec/requests/jrc_history_sync_v2_spec.rb`, `jrc_broker_history_retention_spec.rb`; `spec/services/jrc_broker/history_sync_contract_canonical_spec.rb`, `history_sync_media_spec.rb`, `history_media_body_limit_spec.rb`.
- `spec/requests/jrc_flow_native_boundary_spec.rb`, `jrc_flow_native_editor_installation_spec.rb`, `jrc_flow_native_ownership_spec.rb`.
- `spec/services/jrc_campaigns/broker_integration_spec.rb`, `broker_recovery_spec.rb`, `broker_message_sender_media_spec.rb`, `evolution_integration_spec.rb` para garantir coexistência legada isolada.
- `app/javascript/dashboard/components-next/jrc-broker/__tests__/ConnectionsPage.spec.js`, com atenção ao caso atualmente vermelho de intenção única.

Esses nomes são inventário de cobertura existente, não alegação de execução local. Suites de concorrência exigem bancos descartáveis específicos conforme guards do projeto. A execução deve registrar total real, falhas, pending e ambiente. `AGENTS.md` pede PostgreSQL descartável para as regressões Broker e inicialização de rbenv antes de `bundle exec` no JR.

Não executar cegamente o agregador `npm run ci:verify` nesta etapa de especificação: o `package.json:58` inclui `npm run test:restore-drill`, e o AGENTS restringe comandos agregados que acionem backup/dump/restore nesta tarefa. Para a implementação, selecionar e documentar os gates autorizados do ambiente isolado, mantendo operações de restore sob o escopo aprovado correspondente.

## 14. Critérios de aceite adicionais para WAHA/GOWS

1. Dois tenants com nomes de sessão iguais e contatos/grupos semelhantes não misturam eventos, mídia, recibos nem pairing.
2. Onboarding `NEW` e `EXISTING` mostra o provider correto, preserva primeiro ID remoto confirmado e uma intenção única após timeout/reload/duplo clique.
3. QR e código de pareamento expiram, respeitam RBAC e não vazam a operador revogado durante a requisição.
4. Troca do número pareado exige nova confirmação de identidade e invalida o uso das revisões antigas.
5. Entrada individual, saída humana e saída externa observada produzem uma mensagem canônica/espelho correspondente, sem eco de volta ao provider.
6. Callback repetido, duas workers concorrentes e queda depois do aceite provider antes do commit não provocam segundo envio físico.
7. Lost ACK de live ingress consulta o recibo; não repete por endpoint genérico. Mesmo ID com conteúdo/hash diferente conflita.
8. Testar imagem, áudio/voz, vídeo, documento, sticker se suportado, legenda, arquivo vazio, MIME incorreto, limite exato e acima do limite; bytes parciais nunca são aceitos.
9. `MEDIA_PENDING` não vira delivered/sent falso; interrupção do object storage, restart e revogação do token conservam a custódia e a pendência correta.
10. Provider ACKs repetidos/fora de ordem preservam identidade e monotonicidade; READ não regride para DELIVERED/SENT/FAILED.
11. Grupo mantém JID e participante, acesso por inbox/conversa, política e identidade; texto/mídia de humano não saem pelo caminho individual.
12. Histórico não dispara automação, callback humano, campanha, notificação indevida nem outra mensagem WhatsApp; LIVE e HISTORY do mesmo item produzem uma custódia única.
13. Reconexão do mesmo owner e troca de owner têm tratamento distinto de identidade histórica; anunciar gaps/capacidade parcial honestamente.
14. Flow tem um único executor; pause/handoff/takeover/revoke/cutover durante trabalho cancela ou reconcilia conforme contrato, sem fallback automático para outro dono.
15. Campanhas diretas Evolution, callbacks nativos do engine, webhooks de account e callbacks Broker não criam dois emissores para a inbox piloto.
16. Corrigir ou justificar com evidência as falhas do exact SHA JR antes de declarar o conjunto homologado; publicar imagem e executar gate são evidências distintas.

## 15. Limites desta auditoria

A auditoria confirma comportamento codificado nas revisões fixadas e causas observadas em logs de CI. Não confirma versão instalada, segredos, conectividade real, QR, account em produção, licença/versão de WAHA, disponibilidade de GOWS, transporte de mídia real nem completude do histórico do engine. Essas validações pertencem ao inventário do ambiente e à homologação isolada posterior. O produto pode ter mudanças após esses SHAs; qualquer nova base precisa recalcular o diff e repetir os gates relevantes.

## 16. Vetor sintético complementar

`jrconversa-contract-vector.json`, na mesma pasta deste relatório, contém requests/responses sintéticos para capability, texto live, consulta de recibo, prova de entrega e onboarding, além de limites e casos negativos. Não contém tokens, telefones nem payload de cliente e não foi enviado a qualquer serviço. O SHA256 canônico do envelope live é `6c3565572e7ea0f62a49401a3918e937a752313f647397b2376856501661c81a`; a geração em Python foi comparada com a função de canonicalização JavaScript usada pelo contrato. Esse vetor verifica a serialização/hash; não representa execução ponta a ponta nem habilita as operações dos exemplos.
