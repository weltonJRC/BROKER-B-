# Journal na origem GOWS e ponte privada — contrato proposto

**Estado: DESIGN para implementação futura no Codex. Nenhuma rota, RPC, capability ou garantia JRC definida neste documento existe no WAHA stock por efeito deste arquivo.** O piloto oficial serve à validação funcional. A produção com paridade de custódia depende do patch, das adaptações do Broker e dos gates abaixo.

Data: 02/12/2026. Baselines inspecionados: Broker `029818594b846ed0314d54c79d38239ddf5ec65a`; WAHA `985aa2de9cadd2eb9320418b669da98ed69fba30` (`2026.11.1`); GOWS `b4ef66df58ab5454151b662d81c3f31174e22491` (`v1.0.50`); WhatsMeow efetivo `0ceff98a675edfe6ca39813cb8ad25c381f7b32f`.

Os termos **DEVE**, **NÃO DEVE** e **gate** expressam requisitos deste desenho, não resultados de testes já executados. Este contrato complementa [WAHA-GOWS.md](WAHA-GOWS.md), [AUDITORIA-BROKER.md](AUDITORIA-BROKER.md) e [ACEITE.md](ACEITE.md).

## 1. Resultado pretendido e limites da promessa

Um evento coberto deve sobreviver à queda do Go, do Node, da rede privada ou do consumidor depois de seu COMMIT na origem. O Broker só libera a obrigação de origem mediante recibo correlacionado produzido depois de seu próprio COMMIT. Replay pode repetir transporte; unicidade, hashes, autoridade e recibos impedem repetir efeitos de domínio já confirmados.

Isso permite afirmar **entrega pelo menos uma vez de obrigações capturadas**, dentro da retenção e das premissas de armazenamento. Não permite afirmar exactly-once de envio WhatsApp, completude universal do histórico, disponibilidade futura de CDN, recuperação de algo nunca recebido nem um ACK WhatsApp universal condicionado ao journal. Cada classe de evento possui sua própria fronteira, enumerada na seção 12.

Há quatro confirmações diferentes:

1. **SOURCE_COMMITTED:** bytes privados e obrigação foram gravados duravelmente no PostgreSQL de origem.
2. **BROKER_COMMITTED:** o Broker assumiu a obrigação segundo seu recibo existente ou uma extensão privada específica.
3. **MEDIA_VERIFIED:** bytes de um anexo foram efetivamente lidos da custódia do Broker e conferidos por tamanho/hash.
4. **DESTINATION_RECEIPT:** o JRC Conversas confirmou seu próprio efeito/arquivo segundo o contrato de integração.

ACK do protocolo WhatsApp, HTTP 2xx, status WORKING e `message.ack` não substituem essas confirmações.

## 2. Contratos existentes que devem ser preservados

| Baseline Broker | Contrato observado | Decisão de adaptação |
|---|---|---|
| `integrations/evolution-origin-journal/src/journal.mjs` | `acceptBatch`, `claim(binding,{leaseMs})`, `finish(claim,outcome)`; AES-GCM; `synchronous_commit=on`; estados PENDING/CLAIMED/DELIVERED/BLOCKED; lease token | Implementar um adapter HTTP que preserve `claim`/`finish` para o consumidor. A captura GOWS é nova implementação de produtor; não substituir nem reinterpretar dados Evolution. |
| `.../dispatcher.mjs` | Binding antes/depois do I/O; sucesso exige `sourceEventId` igual e `durablyAccepted:true`; erro incerto retido; esgotamento vira BLOCKED | Extrair habilitação genérica/porta compartilhada mantendo wrapper legado. Não exigir uma variável fictícia Evolution para ativar WAHA. |
| `apps/api/src/modules/messaging/origin-receipt.ts` | `OriginReceiptInput`; receipt imutável na transação dos efeitos; conflitos por identidade/conteúdo; `assertOriginFactPersisted` | Reutilizar V2 para mensagens que cabem exatamente em sua projeção; nenhum ACK para evento ignorado. |
| `apps/api/src/http/routes/integrations.ts` | V1 público em `/v1/webhooks/whatsapp/:id`; dois headers juntos; SHA-256 dos bytes HTTP; apenas TEXT individual | Manter V1 inalterado. Não enviar raw WAHA, grupos, mídia, ACKs ou controles por esse caminho pretendendo obter custódia V2. |
| `.../live-projection.mjs` | `canonicalLive` V2 produz envelope mínimo, com ordem de propriedades e comparação JSON exatas; exclui vários conteúdos/protocolos | Novo codec WAHA pode produzir o mesmo DTO interno mínimo. Isso não muda a identidade do provedor para Evolution/Baileys. |
| `history-sync/contract.ts`, `source.ts`, `worker.ts` | `HistorySyncScope`, `HistorySyncChunk` v2, `HistorySourceReader.pending/acknowledge`, protocolo `jrc-history-source/2` | Implementar `WahaHistorySourceReader`; preservar scope, checksum, payloadHash, ordinal, STAGED/VALIDATED/GAP e fences. |
| `history-sync/live-media-recovery.ts` e `history-media-worker.mjs` | Descritor pendente não comprova bytes; READY exige leitura física, hash e tamanho | Trocar downloader/porta de origem; preservar duas obrigações distintas: mensagem e mídia. |
| `history-sync/runtime.ts`, `authority.ts`; migrations 0091–0095 | Autoridade de origem, geração de sessão, dono, revisão, identidade, RLS e retenção; parte pressupõe pool comum | Generalizar provider e separar transporte remoto. Não copiar a premissa de transação entre duas bases: origem e Broker estarão em PostgreSQL distintos. |
| `packages/providers/src/contracts/types.ts` | `ProviderContext.engineOperationId`, `engineIntent`, deadline e signal privados | Usar na autorização/correlação da saída. Nunca aceitar esses campos diretamente de webhook/browser. |

O retorno de live existente permanece:

```ts
type ExistingOriginReceipt = {
  status: 'accepted' | 'duplicate';
  sourceEventId: string; // UUID
  durablyAccepted: true;
};

type ExistingOriginReceiptInput = {
  sourceEventId: string;
  contentSha256: string;
  projectionVersion?: 2;
  sourceIdentity?: {
    sessionId: string; identityScopeId: string; ownerPhone: string;
  };
};
```

`sourceIdentity` só pode vir da autoridade privada, com prova do dono da sessão. O Broker atual verifica `history_source_assert` e o HMAC da identidade; o adapter deve manter verificações equivalentes dentro da transação. Não obter `ownerPhone` de uma mensagem recebida, nome de contato, metadata ou campo escolhido pelo usuário.

## 3. Topologia e responsabilidades

```mermaid
flowchart TD
    W["WhatsMeow / GOWS"] -->|"COMMIT antes de fanout"| J["PostgreSQL de origem"]
    W <-->|"RPC por socket Unix"| N["WAHA Node: ponte privada"]
    N <-->|"HTTP autenticado e limitado"| B["Broker: consumidor existente"]
    B -->|"efeitos e recibo no mesmo COMMIT"| D["PostgreSQL do Broker"]
    B -->|"ACK correlacionado"| N
```

- **Go:** captura, cifra, persiste, mantém autoridade/leases locais, fornece replay, aplica fences e executa protocolo. Descritores de mídia e estado de decrypt permanecem privados.
- **Node WAHA:** autentica HTTP, aplica políticas, valida scope, traduz HTTP para RPC local, executa/valida codec de projeção e limita respostas. Não é a única cópia do journal.
- **Broker:** resolve tenant/conexão/fleet a partir de sua autoridade persistida, consome obrigações, valida hashes e gera recibos após COMMIT. Mantém seus contratos de identidade, mídia, mensagens e JRC.
- **JRC Conversas:** continua recebendo pelo Broker. Não recebe API key WAHA nem acesso ao bridge/journal.

Não expor porta gRPC, socket Unix, pprof ou banco de origem fora do domínio privado necessário. A ponte usa a mesma porta interna HTTP do WAHA, sem router público. O Broker não lê tabelas Go diretamente e não recebe credencial PostgreSQL de origem.

## 4. Identidades, gerações e namespaces

Preservar o `HistorySyncScope` existente, sem adicionar campos a seu schema estrito por conveniência:

```ts
type HistorySyncScope = {
  organizationId: UUID; channelId: UUID; instanceId: UUID;
  engineId: string; engineGeneration: number;
  sessionGeneration: UUID; bindingFingerprint: Sha256;
  identityScopeId: UUID | null;
  historyAccountIdentity: UUID | null;
  ownerFingerprint: Sha256 | null;
};

type LegacyOriginBinding = {
  instanceId: string; instanceName: string;
  generation: number; destinationId: string; revision: number;
};
```

No baseline, `binding.generation` corresponde à geração da engine; `binding.revision` à revisão de fonte, enquanto `scope.sessionGeneration` é UUID próprio. Não misturar os três. O `instanceId` nativo do binding pode ser diferente do ID da instância Broker: o provisionador mantém o mapeamento explícito, como já faz `history_source_sessions.native_instance_id`.

Novo envelope **proposto**, externo aos tipos legados:

```ts
type WahaOriginContext = {
  providerKind: 'WAHA_GOWS';
  scope: HistorySyncScope;
  binding: LegacyOriginBinding;
  assignmentId: UUID; assignmentRevision: DecimalInt;
  brokerSourceSessionId: UUID; // history_source_sessions no Broker, não ID Go
  producerId: UUID; sessionName: string;
  sourceSessionFingerprint: Sha256;
};
```

O `providerKind` fica também na seleção de adapter/fleet. Não gravar WAHA como BAILEYS para contornar um filtro antigo.

| Identificador | Regra |
|---|---|
| `producerId` | Identidade persistida do produtor/volume de origem; não muda a cada restart. Clone/restauração com possibilidade de escritor antigo exige nova admissão/fencing. |
| `engineGeneration` | Vem da autoridade fleet. Mudança de destino/identidade/adapter que invalide o snapshot exige nova geração/revisão, conforme as regras fleet. |
| `sessionGeneration` | Nova autenticação, novo dono ou nova admissão incompatível gera novo UUID. Restart da mesma sessão autenticada não deve inventar nova geração. |
| `sourceEventId` | UUID v4 atribuído e persistido uma vez por obrigação. Retries/replay mantêm o mesmo UUID. Não usar `evt_...` WAHA como substituto. |
| `providerEventId` | Se houver, ID original WAHA/WhatsMeow; evidência, não cursor durável. |
| `providerMessageId` | ID bruto do WhatsApp. Preservar também ID serializado WAHA, chat/sender/participant, PN/LID e direção. |
| `sourceCaptureSequence` | Ordem de captura privada; não confundir com cursor de entrega ou ordinal histórico. |
| `streamSequence` | Inteiro decimal em string, por stream de entrega; nunca converter bigints arbitrários para `number` JavaScript. |
| `chunk.ordinal` | Ordinal histórico existente, começa em 0, é safe integer e pertence ao run. Não é sequência global do journal. |

`originBindingFingerprint = SHA256(JSON.stringify(normalizedBinding(binding)))` é o hash do binding no pacote legado. `scope.bindingFingerprint` é outra prova, produzida pela autoridade Broker. `historyCaptureScopeKey(scope)` usa o canonicalizador existente e zera os três campos de promoção do dono. **Não tratar esses três hashes como intercambiáveis.**

Para o bridge, definir `streamId = SHA256(canonicalJson(['jrc-waha-origin-stream/1', producerId, engineId, engineGeneration, sessionGeneration, assignmentId, assignmentRevision, lane]))`, usando algoritmo/fixtures compartilhados. Lanes mínimas: LIVE, EVENTS e HISTORY. Mídia tem obrigações próprias. Uma pendência histórica não pode bloquear live; nenhuma lane pode saltar seu primeiro item não resolvido.

Os `bigserial source_sequence` legados podem ter lacunas por rollback e são globais. Não reinterpretá-los como números contíguos. O novo `streamSequence` é alocado em contador por stream, sob lock e na mesma transação da obrigação; rollback desfaz também o incremento. Se outra implementação usar sequência com lacunas, precisa publicar explicitamente predecessores/intervalos existentes e provar o algoritmo de ACK; não pode usar `seq+1` como pressuposto silencioso.

## 5. Autenticação, autorização e assignment durável

**Não há novo segredo de autenticação HTTP.** Reutilizar `X-Api-Key` privado WAHA, validado pela implementação existente. O hash permanece no motor; o Broker possui a chave original. Não enviar essa chave a browser/JRC nem em query string.

As rotas novas exigem políticas explícitas `journal.read`, `journal.claim`, `journal.ack` e `journal.control`, mapeadas ao principal interno autorizado. Esses nomes são **novas permissões propostas**, não ações stock. A chave administrativa interna existente pode satisfazer essas permissões; uma chave stock com `read:true` não ganha automaticamente poder de confirmar/destruir journal. Uma futura chave de sessão deve ter grant explícito e ficar restrita ao assignment permitido.

Autorização efetiva = principal válido **e** assignment durável **e** engine/gerações/binding/revisão coincidentes **e** lease válido quando necessário. Campos de request expressam a expectativa do chamador; não conferem autoridade.

O provisionador cria o assignment por operação administrativa idempotente após validar a autoridade Broker. O registro no PostgreSQL de origem contém o contexto, fingerprint da engine, escopo de API permitido, revisão, estado, validade e fencing token. O Go confirma a identidade local autenticada pelo auth store e recusa owner/fingerprint diferente. Antes do pareamento, só é permitida uma admissão provisória explicitamente autorizada; promoção de identidade segue o contrato existente. Nome da sessão ou metadata nunca bastam.

O Broker mantém locks/fences de revogação através de seu COMMIT; a origem faz o mesmo em sua base. Como são bases diferentes, não há uma transação SQL única cobrindo ambas. A compensação é lease/fencing, conferência antes/depois do I/O e cutover ordenado:

1. Bloquear novos comandos/admissões no Broker e persistir revisão de revogação.
2. Revogar/quiescer o produtor antigo; obter confirmação ou tratá-lo como não confirmado.
3. Preservar obrigações e UNKNOWN antigos no namespace original.
4. Só iniciar novo escritor depois da política de ownership/cutover confirmar exclusividade. Expiração de lease não prova que um envio em trânsito foi cancelado.

Se origem e autoridade perderem comunicação, a renovação para e o produtor fecha admissão/envio ao expirar a lease. Eventos já capturados permanecem recuperáveis, mas não devem ser promovidos sob outro dono. Operação de recuperação de geração revogada precisa permissão específica e recibos no escopo original; não rebind automático ao tenant atual.

Todos os endpoints normais de start/send do WAHA devem consultar o gate JRC quando `JRC_GOWS_JOURNAL_REQUIRED=true`. Proteger apenas a rota nova e deixar `/api/sendText` ou `/api/sessions/.../start` contornar a lease seria um bypass do desenho.

## 6. Capabilities e comportamento fail closed

`GET /api/jrc/origin/v1/capabilities` é **rota proposta**. Retorno mínimo conceitual:

```ts
type OriginCapabilitiesV1 = {
  protocol: 'jrc-waha-origin/1'; schemaVersion: 1;
  providerKind: 'WAHA_GOWS';
  engine: { id: string; generation: number; producerId: UUID };
  build: {
    wahaCommit: Sha1; gowsCommit: Sha1; whatsmeowCommit: Sha1;
    patchManifestSha256: Sha256; projectionCodecSha256: Sha256;
  };
  storage: {
    kind: 'POSTGRESQL'; schemaRevision: number;
    synchronousCommit: true; fsync: true; fullPageWrites: true;
    encryptedPayloads: true;
  };
  receiptProtocols: Array<'qr-origin/2' | 'jrc-history-source/2' |
    'jrc-history-media/2' | 'jrc-waha-event/1'>;
  replay: { durable: true; stableEventIds: true; contiguousAck: true };
  eventClasses: Record<string, {
    capture: 'DISABLED' | 'ENVELOPE_COMMIT';
    protocolAck: 'UNPROVEN' | 'AFTER_ENVELOPE_COMMIT' | 'NOT_APPLICABLE';
    projection: 'BLOCKED' | 'QR_V2' | 'HISTORY_V2' | 'EVENT_V1';
    media: 'NOT_APPLICABLE' | 'DESCRIPTOR_COMMIT_THEN_BYTES';
    evidenceManifestSha256: Sha256 | null;
  }>;
  limits: {
    maxJsonBytes: number; maxPageEvents: number;
    maxLeaseMs: number; maxMediaBytes: number;
  };
};
```

Esses valores só podem ser anunciados quando implementados e testados. `true` no exemplo de tipo é requisito do perfil de produção, não resposta da imagem oficial. O digest da imagem efetivamente implantada é confrontado pelo provisionador/fleet com o manifesto de build; uma string retornada pelo processo não substitui essa evidência.

O consumidor deve comparar protocol/schema/commits/codec/capabilities exigidos antes de consumir. 404, resposta stock, schema incompatível, permissões insuficientes, banco indisponível, encryption key inválida, binding divergente ou capability obrigatória ausente resultam em **NOT_READY/BLOCKED**, sem fallback automático para webhook ou polling. `/ping` pode continuar saudável enquanto o produtor está bloqueado; readiness do Broker é outro contrato.

Classes opcionais podem permanecer desativadas com resposta clara. Não anunciar toda a matriz WAHA como durável porque o texto passou nos testes. O manifesto de homologação deve associar cada capability aos testes/commits executados.

## 7. Captura, cifragem e projeção imutável

Em `GoWS.BuildSession`, habilitar `SynchronousAck` e `EnableDecryptedEventBuffer` para os caminhos homologados. Em `Start`, registrar `AddEventHandlerWithSuccessStatus`. Em `handleEvent`, capturar antes de `go reissueEvent`, de storage assíncrono e de qualquer fanout. O callback JRC retorna sucesso somente depois de COMMIT confirmado para sua obrigação coberta.

Esqueleto **proposto**:

```go
func captureCoveredEvent(evt any) (ok bool) {
    ok = false
    defer func() {
        if recover() != nil { markDegraded("CAPTURE_PANIC"); ok = false }
    }()
    snapshot, err := snapshotBeforeMutation(evt)
    if err != nil { markDegraded("SNAPSHOT_FAILED"); return false }
    // Validação de assignment/lease e inserção sob a mesma transação de origem.
    committed, err := journal.AppendSnapshot(ctx, expectedAuthority, snapshot)
    if err != nil || !committed { markDegraded("SOURCE_COMMIT_UNCONFIRMED"); return false }
    scheduleProjectionFromJournal() // wake-up pode se perder; o poll durável recupera.
    return true
}
```

O snapshot preserva protobuf e metadados necessários, serializados de forma determinística/versionada antes de o objeto ser alterado. Dados sensíveis são cifrados com AES-256-GCM ou primitiva autenticada equivalente, nonce único e AAD com domínio, produtor, geração, capture ID e hash. Proibir auth state completo, QR, credenciais e cópias desnecessárias de chaves do dispositivo. Media key/directPath necessários para redownload ficam na parte privada cifrada, jamais em DTO público, log, erro ou métrica.

O novo segredo `JRC_GOWS_JOURNAL_ENCRYPTION_KEY` é base64 de 32 bytes, independente das chaves Broker. É entregue somente ao motor; o Broker não precisa dele. O Node pode obter material autorizado do Go pelo socket local para projetar, mas o HTTP normal só devolve DTO mínimo, referências e bytes de mídia autorizados. Broker recifra sua própria custódia com sua chave existente. Rotação exige `keyVersion` e leitura das versões anteriores ainda retidas; apagar a chave antiga antes do GC é perda de recuperabilidade.

Para reduzir alterações no codec existente, a captura Go pode gravar primeiro o raw e uma obrigação `PROJECTION_PENDING`. Um projetor Node lê o raw pelo RPC local, executa o codec fixado e anexa **uma única projeção imutável**, sob compare-and-set de `sourceRawSha256 + codecSha256`. Essa etapa não pode ser somente memória. Falha/unsupported mantém a obrigação BLOCKED/PENDING; não elimina o raw. Projeção nova após upgrade precisa migração/versão explícita, nunca mutação dos bytes cujo recibo já foi emitido.

Capture e projeção são unidades relacionadas: um raw pode produzir vários filhos (por exemplo receipts agrupados ou chunks históricos), cada um com UUID persistido. A origem não libera o raw pai enquanto filhos e referências de mídia exigidos não estiverem resolvidos conforme a política. Não regenerar filhos no replay.

## 8. Hashes: três provas distintas

| Campo | Bytes/algoritmo | Uso |
|---|---|---|
| `sourceRawSha256` | SHA-256 dos bytes exatos do snapshot privado versionado | Integridade da origem e vínculo com projeção. Não é hash do ciphertext, que muda em recifragem. |
| `projectionBytesSha256` | SHA-256 do UTF-8 JSON exato entregue como projeção; bytes persistidos | Checagem de transporte e `OriginReceiptInput.contentSha256` no adapter privado. |
| `brokerCanonicalSha256` | Para V2 live, SHA-256 de `JSON.stringify([2, canonicalLive(binding, body)])`, como o baseline | Conflito imutável no `qr_origin_receipts`. Não substituir pelo raw hash. |
| `history payloadHash/checksum` | `hashIdempotencyRequest`/canonicalizador já usado; payload completo e records respectivamente | Manter validação de `HistorySyncChunk` e recibo `jrc-history-source/2`. |
| `media.sha256` | SHA-256 dos bytes plaintext do arquivo, lidos integralmente | Custódia de mídia; ETag e URL não são equivalentes. |

A origem também mantém `factHash` sobre a identidade/conteúdo semântico imutável. Reentrega com metadata incidental diferente não pode substituir o primeiro raw: se o fato coincide, devolver o UUID original e conservar evidência adicional separada; se conteúdo/autor/chat conflitam, quarentenar como conflito. Não deduplicar por texto, timestamp aproximado ou URL de mídia.

O codec de IDs precisa suportar underscores e os aliases PN/LID comprovados. Para criação, a chave semântica inclui namespace, ID bruto, direção e identidade de conversa/autor verificada. ACK inclui estágio e participante; edit/revoke/reaction incluem evento próprio/alvo e revisão/conteúdo adequado. Um mesmo message ID aparece legitimamente em várias classes. Eventos sem ID estável recebem UUID por captura e permanecem observações idempotentes no domínio; não prometer dedup entre duas observações indistinguíveis apenas por heurística.

## 9. Ponte HTTP privada — superfície proposta

Base fixa: **`/api/jrc/origin/v1`**. Nenhuma destas rotas pertence ao WAHA stock. JSON UTF-8, `Cache-Control: no-store`, timeout/deadline, tamanho máximo, sem redirects e sem destino escolhido pelo payload. Usar `X-Api-Key`; `X-Request-Id` é correlação, não idempotência ou autoridade. GETs usam identificadores de contexto/cursor; POSTs carregam contexto esperado. Todos são confrontados com o registro server-side.

| Método e sufixo | Permissão proposta | Contrato |
|---|---|---|
| GET `/capabilities` | journal.read | Versão, build, classes e limites reais. |
| GET `/sessions/{session}/health` | journal.read | Assignment, lease, banco, projeção, backlog, mídia, gaps; sem conteúdo. |
| POST `/sessions/{session}/assignments` | journal.control | Admissão administrativa idempotente, engine/generation/revision esperadas; não inicia WhatsApp. |
| POST `/sessions/{session}/assignments/{id}/revoke` | journal.control | Revoga/fence; preserva journal e obrigações. |
| POST `/sessions/{session}/producer-lease/renew` | journal.control | Renova a lease autorizada; não reativa generation revogada. |
| POST `/sessions/{session}/claims` | journal.claim | Reivindica a primeira obrigação elegível da lane; corpo compatível com claim legado. |
| POST `/sessions/{session}/claims/{leaseToken}/finish` | journal.ack | Finaliza com RETRY/BLOCKED ou recibo durável validado para DELIVERED. |
| GET `/sessions/{session}/events` | journal.read | Replay/read-only por cursor opaco de stream; leitura não confirma custódia. |
| POST `/sessions/{session}/acknowledgements` | journal.ack | Lote opcional dos mesmos finishes/recibos; não aceita cursor alto como prova. |
| POST `/sessions/{session}/history/pending` | journal.read | Adapter de `HistorySourceReader.pending`, limite inicial 1 por tick/run. |
| POST `/sessions/{session}/history/acknowledgements` | journal.ack | Valida `jrc-history-source/2` integralmente antes de marcar chunk. |
| GET `/sessions/{session}/media/{referenceId}/content` | journal.read + escopo de mídia | Stream de bytes autorizados; sem media key/directPath; headers de tamanho/hash esperado. |
| POST `/sessions/{session}/media/{referenceId}/acknowledgements` | journal.ack | Receipt `jrc-history-media/2` ou envelope live compatível com prova física. |
| POST `/sessions/{session}/outbound/intents` | journal.control + send existente | Reserva intenção/ID/fingerprint antes de enviar; não produz side effect WhatsApp sozinho. |
| POST `/sessions/{session}/outbound/intents/{id}/dispatch` | journal.control + send existente | Despacho sob lease, com payload vinculado à intenção. |
| GET `/sessions/{session}/outbound/intents/{id}` | journal.read | Estado/evidência de envio e reconciliação; ausência não comprova não envio. |

GET de raw privado não é parte da superfície operacional. Se uma futura ferramenta de diagnóstico exigir export, terá permissão e auditoria específicas, desabilitada por padrão. Não colocar protobuf/base64 contendo chaves no endpoint de eventos normal.

Erros: 400 schema; 401 key; 403 permissão/scope; 409 geração/revisão/lease/hash em conflito; 410 cursor fora da retenção, com GAP explícito; 413 quota; 422 classe/projeção não suportada; 429 backpressure; 503 commit/capability/dependência indisponível. Não retornar 200 genérico para uma obrigação recusada. Timeout/5xx após mutação pode ser resultado incerto: reconsultar/repetir idempotentemente com os mesmos IDs.

## 10. Pseudotipos para o adapter e OpenAPI mínimo

```ts
type UUID = string;
type Sha1 = string;
type Sha256 = string;   // /^[a-f0-9]{64}$/
type DecimalInt = string; // /^[0-9]+$/, sem perda de precisão
type Lane = 'LIVE' | 'EVENTS' | 'HISTORY';

type BridgeEvent = {
  protocol: 'jrc-waha-origin/1'; schemaVersion: 1;
  context: WahaOriginContext;
  streamId: Sha256; streamSequence: DecimalInt;
  sourceCaptureId: UUID; sourceCaptureSequence: DecimalInt;
  sourceEventId: UUID; eventClass: string;
  sourceRawSha256: Sha256;
  projection: {
    codec: 'waha-gows-live-to-qr-v2' | 'waha-gows-history-to-v2' | 'waha-gows-event-v1';
    codecSha256: Sha256;
    bytesBase64: string; // somente projeção mínima, nunca raw/segredos
    sha256: Sha256;
  };
  mediaReferences: Array<{referenceId: UUID; sha256: Sha256; byteSize: number}>;
  cursor: string; // opaco e atrelado ao contexto/stream/seq/hash
};

type BridgeClaim = {
  id: UUID; scopeKey: Sha256; bindingFingerprint: Sha256;
  leaseToken: UUID; attempt: number; body: unknown;
  // Extensão de transporte, sem mudar o body legado:
  origin: BridgeEvent;
  leaseExpiresAt: string; fencingToken: DecimalInt;
};

type LegacyFinishOutcome = {
  type: 'DELIVERED' | 'RETRY' | 'BLOCKED'; category: string;
  httpStatus?: number | null; durationMs?: number; retryAfterMs?: number;
};

type BridgeFinishRequest = {
  context: WahaOriginContext; streamId: Sha256;
  sourceEventId: UUID; streamSequence: DecimalInt;
  sourceRawSha256: Sha256; projectionBytesSha256: Sha256;
  fencingToken: DecimalInt; outcome: LegacyFinishOutcome;
  receipt?: ExistingOriginReceipt | HistorySourceReceipt | PrivateEventReceipt;
};
```

`body` no claim LIVE é exatamente o objeto reconstruído dos bytes de projeção e validado pelo codec. `bindingFingerprint` externo ao claim permanece o do binding legado esperado pelo dispatcher; a prova fleet fica no `context.scope.bindingFingerprint`.

```yaml
openapi: 3.1.0
info:
  title: JRC WAHA Origin Bridge — PROPOSED
  version: 1.0.0-design
servers:
  - url: http://waha:3000/api/jrc/origin/v1
security:
  - WahaApiKey: []
paths:
  /capabilities:
    get:
      operationId: getOriginCapabilities
      responses:
        '200': {description: OriginCapabilitiesV1 validado e correspondente ao build}
        '503': {description: Capacidade obrigatória indisponível}
  /sessions/{session}/claims:
    post:
      operationId: claimOriginObligation
      parameters:
        - {name: session, in: path, required: true, schema: {type: string}}
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              additionalProperties: false
              required: [context, lane, leaseMs, requestId]
              properties:
                context: {type: object, description: WahaOriginContext; expandir schema estrito}
                lane: {type: string, enum: [LIVE, EVENTS]}
                leaseMs: {type: integer, minimum: 100, maximum: 300000}
                requestId: {type: string, format: uuid}
      responses:
        '200': {description: CLAIMED com BridgeClaim ou IDLE explícito}
        '409': {description: Scope ou lease divergente}
        '503': {description: Sem confirmação de commit}
  /sessions/{session}/claims/{leaseToken}/finish:
    post:
      operationId: finishOriginObligation
      parameters:
        - {name: session, in: path, required: true, schema: {type: string}}
        - {name: leaseToken, in: path, required: true, schema: {type: string, format: uuid}}
      requestBody:
        required: true
        content:
          application/json:
            schema: {type: object, description: BridgeFinishRequest; expandir schema estrito}
      responses:
        '200': {description: SETTLED ou ALREADY_SETTLED com cursor contíguo recalculado}
        '409': {description: STALE, conflito ou tentativa de saltar obrigação}
components:
  securitySchemes:
    WahaApiKey: {type: apiKey, in: header, name: X-Api-Key}
```

Esse OpenAPI é um recorte de desenho, não arquivo pronto para gerar servidor. Codex deve expandir os pseudotipos em schemas estritos, reutilizar os schemas Broker onde existirem e gerar testes de fixtures. Não afrouxar `additionalProperties` para aceitar raw arbitrário.

Nomes de integração propostos: `createWahaOriginBridgeClient`, `createWahaOriginJournalAdapter`, `WahaHistorySourceReader`, codec `waha-gows-live-to-qr-v2`. O adapter implementa `claim(binding,{leaseMs})` e `finish(claim,outcome)`; pode manter o recibo validado no contexto privado da tentativa ou receber um parâmetro opcional aditivo para encaminhá-lo. O dispatcher genérico precisa fornecer essa evidência ao adapter; ele não pode inventar receipt só porque `outcome.type === 'DELIVERED'`.

## 11. COMMIT, claims, replay e ACK contíguo

### 11.1 Captura

Na transação de origem: validar assignment/fencing; congelar a identidade; localizar chave semântica; comparar conteúdo se duplicada; inserir snapshot cifrado e obrigações/descritores; alocar sequência por stream; forçar `SET LOCAL synchronous_commit=on`; COMMIT. Só então retornar captura confirmada. Em erro ou conexão perdida no COMMIT, tratar resultado como não confirmado e consultar pela chave estável antes de criar nova obrigação. Não executar fanout obrigatório antes dessa confirmação.

`fsync` e `full_page_writes` devem estar ligados; durabilidade depende também do armazenamento e de sua política de falha. Uma única instância PostgreSQL com volume não prova tolerância à perda física do host. Não usar Redis, canais Go ou fila Node como autoridade.

### 11.2 Claims e leases

O primeiro item não DELIVERED da lane define o limite de avanço. Claim obtém lock, valida due time/estado, incrementa tentativa e fencing token, persiste UUID da lease e validade com relógio do banco. Repetição do mesmo `requestId` retorna a mesma resposta enquanto válida; não cria duas leases por retry HTTP incerto. Claim expirado é STALE para mutações. Retrys têm orçamento e backoff; esgotamento é BLOCKED retido, nunca drop/GC.

Há duas leases diferentes: ownership do produtor e claim do consumidor. Uma não autoriza a outra. Dois consumidores podem trabalhar em tenants/streams distintos; não podem confirmar o mesmo item com fencing antigo. Para a primeira implementação, uma obrigação em voo por lane simplifica a equivalência com o dispatcher existente.

### 11.3 Commit no Broker e resposta

O consumidor resolve contexto no Broker, confere origem/codec/hash, prepara mídia pendente quando houver, chama o ingresso privado correspondente e mantém a autoridade através do COMMIT dos efeitos/receipt. A resposta de `qr.ingest` precisa ter UUID idêntico e `durablyAccepted:true`; o adapter não aceita `{status:'accepted'}` genérico. O caminho HTTP V1 continua validando bytes exatos e seu subconjunto antigo.

Para associar raw à projeção, adicionar uma tabela privada de vínculo no Broker, conceitualmente `qr_origin_source_links`, com organization/channel/sourceEventId, providerKind, engine/session generation, assignment/revision, stream/seq, rawSha256, projectionSha256 e codecSha256. A inserção/conferência deve ocorrer **na mesma transação** do receipt/efeito correspondente. É extensão aditiva; não alterar o significado de `qr_origin_receipts.content_hash` nem rehash de registros existentes.

### 11.4 Finish e cursor

Depois do COMMIT Broker, o consumidor envia o receipt ao bridge. Go valida contexto, token, evento, hashes e tipo de recibo, grava DELIVERED e recalcula o maior prefixo contíguo resolvido. Essa operação e o avanço do checkpoint pertencem à mesma transação de origem.

ACK contíguo significa que **todas as obrigações existentes até aquele ponto possuem seus recibos exigidos**. Um cliente não pode apresentar apenas `throughSequence: 900` e apagar 899 pendências. O endpoint batch, se implementado, exige os recibos/claims individuais; qualquer conflito é recusado sem avanço parcial silencioso. O cursor de leitura não é autorização nem prova de commit.

Repetir finish depois de perder a resposta deve retornar ALREADY_SETTLED somente se token/identidade/hashes/receipt coincidem com o registro imutável. Uma lease antiga não pode substituir o settlement de outra. Um consumidor que caiu após COMMIT Broker e antes de finish reencontra o mesmo UUID; o Broker devolve duplicate correlacionado e a origem conclui com segurança.

### 11.5 Replay e retenção

Cursor opaco codifica/consulta stream, geração, sequência, revisão e hash do evento; validar integridade e correspondência server-side. Cursor desconhecido, geração errada ou intervalo já descartado vira erro/GAP explícito. Não iniciar silenciosamente do evento mais novo.

Replay retorna os mesmos UUIDs, bytes e hashes. Pode gerar novo request/delivery ID, que não entra na dedup de domínio. Eventos BLOCKED continuam visíveis. Reprocessar uma projeção só é permitido por operação auditada que preserve IDs, conflitos e efeitos existentes.

GC requer checkpoint contíguo, retenção mínima, ausência de pin de mídia/histórico/UNKNOWN e prova de que o recibo necessário foi persistido. DELIVERED de uma mensagem com mídia pendente não autoriza apagar seu descritor. Logout/deleteSession, reprovisionamento e remoção de auth não podem apagar o journal. Uma futura tarefa operacional de recuperação de backup deve verificar epochs/cursors para não permitir dois produtores nem alegar intervalo contínuo quando houve perda; esse ensaio não é autorizado pelo presente bootstrap/desenvolvimento/piloto.

## 12. Fronteiras por classe de evento

Esta matriz define o trabalho a implementar/homologar. **Nenhuma linha está aprovada por este documento.** A expressão “antes de ACK” se aplica somente ao caminho de protocolo cujo teste demonstrar essa relação; classes locais/assíncronas não ganham essa garantia por associação.

| Classe | O que deve existir no COMMIT de origem | Confirmação Broker e retenção | Limite/gate específico |
|---|---|---|---|
| Texto DM recebido/próprio observado | Identidade, direção, ID bruto, timestamp, conteúdo e raw mínimo cifrado; obrigação estável | V2 live e `assertOriginFactPersisted`; receipt na transação do fato | Direção por `fromMe`; LID sem PN não vira telefone. OWN observado não é ordem de reenviar. |
| Texto de grupo | Grupo, participante, direção, ID, timestamp e conteúdo; raw original | Fato `whatsapp_group_transport_facts` e recibo V2, mantendo autorização/catalog identity | Exigir participante em entrada. Testar conteúdo + sender-key no mesmo original; não descartar conteúdo porque há componente de protocolo. |
| Mídia DM/grupo | Envelope + referência + descriptor de redownload cifrado + tamanho/hash esperado quando disponíveis; obrigação de bytes separada | V2 pode assumir mensagem/metadados e job pendente. Só receipt físico de mídia libera descriptor/bytes de origem | `hasMedia:true`/URL/linha messaging_media não provam arquivo. `MEDIA_VERIFIED` exige ler bytes completos do destino privado e validar hash/tamanho/tipo. |
| ACK individual | ID alvo, tipo, chat/autor/direção, timestamp e fonte da evidência | Receipt privado EVENT_V1 após persistir evento de status; reconciliar estados existentes | ACK não cabe em canonicalLive. Preservar eventos fora de ordem e UNKNOWN; sucesso avança monotonicamente. |
| ACK de grupo | Todos os IDs/participantes/tipos do recibo coberto, com filhos estáveis e raw pai | Receipt por fato/filho; checkpoint do pai só após todos | Corrigir acumulador de falhas dos blocos `participants`; um READ não significa grupo inteiro lido. |
| Edit/revoke/reaction/poll/event response | Identidade do evento e alvo, conteúdo/estado, raw versionado | EVENT_V1 com efeito ou evidência privada tipada e recibo próprio | Não fingir que é criação de mensagem V2. Se handler de domínio faltar, BLOCKED/capability desativada. |
| Histórico recebido do socket | Notification/job cifrado antes da fila; depois blob baixado e chunks/descritores duráveis | `HistorySyncChunk` v2 e `jrc-history-source/2`; mídia tem ACK independente | Não apagar blob remoto só porque callback foi chamado. Progresso/isLast não provam cobertura histórica completa. |
| Estado de sessão/grupo/identidade | Observação tipada com revisão/owner evidence autorizada, timestamp e raw necessário | EVENT_V1; atualizar projeções existentes sob fence | Alguns callbacks são locais e não têm ACK WhatsApp controlável. Publicar `NOT_APPLICABLE` ou `UNPROVEN`, não garantia falsa. |
| Presença/chamada/label/status/canal | Envelope e identificação de classe se esta captura foi habilitada | Handler/receipt tipado ou retenção BLOCKED explícita | Eventos transitórios não devem bloquear LIVE. Não converter status/canal em DM para satisfazer schema V2. |
| Erro de decrypt/protocolo inválido | Evidência mínima classificada, IDs disponíveis e diagnóstico permitido | Registro de GAP/evidência; não mensagem de conteúdo inventado | `UndecryptableMessage` persistido não equivale a conteúdo recuperado. NACK/retry de protocolo têm semântica própria. |
| Intenção de saída | Comando/fingerprint/ID/lease antes do side effect; depois evidência de resultado | Ledger Broker + ledger de intenção na origem, sem envio em replay | Queda após side effect pode deixar UNKNOWN. Nenhum receipt de custódia transforma isso em exactly-once. |

O live V2 atual admite mídia com obrigação pendente: `live-media-recovery.prepare` confirma descriptor e cria job; `reconcile` posteriormente lê o objeto real. Preservar essa separação. Não atrasar toda a lane live até baixar um vídeo e não fazer GC do descriptor apenas porque a mensagem foi aceita.

Para classes não cobertas, o produto deve exibir indisponibilidade ou estado pendente, conforme o recurso. Capturar raw para investigação não significa ter aplicado o efeito de negócio nem permite devolver um receipt de mensagem aceito.

## 13. Adaptação live, histórico e recibos adicionais

### 13.1 LIVE V2 sem alterar o V1 público

O codec `waha-gows-live-to-qr-v2` transforma raw GOWS autorizado no DTO mínimo já aceito por `canonicalLive`: `event:'messages.upsert'`, `instance` igual ao binding, `data.key`, `message` mínimo e timestamp em segundos. Esse é um formato interno de compatibilidade; provider/fleet continuam WAHA_GOWS. Não reenviar raw `_data` nem inventar campos Baileys de autenticação.

Exigir equivalência byte a byte com o canonicalizador da revisão fixada. Campos PN/LID/participante só entram quando comprovados. As atuais restrições de texto, mídia, timestamp e tamanho continuam; conteúdo maior/novo gera capability não suportada/GAP explícito. O parser público não é afrouxado.

Extrair ou injetar o codec compartilhado que hoje é importado de `integrations/evolution-origin-journal`, preservando wrapper e hashes legados. O ingresso privado aplica provider gate WAHA e chama a lógica transacional existente. `OriginReceiptInput.contentSha256` é conferido sobre os bytes de projeção antes de parse; não basta confiar no valor recebido via HTTP.

`sourceIdentity.sessionId` deve apontar para `brokerSourceSessionId`, a linha autorizada no Broker. Não passar `assignmentId` Go nem UUID arbitrário nessa posição. A autoridade Broker generalizada precisa validar a referência WAHA, mantendo o caminho Evolution existente. Como o journal de origem está em outro banco, implementar `assertWahaSourceAssignment(tx,context)`/equivalente sob os locks do Broker; não executar SQL de origem com credenciais do tenant nem fingir que `history_source_assert` no banco antigo verifica um processo remoto.

### 13.2 HISTORY V2

`WahaHistorySourceReader` implementa exatamente:

```ts
interface WahaHistorySourceReader {
  pending(scope: HistorySyncScope, selection: {limit: 1; runId: UUID}): Promise<Array<{
    scopeKey: Sha256; runId: UUID; payloadHash: Sha256; chunk: unknown;
  }>>;
  acknowledge(scope: HistorySyncScope, pending: unknown,
    receipt: HistorySourceReceipt): Promise<boolean>;
}
type HistorySourceReceipt = {
  protocol: 'jrc-history-source/2'; runId: UUID; scopeKey: Sha256;
  payloadHash: Sha256; chunkId: UUID;
} & (
  {kind: 'STAGED' | 'VALIDATED'; durablyAccepted: true; checksum: Sha256} |
  {kind: 'GAP'; durablyAccepted: false; reason: string}
);
```

Conservar `schemaVersion:2`, records/limites, capturedAt, ordinal, checksum e `parseHistorySyncSourceChunk`. STAGED significa bytes privados persistidos; não owner confirmado, mídia disponível ou projeção no JRC. Falha/GAP não autoriza ACK. Chunk duplicado usa o mesmo recibo de admissão original.

`provenance:'SOCKET'` só pode ser usado para captura realmente proveniente do fluxo de socket. Uma varredura de GET `/chats/.../messages` é snapshot/reconciliação e precisa do adapter de snapshot correspondente; não se torna SOCKET mudando um campo. Polling não recupera todas as edições/ACKs nem comprova completude.

O consumidor é incorporado ao **history-import-worker existente**, com budgets independentes para LIVE, EVENTS, HISTORY e mídia. `WAHA_ORIGIN_JOURNAL_ENABLED=true` inicia LIVE/EVENTS necessários mesmo quando `HISTORY_SYNC_V2_ENABLED=false` ou um run está PAUSED/COMPLETED. O serviço consumidor não pode depender do profile opcional `history` se live é obrigatório. Não adicionar outro serviço apenas para esta ponte.

O baseline lê **`HISTORY_SYNC_SOURCE_KEY`**, base64 de 32 bytes. `HISTORY_SYNC_V2_SOURCE_KEY` não é alias reconhecido. A chave Go nova não substitui essa chave nem `INTEGRATION_ENCRYPTION_KEY`; cada caminho recebe apenas o material necessário.

### 13.3 Eventos que não são mensagens V2

Criar um recibo privado aditivo, conceitualmente:

```ts
type PrivateEventReceipt = {
  protocol: 'jrc-waha-event/1';
  kind: 'PERSISTED' | 'DUPLICATE'; durablyAccepted: true;
  sourceEventId: UUID; eventClass: string;
  streamId: Sha256; streamSequence: DecimalInt;
  sourceRawSha256: Sha256; projectionBytesSha256: Sha256;
  authorityFingerprint: Sha256;
};
```

Esse receipt só sai depois de COMMIT de payload tipado/efeito ou evidência de domínio assumida, com UNIQUE por tenant/canal/sourceEventId e comparação imutável de hashes/autoridade. ACK usa persistência de status existente; conexão/grupo usa seus serviços transacionais existentes; extensões edit/revoke/etc precisam contrato próprio. Duplicata não repete automação/efeito. Conteúdo desconhecido, ignorado ou quarentenado sem custódia equivalente não recebe `durablyAccepted:true`.

Não converter esse retorno no receipt V1 para satisfazer `createOriginDispatcher`. Pode reutilizar o algoritmo de claim/retry/finish com validador de receipt por protocolo, mantendo o wrapper legacy. O nome de um protocolo novo não redefine o significado de `qr_origin_receipts`.

## 14. Fronteira de plaintext, receipts agrupados e histórico no WhatsMeow

### 14.1 Plaintext e ratchet

Na dependência fixada, `bufferedDecrypt` pode transacionar decrypt/avanço de estado com persistência do plaintext em `EventBuffer`; após callback bem-sucedido, `decryptMessages` limpa esse plaintext. O patch deve habilitar e verificar esse caminho antes de receber sessões cobertas. Sequência desejada: **decrypt + buffer transacional → callback JRC → COMMIT do journal → retorno sucesso → limpeza do buffer/ACK no caminho homologado**.

Se o COMMIT JRC falhar ou ficar incerto, retornar false, manter a obrigação de recuperação e não limpar/confirmar como sucesso. Queda entre COMMIT e limpeza deve resultar em dedup pelo mesmo fato e UUID ao reaparecer. Não permitir que normalização de status/IDs mutile o snapshot original antes da captura; projetar sobre cópia.

O EventBuffer não é o journal JRC: sua recuperação pode depender de reentrega do ciphertext e dos metadados pelo WhatsApp. Ativar o flag sozinho não prova replay autônomo de todos os contextos nem retenção infinita. Para declarar recuperação independente nessa janela, também persistir/reconstituir o contexto completo necessário e testá-lo. Documentar precisamente a fronteira comprovada.

Esse buffer contém plaintext no auth store upstream. A cifragem do PostgreSQL JRC não o cifra automaticamente. Homologar proteção do volume/auth store ou adaptar o armazenamento do buffer para cifrar seus bytes preservando a mesma transação de decrypt; não mover o buffer para uma transação separada que quebre a atomicidade do ratchet. Chaves de mídia/raw não aparecem em logs durante falhas.

Em `client.go`, `dispatchEvent` tem `recover` e retorno nomeado; um panic pode deixar `handlerFailed=false`. O callback JRC deve recuperar panic retornando falha, e o fork deve garantir `handlerFailed=true` no recover da cadeia exigida. Testar panic antes, durante e depois do append; logar erro e continuar como sucesso é proibido.

### 14.2 Receipts agrupados

Na revisão auditada, o loop externo de `handleReceipt` faz `cancelled = cli.handleGroupedReceipt(...)` para cada bloco `participants`. Isso pode apagar falha de bloco anterior quando o posterior tem sucesso. O loop interno já acumula falhas por usuário.

Correção conceitual exigida no fork:

```go
for _, pcp := range participants {
    failed := cli.handleGroupedReceipt(*receipt, &pcp)
    cancelled = cancelled || failed
}
```

A chamada deve ocorrer mesmo quando `cancelled` já é true; não usar curto-circuito que pule processamento dos demais participantes. `SynchronousAck` e `maybeDeferredAck` precisam observar o acumulador final. Testes devem incluir falha primeiro/sucesso depois, inverso, várias pessoas, vários IDs, duplicata e COMMIT incerto. Pode haver filhos já capturados quando outro falha: replay mantém seus IDs e completa o que falta. Retrys de receipt (`ReceiptTypeRetry`) seguem caminho próprio e precisam teste específico; não estender a conclusão do receipt comum a eles.

### 14.3 Histórico assíncrono

`handleProtocolMessage` coloca `HistorySyncNotification` na fila interna e pode enviar receipt de protocolo em goroutine. `handleHistorySyncNotificationLoop` baixa o blob, chama `dispatchEvent` sem usar o retorno e depois chama `DeleteMedia`. Portanto, um patch só em `GoWS.handleEvent(events.HistorySync)` é insuficiente para afirmar captura desde a notification.

Para habilitar a capability HISTORY durável:

1. Persistir notification/contexto e job cifrado antes da fila e da confirmação de protocolo aplicável; falha não pode virar sucesso silencioso.
2. Worker durável baixa e verifica o blob, grava raw/chunks/descritores com IDs estáveis; retry não depende apenas da fila em memória.
3. Não executar `DeleteMedia` do blob enquanto seu conteúdo necessário não estiver confirmado no journal. Falha do handler/COMMIT mantém o job e a referência.
4. Provar reconnect/restart e expiração/indisponibilidade do blob com GAP explícito. Não converter progresso em cobertura total.

Se esses passos não estiverem implementados, capability HISTORY fica desativada/UNPROVEN; o piloto ainda pode observar histórico funcional sem alegar a garantia.

## 15. Saída: intenção durável, ID, UNKNOWN e reconciliação

Reutilizar o outbox e as autoridades existentes do Broker. O ledger Go é evidência local do side effect, não uma segunda automação/remessa independente.

Fluxo proposto:

1. Broker admite comando/idempotency key e registra `engineOperationId`/`engineIntent`, target e fingerprint de conteúdo sob sua lease atual.
2. Sob a mesma geração autorizada, obter ID do motor com o gerador auditado. Persistir `providerRawMessageId` antes de qualquer envio. Campo WAHA de envio é **`id`**.
3. Reservar no journal a intenção `(contexto, engineOperationId, providerRawMessageId, fingerprint)` em COMMIT. Mesmo ID/operação com outro payload é 409; mesmo comando já confirmado retorna evidência anterior.
4. Marcar DISPATCH_STARTED antes de invocar o protocolo. Validar lease/fence imediatamente antes do side effect, respeitando deadline/signal. Repetir HTTP de dispatch não pode chamar WhatsMeow novamente quando a intenção já está em voo ou UNKNOWN.
5. Se o cliente devolver aceitação, persistir resposta/ID/evidência e evento sintético de saída antes de responder ao HTTP. O stock usa `go handleEvent` depois do send: o patch precisa remover essa janela para a evidência exigida.
6. Timeout/queda após DISPATCH_STARTED sem prova final gera UNKNOWN. Reconciliar resposta, observação própria, ACK e query por ID; ausência no store eventual não prova não envio.

Estados conceituais da intenção: PREPARED, DISPATCH_STARTED, SERVER_CONFIRMED, DEFINITIVE_FAILURE, UNKNOWN. O estado conhecido antes de qualquer side effect pode admitir retry; UNKNOWN não deve voltar a fila reenviável automaticamente. A confirmação SERVER não é entrega DEVICE/READ; esses fatos chegam depois e são preservados separadamente.

Fingerprint de mídia usa bytes/hash, destinatário, caption, tipo e opções relevantes; URL assinada transitória não é identidade do anexo. O patch deve declarar/validar `id` nos DTOs de mídia, hoje propagado implicitamente. Operações sem suporte comprovado a ID/fingerprint duráveis permanecem capability limitada para saída segura.

Repetir o mesmo ID no WhatsMeow não é API de idempotência: pode executar outro envio. Mesmo com ledger, existe fronteira entre envio físico e persistência da evidência. Não resolver essa fronteira inventando sucesso, reiniciando outro engine ou prometendo exactly-once. Reenvio excepcional após UNKNOWN requer política/decisão explícita e trilha, preservando a tentativa original.

Replay de live/history, receipt de origem, reconciliação de mídia e recebimento de mensagem própria do celular **nunca** chamam send como efeito de recuperação.

## 16. Mídia: porta de bytes e recibo físico

O Go conserva descriptor autorizado e disponibiliza um stream autenticado por `referenceId`, ligado ao mesmo contexto. O Broker não escolhe URL arbitrária nem recebe `mediaKey`. A ponte verifica authority antes de abrir e ao concluir; o Broker verifica novamente dentro da transação de custódia. Mudança de scope durante download impede promoção, embora bytes privados temporários possam ter sido recebidos e devam ser descartados.

Usar limites explícitos de bytes, duração e concorrência. Os limites do baseline variam por camada: schema histórico admite até 100 MiB, enquanto coleta/download fonte atualmente impõem 16 MiB e restrições menores por tipo. Não anunciar 100 MiB apenas por ler o schema; a capability deve publicar o menor limite realmente homologado, ou ajustar todas as camadas com testes. O mesmo vale para MIME suportado.

Validar comprimento completo, SHA-256 plaintext, tipo e nome seguro. Resposta truncada/erro após parcial deve rejeitar integralmente o arquivo. Conferir leitura real do object store/bytes cifrados depois da escrita, como já fazem os workers de mídia. Respeitar as regressões de transporte seguro existentes do Broker.

Recibo existente a preservar/adaptar:

```ts
type MediaCustodyReceipt = {
  protocol: 'jrc-history-media/2'; persisted: true;
  scopeKey: Sha256; runId: UUID;
  referenceId: UUID; sha256: Sha256; byteSize: number;
};
```

No baseline, `referenceId` retornado pelo persist pode representar o ID de custódia Broker; manter mapeamento imutável com o source reference e a lease, em vez de presumir que os dois IDs são iguais. O adapter de mídia compara a correlação de origem e a prova do objeto segundo a semântica atual de `settleMedia`.

Se o blob está indisponível, registrar RETRYABLE/UNAVAILABLE/GAP com causa permitida, manter evidência e aplicar a política de retenção; nunca retornar `persisted:true` para um placeholder. “Envelope capturado” continua verdadeiro apenas no escopo dessa captura, sem alegar que o anexo foi preservado.

## 17. Transporte TLS, shutdown e configuração mínima

### Transporte

O sender stock de webhook em `WebhookPlugin.sender.ts` usa `https.Agent({rejectUnauthorized:false})` na tag auditada. Corrigir no fork: verificação TLS ligada por padrão, CA configurada quando necessário, sem fallback que aceite certificado inválido. O cliente bridge também usa validação TLS normal para HTTPS e recusa redirects. HMAC de webhook autentica corpo, mas não substitui confidencialidade/verificação do destino TLS.

O perfil Compose pode usar HTTP apenas na rede privada explicitamente autorizada entre Broker e WAHA. O transporte legado `createOriginHttpTransport` aceita HTTPS ou loopback de teste, não esse HTTP de serviço: implementar cliente privado próprio com allowlist de destino configurado e sem relaxar globalmente o transporte antigo. Comunicação entre hosts/zonas deve usar TLS verificável. Webhook stock pode ser sinal de wake-up, mas o consumidor sempre drena o journal; perder esse sinal não pode perder obrigação.

### Shutdown

`GowsSubprocess.stop()` stock espera 3.000 ms antes de SIGKILL, embora o Compose possa conceder 60 segundos. O patch deve coordenar: fechar admissão de novos sends, parar/limitar callbacks com responsabilidade pendente, concluir ou classificar transações, persistir estados UNKNOWN, terminar consumidores, fechar DB e então sair. Aumentar/rever o timeout interno em conformidade com o grace period externo; não prometer flush baseado só no Compose.

Kill -9 continua possível. Nenhuma garantia pode depender apenas de shutdown limpo: obrigações confirmadas devem sobreviver e operações de resultado incerto precisam permanecer assim após boot.

### Env e provisionamento

| Local | Variável/contrato | Requisito |
|---|---|---|
| Broker | `WAHA_BASE_URL`, `WAHA_API_KEY`, `WAHA_NODE_ID` | Usar base privada e credenciais existentes; adapter resolve assignment/fleet persistido. |
| Broker | `WAHA_ORIGIN_JOURNAL_ENABLED=true` | Novo wiring obrigatório para lane live, independente do histórico; não é env WAHA stock. |
| Broker legado/V2 | `HISTORY_SYNC_SOURCE_KEY`, `INTEGRATION_ENCRYPTION_KEY` | Nomes e formatos reais do baseline; não repassar a chave fonte legada ao Go. |
| Motor JRC | `JRC_GOWS_JOURNAL_DATABASE_URL` | PostgreSQL dedicado e role limitada; driver/sslmode explícitos. |
| Motor JRC | `JRC_GOWS_JOURNAL_REQUIRED=true` | Recusar start/send sem capabilities, assignment e commit; env proposta exige código. |
| Motor JRC | `JRC_GOWS_JOURNAL_ENCRYPTION_KEY` | **Nova variável necessária**, segredo independente base64 de 32 bytes, somente motor. |
| Provisionador | Assignment/fingerprint/revisão/gerações | Registro durável por API privada, não necessidade de novas envs de segredo/URL para o bridge. |

Não é necessária outra API key, porta ou serviço. Os nomes novos de endpoints/permissões/RPC são contratos propostos e precisam entrar no build/manifesto. A chave HMAC de webhook permanece distinta; provisionador grava `config.webhooks[].hmac.key` quando usa esse recurso.

Rodar migrations/provisionamento controlado antes de liberar produtor. `pg_isready` não valida role/schema; `/ping` não valida journal. Confirmar role sem superuser, scopes e permissões de transação. Para a DSN Go, `lib/pq` exige TLS por default; no perfil sem TLS em rede privada usar `sslmode=disable` explicitamente, ou configurar TLS verificável. Não deixar essa escolha implícita.

## 18. Gates executáveis para aceitar a implementação

| Gate | Experimento mínimo | Resultado exigido |
|---|---|---|
| Compatibilidade | Fixtures V1 text e V2 text/media/group/history antes/depois da extração de codecs | Mesmos hashes/recibos legados; nenhum raw WAHA admitido pela rota V1. |
| Identidade | Tenant/engine/generation/session/assignment trocados, LID sem PN, owner tardio e alterado | Recusa ou staging privado apropriado; nenhum merge ou promoção cruzada. |
| Capabilities | Imagem stock, protocolo faltante, schema/codec/commit divergente, banco/chave inválidos | Fail closed; zero fallback automático e zero start/send protegido. |
| Captura | Kill antes/depois do COMMIT origem; resposta DB perdida; payload original mutado após callback | Nenhum ACK falso; duplicata retorna mesmo UUID/hash; committed replay recuperável. |
| Plaintext | Queda depois do ratchet/buffer e antes do journal, depois do journal e antes da limpeza; panic | Recuperação conforme a fronteira declarada; sem marcar conteúdo perdido como capturado; panic não dá sucesso. |
| Grupo misto | Conteúdo e sender-key no mesmo original; dois autores e aliases | Conteúdo preservado, participante correto e nenhum tratamento como DM. |
| Receipt agrupado | Falha no primeiro bloco e sucesso no segundo, inverso, repetidos, vários IDs | Cancelamento acumulado; nenhum ACK do lote encobre falha; filhos deduplicados. |
| Histórico | Queda na notification/fila/download/dispatch; tentativa de DeleteMedia antes do commit | Job durável; blob retido até captura; chunks estáveis; GAP explícito se irrecuperável. |
| Transporte | HTTP response perdida, timeout, TLS inválido, redirect, corpo/hash alterado, 4xx/5xx | Sem aceite não correlacionado; TLS inválido recusado; retries com mesmos IDs. |
| Broker commit | Queda antes/depois dos efeitos/receipt, antes de finish origem, duplicatas concorrentes | Receipt e efeito atômicos; retry retorna duplicate; um efeito e nenhum envio de recuperação. |
| Cursor/ACK | ACK de seq alta com lacuna, cursor de outra geração, lease vencida, replay após GC | Recusa sem avanço indevido; GAP/410 explícito; nunca saltar para latest. |
| Média | Download parcial, byte extra, hash incorreto, URL/objeto indisponível, falha entre write e leitura | Nenhum MEDIA_VERIFIED indevido; descriptor retido e retry seguro; nenhum arquivo parcial aceito. |
| Saída | Timeout antes/depois do send físico, mesma intenção/fingerprint, conflito, resposta perdida | No máximo um dispatch pelo ledger para repetição reconhecida; UNKNOWN preservado na janela não comprovável. Não afirmar dedup WhatsApp. |
| Ownership | Revogar durante I/O, duas leases, owner antigo em partition, novo assignment | Fences aplicados; nenhum cutover silencioso com send antigo incerto; backlog preso à origem original. |
| Pressão | Buffer gRPC cheio, Node desligado, consumidor parado, disco/DB indisponível | Journal retido, backpressure observável; nenhum drop confirmado como sucesso. |
| Operação | SIGTERM curto/kill -9, chaves rotacionadas e delete/logout em ambiente de teste autorizado | Retenção/cursors corretos; um produtor; journal não apagado pelo lifecycle da sessão. Backup/restore fica em tarefa operacional futura separada. |
| Separação de lanes | Histórico pausado/profile desativado enquanto live chega | LIVE continua drenando pelo worker existente; importação não dispara envio/automação ao vivo. |

Fixtures devem ser sintéticas. Testes de DB usam PostgreSQL descartável; não executar migrações ou mensagens em produção como parte deste documento. **Não executar backup, dump, restore nem comandos agregados que os acionem em nenhum ambiente durante este bootstrap, desenvolvimento ou primeiro piloto**, conforme a restrição do AGENTS da base. Ensaios de backup/restore e recuperação pertencem a tarefa operacional separada, com escopo e autorização próprios; o requisito futuro de recuperação não é permissão para executá-los agora. Provar os casos de crash/replay aqui por falhas controladas e contagem de chamadas ao provider simulado/efeitos no Broker; homologar transporte físico isolado somente quando autorizado.

Suítes legadas a preservar incluem origin-journal `transport`, `crash`, `broker-crash`, `postgres`, `ownership`, `provenance`, history/media; Broker `qr-origin-receipt`, `qr-origin-receipt-readiness`, `qr-outbound-observation`, `history-sync-source/host/authority/store/writer` e regressões de mídia/Chatwoot. Codex deve localizar os nomes exatos na base importada e registrar executados, falhos e pulados separadamente.

Critério de fechamento: fonte e imagens fixadas, schema/capabilities implementados, testes de falha por classe aprovados, manifestos/codec/hashes correlacionados, consumidor ativo com backpressure e evidência de homologação separada de build/deploy. Até lá: **DESIGN; piloto funcional; paridade durável pendente**.

## 19. Fontes de código e rastreabilidade

Todas as afirmações sobre o baseline acima vieram de leitura dos commits fixados. Links canônicos principais:

- Broker: [journal e claims](https://github.com/ClaudioHideki/BrokerJRCIA/blob/029818594b846ed0314d54c79d38239ddf5ec65a/integrations/evolution-origin-journal/src/journal.mjs), [dispatcher](https://github.com/ClaudioHideki/BrokerJRCIA/blob/029818594b846ed0314d54c79d38239ddf5ec65a/integrations/evolution-origin-journal/src/dispatcher.mjs), [transporte V1](https://github.com/ClaudioHideki/BrokerJRCIA/blob/029818594b846ed0314d54c79d38239ddf5ec65a/integrations/evolution-origin-journal/src/http-transport.mjs).
- Broker: [receipt/validação do fato](https://github.com/ClaudioHideki/BrokerJRCIA/blob/029818594b846ed0314d54c79d38239ddf5ec65a/apps/api/src/modules/messaging/origin-receipt.ts), [rota pública](https://github.com/ClaudioHideki/BrokerJRCIA/blob/029818594b846ed0314d54c79d38239ddf5ec65a/apps/api/src/http/routes/integrations.ts), [ingresso transacional](https://github.com/ClaudioHideki/BrokerJRCIA/blob/029818594b846ed0314d54c79d38239ddf5ec65a/apps/api/src/modules/messaging/qr-service.ts), [codec live](https://github.com/ClaudioHideki/BrokerJRCIA/blob/029818594b846ed0314d54c79d38239ddf5ec65a/integrations/evolution-origin-journal/src/live-projection.mjs).
- Broker: [scope/chunk](https://github.com/ClaudioHideki/BrokerJRCIA/blob/029818594b846ed0314d54c79d38239ddf5ec65a/apps/api/src/modules/history-sync/contract.ts), [receipt histórico](https://github.com/ClaudioHideki/BrokerJRCIA/blob/029818594b846ed0314d54c79d38239ddf5ec65a/apps/api/src/modules/history-sync/source.ts), [reader/worker](https://github.com/ClaudioHideki/BrokerJRCIA/blob/029818594b846ed0314d54c79d38239ddf5ec65a/apps/api/src/modules/history-sync/worker.ts), [runtime/env](https://github.com/ClaudioHideki/BrokerJRCIA/blob/029818594b846ed0314d54c79d38239ddf5ec65a/apps/api/src/modules/history-sync/runtime.ts).
- Broker: [autoridade e gerações](https://github.com/ClaudioHideki/BrokerJRCIA/blob/029818594b846ed0314d54c79d38239ddf5ec65a/apps/api/drizzle/migrations/0091_history_source_authority.sql), [mídia live](https://github.com/ClaudioHideki/BrokerJRCIA/blob/029818594b846ed0314d54c79d38239ddf5ec65a/apps/api/src/modules/history-sync/live-media-recovery.ts), [coleta e receipt de bytes](https://github.com/ClaudioHideki/BrokerJRCIA/blob/029818594b846ed0314d54c79d38239ddf5ec65a/integrations/evolution-origin-journal/src/history-media-worker.mjs), [descritor/settle](https://github.com/ClaudioHideki/BrokerJRCIA/blob/029818594b846ed0314d54c79d38239ddf5ec65a/integrations/evolution-origin-journal/src/history-source-media.mjs), [contexto de saída](https://github.com/ClaudioHideki/BrokerJRCIA/blob/029818594b846ed0314d54c79d38239ddf5ec65a/packages/providers/src/contracts/types.ts).
- GOWS: [BuildSession/Start/handleEvent/SendMessage](https://github.com/devlikeapro/gows-plus/blob/b4ef66df58ab5454151b662d81c3f31174e22491/src/gows/gows.go), [stream e descarte](https://github.com/devlikeapro/gows-plus/blob/b4ef66df58ab5454151b662d81c3f31174e22491/src/server/events.go), [store assíncrono](https://github.com/devlikeapro/gows-plus/blob/b4ef66df58ab5454151b662d81c3f31174e22491/src/gows/storage_event_handler.go).
- WhatsMeow: [flags/callbacks/recover](https://github.com/devlikeapro/whatsmeow/blob/0ceff98a675edfe6ca39813cb8ad25c381f7b32f/client.go), [decrypt/EventBuffer/history notification e DeleteMedia](https://github.com/devlikeapro/whatsmeow/blob/0ceff98a675edfe6ca39813cb8ad25c381f7b32f/message.go), [receipts agrupados e ACK](https://github.com/devlikeapro/whatsmeow/blob/0ceff98a675edfe6ca39813cb8ad25c381f7b32f/receipt.go).
- WAHA: [webhook e TLS](https://github.com/devlikeapro/waha/blob/985aa2de9cadd2eb9320418b669da98ed69fba30/src/modules/waha-webhook/WebhookPlugin.sender.ts), [stop de 3 segundos](https://github.com/devlikeapro/waha/blob/985aa2de9cadd2eb9320418b669da98ed69fba30/src/core/engines/gows/GowsSubprocess.ts), [ações de API key existentes](https://github.com/devlikeapro/waha/blob/985aa2de9cadd2eb9320418b669da98ed69fba30/src/structures/apikeys.dto.ts).

Nenhuma leitura de fonte substitui os testes de execução listados. Mudança de qualquer commit, codec ou fronteira de decrypt/ACK exige reabrir os gates afetados antes de preservar a mesma capability de produção.
