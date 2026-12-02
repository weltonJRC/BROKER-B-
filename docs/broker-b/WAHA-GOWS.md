# Contrato WAHA/GOWS para Broker-B JRC

Data da auditoria: **2 de dezembro de 2026**. Estado: **pesquisa de fontes, código e artefatos publicados; sem execução de container, pareamento ou envio WhatsApp**.

Este documento fixa o contrato do fornecedor que o Codex deve implementar no adaptador. Exemplos são sintéticos. Propostas de journal, outbox e integração JRC estão marcadas como **proposta**, e não como recursos já existentes no WAHA.

## 1. Conclusões que mudam o desenho

1. A release mais recente confirmada é **WAHA 2026.11.1**, publicada em 2026-12-02, commit **985aa2de9cadd2eb9320418b669da98ed69fba30**. Ela fixa **devlikeapro/gows-plus v1.0.50**, commit **b4ef66df58ab5454151b662d81c3f31174e22491**. [S01–S03]
2. A imagem pública **devlikeapro/waha:gows-2026.11.1** está publicada. A variante ARM é outra tag, **gows-arm-2026.11.1**. Cada índice tem uma única plataforma executável; o item unknown/unknown é atestado OCI. Digests foram conferidos no registry, inclusive SHA-256 dos bytes dos manifests. [S04–S06]
3. Recursos antes Plus estão incluídos na imagem pública desde **2026.6.1**. Não é necessária assinatura Plus para usá-los. WAHA e gows-plus possuem código público e licença Apache-2.0. O Dockerfile WAHA baixa o binário GOWS publicado; compilar integralmente o componente Go exige uma etapa própria. [S07–S09]
4. O GOWS suporta ID de saída pregerado no campo **id**, não no campo messageId. Há **GET /api/{session}/new-message-id**. Texto declara esse campo no DTO; o caminho interno de mídia também o propaga, mas seus DTOs não o documentam. É necessário teste de contrato de mídia antes de homologar esse suporte. [S10–S12]
5. **ID conhecido não equivale a envio idempotente.** A API não possui ledger de idempotência de requisições. Timeout pode ocorrer depois do envio físico. O store de mensagens de saída só é alimentado depois de sucesso no SendMessage; ausência no GET não prova que nada foi enviado. [S12–S14]
6. Webhooks padrão têm retries em memória e erro final apenas logado. O canal gRPC interno descarta eventos quando o listener está cheio. O store GOWS de mensagens é atualizado de forma assíncrona e não constitui journal de eventos nem confirmação durável antes da emissão. **Piloto com webhook é possível; paridade com o journal na origem do Broker exige patch.** [S15–S18]
7. O motor mantém **from = chat** inclusive em mensagens próprias. Em DM, **to = null** e **participant = null**; em grupo, to e participant representam o participante. O adaptador deve derivar direção de **fromMe**, não de comparação entre from e o número próprio. [S11]
8. **/health não comprova WhatsApp WORKING, saúde do gRPC, PostgreSQL nem entrega.** Monitora principalmente espaço dos arquivos; há indicadores de Mongo no código genérico, embora GOWS não suporte session store Mongo. [S19–S21]
9. JRConversa deve receber eventos e enviar comandos **através do Broker**. Não habilitar simultaneamente o app Chatwoot interno do WAHA para a mesma conexão. Há escopo de chaves por sessão, mas isso não substitui isolamento, autorização e ledger por tenant no Broker. [S22–S24]

## 2. Versões e identidade da imagem

| Componente | Pin auditado | Evidência |
|---|---|---|
| WAHA | 2026.11.1 / 985aa2de9cadd2eb9320418b669da98ed69fba30 | release e clone da tag |
| GOWS | v1.0.50 / b4ef66df58ab5454151b662d81c3f31174e22491 | waha.config.json e clone da tag |
| WhatsMeow efetivamente compilado | github.com/devlikeapro/whatsmeow v0.0.0-20261202034504-0ceff98a675e | replace no src/go.mod GOWS |
| Commit completo WhatsMeow | 0ceff98a675edfe6ca39813cb8ad25c381f7b32f | GitHub commit API |
| Go no Dockerfile GOWS | 1.26.10-bookworm | Dockerfile da tag |
| Go module / toolchain | go 1.26.0 / go1.26.10 | src/go.mod |
| Node da imagem GOWS publicada | 24.22.3 | blob de configuração OCI |
| Yarn da imagem publicada | 1.22.22 | blob de configuração OCI |
| Licença declarada WAHA/GOWS | Apache-2.0 | LICENSE e label OCI |

O require nominal de go.mau.fi/whatsmeow no go.mod não é a dependência efetiva: o replace aponta para o fork acima. Isso deve constar do lock de versões e da análise de mudanças.

| Variante | Plataforma | Digest do índice OCI | Digest do manifest executável |
|---|---|---|---|
| gows-2026.11.1 | linux/amd64 | sha256:21fe3a3be3f500764ab7705609ad045e147845726423e896a90f7ba4ca179b76 | sha256:c1a5ec9829927917cac14cd368d1bd15aa935b33e78db251494b20dba3302c21 |
| gows-arm-2026.11.1 | linux/arm64 | sha256:748ea1b7d5d58fda52f1041a6e69c9d84fd8d491fdef055086b25b683e4df720 | sha256:b29474ab937c09ac07089724336a85f58a14c2bb6177fc2c9031fab2c69ec347 |

Exemplo de pin AMD64:

~~~yaml
image: devlikeapro/waha:gows-2026.11.1@sha256:21fe3a3be3f500764ab7705609ad045e147845726423e896a90f7ba4ca179b76
platform: linux/amd64
~~~

O workflow usa USE_BROWSER=none e WHATSAPP_DEFAULT_ENGINE=GOWS para essas variantes. latest/arm incluem Chromium e usam WEBJS por padrão. O processo HTTP continua sendo Node/NestJS; ele gerencia o subprocesso Go e comunica-se por gRPC em socket Unix. A troca não transforma o Broker nem todo o WAHA em Go.

As evidências HTTP completas estão em docker-evidence. A verificação não baixou todas as camadas, não reproduziu o build e não provou equivalência entre binário compilado localmente e binário distribuído.

## 3. Matriz completa de capacidades

Legenda: **I** = caminho implementado na tag, ainda requer homologação operacional; **L** = implementado com limite; **N** = não implementado pelo GOWS ou rota inexistente; **A** = administração do WAHA, independente do motor. Nunca converter I em “homologado” automaticamente. O inventário JSON separado lista as rotas declaradas nos controllers.

| Categoria | Rotas principais | GOWS | Limites/contrato para Broker e JRConversa |
|---|---|---|---|
| Sessões | GET/POST /api/sessions; GET/PUT/DELETE /api/sessions/{session}; POST .../start, stop, restart, logout; GET .../me | I | Atualização é PUT. DELETE para e desloga. Sessão já autenticada não pode ser copiada de Evolution/Baileys como se fosse compatível. |
| Pareamento | GET /api/{session}/auth/qr; POST .../request-code; GET .../passkey/challenge; POST .../passkey; GET .../passkey/confirmation; POST .../passkey/confirm | I/L | QR, código e fluxos passkey são contratos diferentes. Passkey depende da origem web.whatsapp.com no cliente WebAuthn. Não tratar todo estado fora WORKING como “offline”. |
| Texto | POST /api/sendText; GET /api/{session}/new-message-id | I | session, chatId, text, id opcional, mentions, reply_to, linkPreview, linkPreviewHighQuality. Resposta GOWS mínima {id,_data}. |
| Mídia imagem/documento | POST /api/sendImage; /api/sendFile | I/L | file.url OU file.data base64, mimetype e filename; caption, reply_to, mentions. id encaminhado internamente, não declarado nesses DTOs. Não marcar suporte a id de mídia homologado sem fixture real. |
| Voz/vídeo/sticker | POST /api/sendVoice; /api/sendVideo; /api/sendSticker; POST /api/{session}/media/convert/voice ou video | I/L | convert usa ffmpeg para voz/vídeo; video.asNote produz nota redonda. Sticker deve ser WebP; não há conversão PNG/JPEG nessa rota. |
| Resposta/encaminhamento | POST /api/reply; /api/forwardMessage; reply_to nos envios | I/L | Reply aceita ID completo ou bruto no GOWS. Forward é implementado na tag apesar da tabela de documentação atrasada; depende da mensagem no store. Poll e tipos sem suporte de forward são recusados. |
| Reação | PUT /api/reaction | I | session, messageId, reaction; vazio remove reação. Eventos em message.reaction, não como texto normal. |
| Editar/excluir mensagem | PUT/DELETE /api/{session}/chats/{chatId}/messages/{messageId} | I/L | Direitos/janelas do WhatsApp se aplicam. Excluir mensagem é distinto de apagar todo histórico. |
| Marcar lida/tocada | POST /api/sendSeen; POST /api/{session}/chats/{chatId}/messages/read | I/L | messageIds, type read ou played. played novo em 2026.11.1 requer IDs; preservar participante de grupo. Não inferir leitura de entrega. |
| Poll | POST /api/sendPoll; /api/sendPollVote | I/L | Poll tem 2–12 opções, nome até 255 e opções até 100 caracteres, opções únicas. Votos exigem secrets/store; channel poll pode requerer pollServerId. |
| Localização/vCard | POST /api/sendLocation; /api/sendContactVcard | I | Localização estática latitude, longitude, title; contatos estruturados ou vCard. Não prometer live location por essa rota. |
| Listas/botões | POST /api/sendList; /api/sendButtons; /api/send/buttons/reply | L/N | Lista implementada apenas em DM; grupos, broadcast e canais recusados. sendButtons herda NotImplemented; sendButtonsReply lança NotImplemented antes do código residual. Fallback de produto: texto ou poll. |
| Preview link | POST /api/send/link-custom-preview; linkPreview em sendText | I/L | Preview customizado precisa text contendo preview.url; timeout do fetch configurável no Go. Rota legada sendLinkPreview não deve ser contrato novo. |
| Chats/histórico | GET /api/{session}/chats; .../overview; POST .../overview; GET .../{chatId}/picture; .../{chatId}/messages; .../{chatId}/messages/{messageId}; POST .../{chatId}/unread | I/L | Consulta do store GOWS; chatId=all funciona. Paginação offset/limit, merge PN/LID padrão true. Histórico não é journal de eventos e pode ser incompleto. |
| Operações de chat indisponíveis | DELETE .../chats/{chatId}; DELETE .../{chatId}/messages; POST .../{chatId}/archive, unarchive; POST .../messages/{messageId}/pin, unpin; PUT /api/star | N | Métodos base lançam NotImplemented e não são sobrescritos no GOWS. O Broker/JR pode ter estado próprio de arquivamento, mas não deve apresentá-lo como ação WhatsApp executada. |
| Contatos/LID | GET /api/contacts, /all, /check-exists, /profile-picture; GET/PUT /api/{session}/contacts/{id}; GET /api/{session}/lids, /count, /{lid}, /pn/{phoneNumber} | I/L | Contato básico pode existir no resultado sem conta WhatsApp: check-exists é outra operação. PUT altera agenda do telefone; depende de sync. LID sem PN continua entidade válida. |
| Sobre/bloqueio contato | GET /api/contacts/about; POST /api/contacts/block, unblock | N | Sem implementação GOWS na tag. Não marcar disponíveis apenas porque o controller genérico existe. |
| Grupos | POST/GET /api/{session}/groups; GET .../count, .../{id}, .../join-info; POST .../join, .../refresh, .../{id}/leave | I/L | Create/join/list/get/refresh/leave implementados; DELETE .../groups/{id} lança NotImplemented. |
| Configuração grupos | PUT .../{id}/subject, description, picture; DELETE .../{id}/picture; GET/PUT .../settings/security/info-admin-only, messages-admin-only, member-add-mode, member-share-history-mode, membership-approval | I/L | Necessita direitos efetivos no grupo. Remover foto não equivale a excluir grupo. |
| Participantes grupos | GET .../{id}/participants, /participants/v2, /participants/join-requests; POST .../participants/add, remove; .../admin/promote, demote; .../participants/join-requests/approve, reject | I/L | Conservar resultado por participante; sucesso HTTP não implica sucesso de todos. Usar v2 para identidades/PN quando disponíveis. |
| Tags/invite grupos | GET .../{id}/participants/v2/tags, /tags/my, /tags/{participantId}; PUT .../tags/my; GET .../{id}/invite-code; POST .../invite-code/revoke | I/L | GOWS implementa tags de membro, inclusive group.v2.participants.tag. Link de convite é credencial de acesso e não deve aparecer em log comum. |
| Status/story | POST /api/{session}/status/text, image, voice, video, delete; GET .../status/new-message-id | I/L | status@broadcast; audiência e IDs de lotes têm regras próprias. Recebimento por message/message.any; group status tem isGroupStatus. Não entregar stories como conversas comuns por acidente. |
| Canais | GET/POST /api/{session}/channels; GET .../{id}, .../{id}/messages/preview; POST .../{id}/follow, unfollow, mute, unmute; POST .../search/by-view, by-text; GET .../search/views, countries, categories | I/L | @newsletter é identidade própria. Preview pode ter server_id; não misturar com DM/grupo. DELETE .../channels/{id} não é implementado GOWS. |
| Labels | GET/POST /api/{session}/labels; PUT/DELETE .../{labelId}; GET/PUT .../chats/{chatId}; GET .../{labelId}/chats | I/L | Labels WhatsApp e tags JRConversa são entidades distintas; sincronização precisa mapeamento explícito. Eventos upsert/deleted/chat.added/chat.deleted suportados. |
| Presença | POST/GET /api/{session}/presence; GET .../{chatId}; POST .../{chatId}/subscribe; POST /api/startTyping, stopTyping | I/L | offline, online, typing, recording, paused; estado transitório/cache. Não utilizar como indicador de saúde durável. |
| Chamadas | POST /api/{session}/calls/reject; call.received, call.accepted, call.rejected | I/L | Observação/rejeição de chamada. Não há rota de realizar/atender voz/vídeo nem transporte de áudio de chamada nessa API. |
| Mensagens de evento | POST /api/{session}/events; event.response, event.response.failed | I/L | Envio de compromisso/evento e resposta. Cancelamento tem método que lança erro e rota comentada: indisponível. |
| Perfil próprio | GET /api/{session}/profile; PUT .../name, status, picture; DELETE .../picture | I | Nome, about/status textual e avatar. Diferente de status/story e de perfil de contato. |
| Proxy | config.proxy; POST /api/proxy/info e /probe/connect,http,exit-ip,websocket; POST /api/sessions/{session}/proxy/... mesmas operações | A/I | HTTP/HTTPS/SOCKS5 na tag; proxy por sessão ou env. Diagnóstico tem URLs arbitrárias: operação administrativa com egress autorizado, nunca passthrough de tenant irrestrito. |
| Quotas/restrições | GET /api/sessions/{session}/capping e /timelock; me.messageCapping, me.reachoutTimelock | I/L | Sessão pode continuar WORKING e sofrer 463/475 ao falar com novos contatos. Separar conectado de permitido enviar. |
| Chaves/API | GET/POST /api/keys; PUT/DELETE /api/keys/{id}; POST /api/keys/media, /control | A | Chaves admin e por sessão/actions. Admin não deve chegar ao frontend de tenant. Revogação/rotação devem ser ações auditadas. |
| Observabilidade/servidor | GET /ping, /health, /api/server/version, /api/server/environment, /api/server/status; /metrics configurável; POST /api/server/stop | A | health é superficial; stop/debug/environment somente operação de infraestrutura. Versão deve ser confrontada com digest/revisão. |
| Screenshots | GET /api/screenshot | L | GOWS fornece QR durante SCAN_QR_CODE, mas não screenshot de navegador quando WORKING. |
| Webhook/WebSocket | config.webhooks e /ws | I/L | WebSocket ao vivo não adiciona replay durável. Escolher caminho primário de ingestão; não consumir ambos como fluxos independentes sem dedup. |
| Apps WAHA | app SDK, Chatwoot, normalização de números, reject calls, MCP | A/L | São integrações separadas. Para Broker/JRConversa, desabilitar app Chatwoot e manter uma única autoridade de envio. Apps com filas podem requerer Redis, mas Redis de apps não torna os webhooks genéricos duráveis. |

Fontes: controllers e classe GOWS da tag, classe base e DTOs; a [tabela atual de motores](https://waha.devlike.pro/docs/how-to/engines/) serve como triagem, não como prova final. Ela contém exemplos de método HTTP desatualizados e omite forward GOWS já implementado.

## 4. Inicialização, sessão e autorização

### 4.1 Endpoints e estados

- Criar: POST /api/sessions com name, start e config.
- Consultar: GET /api/sessions/{session}; GET /api/sessions?all=true inclui sessões paradas.
- Alterar: PUT /api/sessions/{session}; preservar explicitamente as configurações desejadas.
- Controle: POST start/stop/restart/logout no recurso da sessão.
- Remover: DELETE /api/sessions/{session}; operação destrutiva também desloga.
- QR: GET /api/{session}/auth/qr, Accept image/png; format=raw fornece valor de QR. Não usar screenshot como check permanente.
- Estados da tag: STOPPED, STARTING, SCAN_QR_CODE, PASSKEY_REQUIRED, PASSKEY_CONFIRMATION_REQUIRED, WORKING, FAILED. Tratar estado futuro como desconhecido, não como sucesso. [S25–S27]

Exemplo de sessão de piloto, preenchido com segredo real somente no ambiente privado:

~~~json
{
  "name": "jrc_tenant01_conn01",
  "start": false,
  "config": {
    "metadata": {
      "broker.connection": "conn01",
      "broker.tenant": "tenant01"
    },
    "gows": {
      "storage": {
        "messages": true,
        "groups": true,
        "chats": true,
        "labels": true,
        "contacts": true,
        "messageSecrets": true
      }
    },
    "ignore": {
      "status": false,
      "groups": false,
      "channels": false,
      "broadcast": false
    },
    "webhooks": [{
      "url": "http://api:3000/v1/webhooks/waha/11111111-1111-4111-8111-111111111111",
      "events": [
        "session.status",
        "message.any",
        "message.ack",
        "message.ack.group",
        "message.reaction",
        "message.edited",
        "message.revoked",
        "group.v2.join",
        "group.v2.leave",
        "group.v2.update",
        "group.v2.participants",
        "group.v2.participants.join-request",
        "group.v2.participants.tag"
      ],
      "hmac": { "key": "REPLACE_WITH_PRIVATE_WEBHOOK_KEY" },
      "retries": {
        "policy": "exponential",
        "delaySeconds": 2,
        "attempts": 15
      }
    }]
  }
}
~~~

Essa seleção cobre o núcleo conversacional; adicionar poll, label, call, presence e event.response quando os consumidores correspondentes existirem. Não escolher "*" por conveniência. Configuração global de webhook soma-se à configuração de sessão: configurar ambos para a mesma URL duplica entregas.

Metadata não é autorização. O endpoint deve resolver a conexão pelo recurso privado/configuração, obter sua chave HMAC e só depois confirmar que a sessão assinada pertence a essa conexão/tenant.

### 4.2 API key

Enviar **X-Api-Key** em chamadas de API e em downloads de mídia. WAHA_API_KEY aceita chave em texto ou sha512: seguido do hash hexadecimal; com hash, o cliente continua enviando a chave original. Chave HMAC de webhook é outro segredo. [S28]

Para tenant, preferir chave por sessão com actions mínimas e proxy pelo Broker; chave admin fica no provisionador. Escopo por sessão não cobre isolamento de banco, CPU, arquivos e processos. No perfil de maior isolamento, alocar um serviço/volume/credenciais por tenant ou shard de confiança definido. Nunca aceitar do usuário uma session arbitrária e repassá-la usando a chave admin.

## 5. Contrato de envio e UNKNOWN

### 5.1 Fluxo requerido

1. Broker persiste command_id/idempotency_key e fingerprint do comando.
2. Ao estar pronto para despachar, obtém um ID com GET /api/{session}/new-message-id.
3. Persiste provider_raw_id antes de qualquer POST de envio.
4. Faz um POST único, com id. Timeout/desconexão depois de iniciada a chamada gera resultado **UNKNOWN**, não FAILED e não retry automático com ID novo.
5. Reconcilia response, message.any próprio, ACK e consulta pelo raw ID. A evidência mais forte vence sem regressão de estado.

~~~json
{
  "session": "jrc_tenant01_conn01",
  "chatId": "5511999999999@c.us",
  "id": "3EB0A1B2C3D4E5F6071829",
  "text": "Mensagem sintética de homologação",
  "linkPreview": false
}
~~~

Resposta GOWS do código:

~~~json
{
  "id": "true_5511999999999@c.us_3EB0A1B2C3D4E5F6071829",
  "_data": {}
}
~~~

O id de exemplo tem formato demonstrativo; em produção usar o gerador do motor. O raw ID gerado no WhatsMeow fixado usa prefixo 3EB0 e hash de timestamp/identidade/random. Não usar UUID de negócio como substituto presumidamente compatível.

### 5.2 Matriz de IDs de saída

| Operação | Campo id no DTO | Propagado no caminho GOWS |
|---|---|---|
| sendText / reply | Sim | Sim |
| sendContactVcard | Sim | Sim |
| sendLocation | Sim | Sim |
| sendPoll | Sim | Sim |
| forwardMessage | Sim | Sim |
| sendImage / sendFile / sendVoice / sendVideo / sendSticker | Não | Sim via sendMedia(request:any), depende de body passar intacto |
| Status texto/mídia | DTO próprio | Sim no caminho de status |
| Lista / preview customizado / reação / poll vote / evento | Não assumir | Não há propagação geral auditada de id nesses métodos |
| Edit/delete | ID identifica original | Não equivale a idempotency key de novo comando |

main.ts não instala ValidationPipe global e ChattingController não filtra o body de mídia, explicando a possibilidade de campo extra. Tratar isso como contrato de implementação fixado na tag e criar teste; idealmente o patch JRC declara/valida id nos DTOs de mídia para eliminar dependência de um detalhe implícito.

O WhatsMeow usa o ID fornecido e envia novamente quando SendMessage é chamado novamente; não foi encontrada checagem de ledger “já enviado” que retorne o resultado anterior. Portanto, **não prometer exactly-once de envio por repetir o mesmo id**. Ele permite correlação e uma política de retry mais controlada, não prova deduplicação pelo servidor WhatsApp.

O store GOWS pode demorar a refletir sucesso: GoWS.SendMessage executa go handleEvent depois do retorno do cliente; falha/timeout nesse cliente não cria esse evento sintético. Um GET vazio após timeout não autoriza reenviar automaticamente. A ausência deve manter UNKNOWN até política explícita de resolução. [S12–S14]

UNKNOWN de submissão do Broker também é diferente de **ackName: UNKNOWN**, que o WAHA utiliza quando o estado de ACK não está disponível.

## 6. Identidades, IDs e normalização

Guardar, sem perda: provider_connection_id, provider_generation, session, engine, raw_message_id, serialized_message_id, raw_chat_jid, fromMe, raw_sender_jid, participant, LID, PN quando conhecidos, timestamp do provedor e received_at do Broker.

| Valor | Significado |
|---|---|
| 55...@c.us | endereço público WAHA baseado em telefone |
| 55...@s.whatsapp.net | representação do motor baseada em telefone |
| ...@lid | identificador LID, não número telefônico |
| ...@g.us | grupo |
| ...@newsletter | canal |
| status@broadcast | status/story |
| true/false_chat_rawId[_participant] | ID serializado WAHA |

O raw ID pode conter underscores, inclusive sufixo de lote __part__. O parser da tag só retira o último segmento como participante quando ele contém "@"; split("_")[2] não é parser válido. Guardar o original e testar round-trip. [S29]

GOWS normalizeJid remove a parte :device dos IDs públicos, porém preserva o raw _data. Como uma mensagem pode aparecer sob PN e LID, dedup de mensagem não pode depender apenas do ID serializado inteiro. O próprio WAHA usa raw ID + fromMe em cache de 60 segundos. O Broker precisa índice persistente por conexão/geração + raw ID/direção e verificar consistência de chat/autor; colisão deve ser quarantinada, nunca fundir tenants. [S30]

Consultar GET /api/{session}/lids/{lid} e /lids/pn/{phoneNumber}; resultado pode ter pn ou lid null. Guardar alias comprovado e sua origem. Não extrair telefone dos dígitos do LID nem inferir relacionamento por igualdade numérica. Informação de grupo pertence à conversa de grupo; participante é entidade separada.

Para GOWS, **payload.from é o chat**, mesmo fromMe=true; em DM to é null. Para obter identidade humana usar fromMe, participant e _data.Info.Sender/SenderAlt/RecipientAlt, mantendo um parser versionado para o raw. O número próprio está em me e não deve ser usado como identidade do destinatário. [S11]

## 7. Webhooks, ACK e dedup

Envelope esperado:

~~~json
{
  "id": "evt_01j00000000000000000000000",
  "timestamp": 1796212800000,
  "event": "message.any",
  "session": "jrc_tenant01_conn01",
  "engine": "GOWS",
  "me": { "id": "5511888888888@c.us", "lid": "111111111111111@lid" },
  "payload": {
    "id": "false_222222222222222@lid_3EB0A1B2C3D4E5F6071829",
    "timestamp": 1796212799,
    "from": "222222222222222@lid",
    "to": null,
    "participant": null,
    "fromMe": false,
    "source": "app",
    "body": "Texto sintético",
    "hasMedia": false,
    "media": null,
    "ack": 2,
    "ackName": "DEVICE",
    "replyTo": null,
    "isGroupStatus": false,
    "_data": {}
  }
}
~~~

O ID evt no exemplo é sintético e possui formato ULID; não representa evento coletado. timestamp externo é milissegundos; timestamp da mensagem é segundos. _data não é contrato estável entre motores ou releases. source app/api é calculado a partir da identidade de dispositivo: usar como pista, não como substituto do mapeamento command_id ↔ provider_raw_id.

### 7.1 Três identificadores distintos

| Campo | Dedup apropriado |
|---|---|
| X-Webhook-Request-Id | tentativa lógica de transporte ao mesmo destinatário; reutilizado pelo axios-retry |
| body.id | evento WAHA; criado na emissão do observable; não é cursor durável |
| payload.id | mensagem/objeto de domínio; diferentes eventos podem referir a mesma mensagem |

O código cria headers e body uma única vez em WebhookSender.send; retries reutilizam ambos. Outra emissão/configuração pode produzir outro request ID. message e message.any sobrepõem-se em mensagens recebidas: preferir somente message.any para núcleo com incoming e outgoing; se assinar ambos, deduplicar semanticamente.

Inbox proposta: UNIQUE(connection_id, event_id) para transporte e UNIQUE(connection_id, generation, raw_message_id, from_me) para criação de mensagem; validação adicional de identidade impede colisões. Para ACK, incorporar ack + participante. Para edição/reação, conservar ID do evento e alvo, não sobrescrever tudo por “message id já visto”.

### 7.2 ACK

| ack | ackName | Estado que o Broker pode derivar |
|---|---|---|
| -1 | ERROR | erro observado; armazenar causa/raw, não apaga evidência anterior de entrega |
| 0 | PENDING | pendente no provedor |
| 1 | SERVER | servidor aceitou; não comprova dispositivo |
| 2 | DEVICE | entregue ao dispositivo |
| 3 | READ | lida |
| 4 | PLAYED | mídia tocada |
| null / outro | UNKNOWN / futuro | conservar estado desconhecido sem inventar sucesso |

GOWS atribui SERVER às mensagens próprias em message.any e DEVICE às recebidas. Receipt padrão vazio/active/inactive mapeia DEVICE; read/played/server-error mapeiam READ/PLAYED/ERROR. ACK de grupo é emitido em **message.ack.group**, separado de message.ack. Preservar um status por participante e um agregado cuja regra esteja explícita. Não declarar “grupo inteiro leu” quando um participante confirma. [S11,S31]

Eventos podem chegar antes da resposta HTTP, fora de ordem ou repetidos. Fazer upsert correlacionável, preservar histórico e avançar status de sucesso monotonicamente. Erro tardio vira evidência separada a investigar. Edit/revoke possuem editedMessageId/revokedMessageId brutos; reação aponta reaction.messageId. GOWS revoked.before pode ser null.

### 7.3 HMAC exato

- Header X-Webhook-Hmac-Algorithm: sha512.
- Header X-Webhook-Hmac: HMAC-SHA512 hexadecimal dos **bytes do corpo recebido**, usando a chave configurada.
- Não parsear/reformatar JSON antes da validação. Comparar em tempo constante.
- X-Webhook-Timestamp vem de json.timestamp, não é atualizado a cada retry; o cabeçalho isolado não é assinado. Validar coerência com o timestamp do body assinado.
- Request ID isolado também não é assinado. A autoridade é o body íntegro + chave da conexão.
- Não rejeitar replay legítimo só porque o evento tem idade maior que uma janela curta; usar ledger de dedup e regra de replay autenticado.

Vetor oficial para teste de interoperabilidade [S32]:

~~~text
body UTF-8, sem newline: {"event":"message","session":"default","engine":"WEBJS"}
key: my-secret-key
algorithm: sha512
hex: 208f8a55dde9e05519e898b10b89bf0d0b3b0fdf11fdbf09b6b90476301b98d8097c462b2b17a6ce93b6b47a136cf2e78a33a63f6752c2c1631777076153fa89
~~~

### 7.4 Retry e perda

Defaults da tag: 15 retries, delaySeconds=2, política constant se omitida; attempts é repassado como retries do axios-retry, então pode haver tentativa inicial + 15 retries. Condição de retry é sempre true: inclusive erros 4xx. Não há timeout HTTP explícito na instância criada. Políticas linear/constant/exponential existem; o código exponencial aplica 2^retryNumber × delay e jitter de 0–20%, portanto não derivar SLA apenas dos exemplos da doc. [S15]

O método send retorna antes da conclusão do POST, falha final apenas gera log, e não há persistência/DLQ de webhook nessa implementação. Além disso, o HTTPS agent usa rejectUnauthorized:false na tag: HMAC prova integridade ao Broker, mas não protege confidencialidade contra destino TLS falsificado. Para comunicação entre serviços, preferir rede privada; patch de produção deve exigir validação TLS quando houver HTTPS externo.

## 8. Gap de durabilidade e duas rotas de implantação

### 8.1 Piloto com fornecedor sem patch

Usar imagem oficial fixada, volume persistente, gows.storage.messages=true, mídia persistente e webhook HMAC. Broker responde 2xx somente após commit da inbox. Fazer reconciliação de histórico sobreposta por timestamp/raw ID. Isso reduz perdas depois da ingestão no Broker, mas **não atende paridade de captura na origem**.

Limites demonstrados no código:

1. GoWS.handleEvent dispara go reissueEvent e chama StorageEventHandler.handleEvent; este despacha Message/Receipt em outra goroutine.
2. Erros de UpsertOneMessage são logados sem impedir emissão/ACK.
3. GoWS.events é canal em memória de tamanho 10.
4. Listener de StreamEvents possui buffer de 1.000; cheio, descarta. Após 1.000 descartes consecutivos, encerra stream para reconectar com buffer vazio.
5. WAHA reconecta o gRPC em erro/fim, mas não passa cursor de replay.
6. Webhook downstream tem retries voláteis.

Mesmo com PostgreSQL para mensagens, não há commit ordering “persistir evento antes de confirmar recebimento”. Polling do store só recupera mensagens que chegaram a ser armazenadas; não recupera integralmente reações, todos os ACKs de grupo, sequência de edições/revogação ou mídia que expirou.

### 8.2 Produção com captura durável na origem — proposta

**Ponto de implementação:** fork GOWS v1.0.50, src/gows/gows.go, BuildSession, Start, handleEvent, SendMessage; adicionar pacote src/jrcjournal e RPCs próprios no proto. Não tentar resolver apenas substituindo WebhookSender no Node, pois o primeiro descarte fica antes dele.

O WhatsMeow efetivamente fixado já fornece:

- Client.SynchronousAck;
- Client.EnableDecryptedEventBuffer;
- AddEventHandlerWithSuccessStatus(func(evt any) bool).

O GOWS original não habilita os dois flags e registra callback void, sempre reportado como sucesso. No fork auditado, decryptMessages chama handler, abandona o ACK se ele retorna false e só limpa plaintext do EventBuffer após sucesso. Esse buffer transaciona decriptação + plaintext, relevante para reentrega após avanço do ratchet. Receipt usa maybeDeferredAck e só respeita falha quando SynchronousAck está habilitado. [S13,S33,S34]

**Alteração proposta:**

1. BuildSession habilita SynchronousAck e EnableDecryptedEventBuffer, preservando store transacional compatível.
2. Start registra handleEvent com retorno bool.
3. handleEvent captura o evento requerido síncrona e duravelmente antes de iniciar goroutines, enviar ao canal ou retornar true.
4. Se commit falhar, retorna false, marca conexão degradada e bloqueia novas operações conforme a política de fail closed; não loga e segue como sucesso.
5. Projeções de store e emissão gRPC tornam-se consumidores do journal, não pré-condições perdíveis. Buffer cheio atrasa/reinicia consumidor a partir de cursor.
6. ACK ao journal é apenas depois de commit do consumidor. Replay usa event_id e seq estáveis, mantendo o mesmo payload hash; transporte pode ter delivery_id novo.

Esquema mínimo proposto para journal:

~~~text
producer_id, session, generation, seq, event_id,
event_type, captured_at, provider_timestamp,
raw_message_id, chat_jid, sender_jid, from_me,
schema_version, payload_bytes, payload_sha256,
media_state, broker_committed_at, gc_eligible_at
UNIQUE(producer_id, generation, seq)
UNIQUE(producer_id, generation, event_id)
~~~

**Decisão JRC para produção:** journal em PostgreSQL dedicado, com transação e confirmação durável, separado da base descartável de sessão WAHA. SQLite WAL com synchronous=FULL seria uma alternativa técnica para produtor isolado, mas não é o alvo do Broker-B definido nesta arquitetura. Logout/deleteSession não pode remover o journal. Definir retenção, restauração, encryption/ACL dos payloads e limite de disco antes do GC.

RPCs JRC propostos: JournalCapabilities, JournalRead(after_seq,limit), JournalAck(contiguous_seq), JournalGet(event_id), JournalHealth. JournalRead é cursor real, distinto de paginação do store WAHA. Ack deve ser contíguo ou manter lacunas explicitamente; um ACK de seq alta não pode apagar eventos inferiores não consumidos. Uma lease por conexão impede dois proprietários de envio/consumo ativos no cutover.

**Limite importante:** esse patch ainda exige prova por falhas. Não garante recuperar evento que o WhatsApp nunca entregou, payload indecifrável ou arquivo já indisponível no CDN. Há caminhos de protocolo distintos (history, newsletter, receipts agrupados, edição cifrada) que precisam ser exercitados. No handleReceipt auditado, o loop externo de participants atribui cancelled em cada iteração; testar se falha em lote anterior pode ser sobrescrita por sucesso posterior e corrigir o acumulador no fork, se confirmado.

### 8.3 Saída durável — proposta

Adicionar ledger no GOWS antes de side effect de envio: UNIQUE(session_generation, id), command_fingerprint, request_captured, dispatch_started, server_confirmed, response/raw, error/unknown. Mesmo id+mesmo fingerprint consulta resultado; mesmo id+outro fingerprint é conflito. Registrar sucesso antes de responder ao WAHA. Crash após envio físico e antes de confirmação continua UNKNOWN; não mascarar essa fronteira com retry cego.

UseRetryMessageStore do WhatsMeow pode preservar material necessário para retry receipts; ele não substitui ledger de comando nem prova resultado de submissão. Homologar política específica de retry com mesmo ID e mensagens reais de teste.

## 9. Mídia e custódia

Payload público tem hasMedia e media.{url,mimetype,filename,error}; pode haver hasMedia=true com URL null ou erro de download. O DTO não fornece hash público de conteúdo. Calcular SHA-256 no Broker sobre os bytes baixados e registrar tamanho, tipo detectado e objeto de destino. Não assumir ETag de S3 como SHA-256. [S35–S37]

Download requer X-Api-Key. URL padrão de mídia local da implementação contém sessão e ID: /api/files/{session}/{serializedMessageId}.{ext}; consumir a URL retornada, não construir a partir do exemplo antigo da doc. Configurar WAHA_BASE_URL para endereço alcançável pelo Broker. Não enviar chave admin em query string ao JRConversa; copiar arquivo para custódia do Broker e disponibilizar por mecanismo autorizado.

Defaults reais de código: filesFolder=/tmp/whatsapp-files e lifetime=180 segundos. O .env.example muda explicitamente para /app/.media e lifetime=0; copiar somente o volume sem esses envs não basta. lifetime=0 desliga coleta automática, exigindo GC próprio depois da custódia e retenção. O writeFileAtomic da mídia local ajuda integridade da gravação, mas não torna origem/entrega da mensagem transacional.

**Pipeline proposto:** journal do envelope → media job persistente → download autenticado/allowlist → arquivo temporário → hash/tamanho → commit atômico no object store → marcar media_custody=STORED → inbox JRConversa. Falha vira RETRYABLE ou UNAVAILABLE com evidência; não publicar placeholder como se o anexo estivesse preservado.

No journal GOWS, armazenar também o protobuf de mídia necessário para redownload (media key, direct path e hashes existentes no raw), protegido como segredo operacional. Isso melhora recuperabilidade, mas não assegura disponibilidade futura. Para a garantia estrita de bytes, só reconhecer custódia após persistir o arquivo. Aguardar download de rede antes de ACK do protocolo tem custos e risco de bloqueio; a garantia deve distinguir **envelope durável** de **mídia durável**, com métricas e testes de ambos.

Uploads por file.url são buscados pelo próprio WAHA sem mecanismo genérico de headers de origem no RemoteFile. Para anexos privados JRConversa, usar bytes/base64 dentro de limites ou URL assinada curta e restrita. Restringir hosts, redirects, tamanho e timeout de fetch; não expor um proxy genérico de URLs arbitrárias aos tenants.

## 10. Store, histórico e namespaces

- GOWS aceita LocalStore/SQLite e PsqlStore/PostgreSQL. GowsAuthFactoryCore rejeita qualquer outro store; Mongo não é opção válida de sessão GOWS.
- Flags gows.storage messages/groups/chats/labels/contacts/messageSecrets ficam true salvo false explícito. Desligar messages compromete lookup/reply/forward e reconciliação; desligar messageSecrets compromete poll/event/bot decrypt.
- PostgreSQL de sessão usa **múltiplas bases**, cria waha_{namespace} e waha_{sessionNamespace}_{slug}. Precisa permissão compatível para criação, e delete/logout deve ser inspecionado antes de qualquer política de purge.
- O slug converte minúsculas e caracteres não alfanuméricos/hífen para underscore; impor nomes de sessão restritos e únicos para evitar colisão de normalização.
- Não compartilhar namespace/mesma sessão entre réplicas ativas sem ownership. Volume local não pode ser montado em múltiplos escritores como solução de HA.
- GET /api/{session}/chats/all/messages com filtros timestamp e paginação é consulta de mensagens; não é event replay. Reconciliação usa janela sobreposta e dedup porque timestamp pode colidir e inserts concorrentes mudam offset.
- GET /api/{session}/chats/all/messages/{rawMessageId}?downloadMedia=false recupera por ID bruto no GOWS. O método GOWS ignora chatId para o lookup e consulta raw ID na sessão; verificar que a mensagem retornada corresponde ao chat/autor esperados.
- Sync inicial é histórico WhatsApp disponível, não migração do ledger Evolution. Preserve histórico e IDs legados no Broker e marque a geração/provedor da conexão.

## 11. Compose: contrato operacional mínimo

Esta é uma base de **piloto** de fornecedor. A imagem de produção com journal deve ter outro tag/digest e manifesto de patches. Não reutilizar volumes ou banco Evolution.

~~~yaml
services:
  waha:
    image: devlikeapro/waha:gows-2026.11.1@sha256:21fe3a3be3f500764ab7705609ad045e147845726423e896a90f7ba4ca179b76
    platform: linux/amd64
    init: true
    restart: unless-stopped
    stop_grace_period: 60s
    env_file:
      - .env.private
    environment:
      WHATSAPP_DEFAULT_ENGINE: GOWS
      WHATSAPP_API_PORT: "3000"
      WAHA_BASE_URL: http://waha:3000
      WAHA_LOG_FORMAT: JSON
      WAHA_LOG_LEVEL: info
      WAHA_PRINT_QR: "false"
      WAHA_DEBUG_MODE: "false"
      WAHA_DASHBOARD_ENABLED: "false"
      WHATSAPP_SWAGGER_ENABLED: "false"
      WAHA_APPS_ENABLED: "false"
      WHATSAPP_RESTART_ALL_SESSIONS: "false"
      WAHA_WORKER_RESTART_SESSIONS: "false"
      WHATSAPP_START_SESSION: ""
      WAHA_LOCAL_STORE_BASE_DIR: /app/.sessions
      WAHA_MEDIA_STORAGE: LOCAL
      WHATSAPP_FILES_FOLDER: /app/.media
      WHATSAPP_FILES_LIFETIME: "0"
      WHATSAPP_DOWNLOAD_MEDIA: "true"
      WHATSAPP_FILES_MIMETYPES: ""
      WAHA_EVENTS_DOWNLOAD_MEDIA: "true"
      WAHA_EVENTS_DOWNLOAD_MEDIA_MIMETYPES: ""
      WAHA_API_DOWNLOAD_MEDIA: "true"
      WAHA_API_DOWNLOAD_MEDIA_MIMETYPES: ""
    expose:
      - "3000"
    volumes:
      - waha_sessions:/app/.sessions
      - waha_media:/app/.media
    healthcheck:
      test:
        - CMD
        - node
        - -e
        - "fetch('http://127.0.0.1:3000/ping',{signal:AbortSignal.timeout(3000)}).then(async r=>{if(!r.ok||(await r.json()).message!=='pong')process.exit(1)}).catch(()=>process.exit(1))"
      interval: 30s
      timeout: 5s
      retries: 3
      start_period: 30s
volumes:
  waha_sessions:
  waha_media:
~~~

.env.private deve conter WAHA_API_KEY forte ou seu hash; não versionar. Ping é liveness. Broker deve consultar /health autenticado, sessão WORKING, me, estado gRPC/engine e capacidade de ingestão/journal para readiness. Reinício automático fica desligado e o provisionador inicia sessões após confirmar owner/lease. O default de WAHA_WORKER_RESTART_SESSIONS é true: desligar apenas WHATSAPP_RESTART_ALL_SESSIONS não impede esse reinício por worker. Ver também waha-env.md para fragmento privado e semântica dos envs.

WAHA_GOWS_PATH=/app/gows e WAHA_GOWS_SOCKET=/tmp/gows.sock já constam da imagem. GODEBUG=netdns=cgo também. Não publicar socket gRPC ou pprof. O subprocesso sair provoca encerramento do Node; GowsSubprocess só aguarda 3 segundos no stop antes de SIGKILL, portanto aumentar stop_grace_period do Compose sozinho não resolve flush do journal: o patch deve drenar/checkpoint e revisar essa janela.

Opcional PostgreSQL de sessão: WHATSAPP_SESSIONS_POSTGRESQL_URL, WAHA_NAMESPACE, WAHA_SESSION_NAMESPACE; usar bancos/usuários separados da base do Broker. Mídia S3: WAHA_MEDIA_STORAGE=S3, WAHA_S3_REGION/BUCKET/ENDPOINT/ACCESS_KEY_ID/SECRET_ACCESS_KEY/FORCE_PATH_STYLE/PROXY_FILES; homologar URLs e autorização. Redis não é requisito do caminho webhook GOWS com apps desabilitados.

Env de saúde que existem no **código da tag**: WHATSAPP_HEALTH_MEDIA_FILES_THRESHOLD_MB, WHATSAPP_HEALTH_SESSION_FILES_THRESHOLD_MB e WHATSAPP_HEALTH_MONGO_TIMEOUT_MS. A doc atual usa variantes divergentes em exemplos. Para GOWS, o último não dá saúde PostgreSQL. Não extrapolar.

## 12. Observabilidade e critérios de aceite

Métricas Broker propostas: inbound_capture_lag, journal_pending/gaps, webhook_auth_fail, dedup_hits, dropped_source_events, reconciliation_backfill, outbound_unknown_age, media_pending/unavailable, session_state_duration, ACK lag por etapa, worker_owner/lease e filas por tenant. WAHA_PROMETHEUS_ENABLED pode expor métricas do fornecedor, mas não substitui essas medidas de ponta a ponta.

Testes mínimos antes de produção:

1. Boot da imagem por digest; /api/server/version e engine GOWS confrontados com inventário.
2. Sessão nova, QR/código, restart preservando auth; logout/delete confinados ao tenant de teste.
3. Envio de texto com ID pregerado; eco antes/depois da resposta; timeout antes e depois do envio físico; mesmo id+mesmo payload e mesmo id+payload diferente.
4. Contrato id em todas as mídias; download autenticado; URL expirada; arquivo truncado; hash; retry e crash entre arquivo temporário e commit.
5. DM PN→LID, LID sem PN, alias tardio e mensagens próprias do celular; nenhum merge intertenant.
6. Grupo com duas pessoas enviando/confirmando, ACK por participante, edição/revogação/reação, mídia em reply.
7. Todas as capacidades declaradas I/L precisam fixture ou permanecer feature-gated; N deve produzir erro de capacidade claro antes de chamada.
8. Webhook HMAC byte a byte, corpo alterado, evento duplicado, eventos fora de ordem, resposta 5xx, parada do receptor e reinício WAHA durante retries.
9. Produção durável: kill -9 antes/depois do commit origem, durante gRPC, após commit Broker antes de ACK, enquanto buffer enche; replay recupera todos os seq confirmados sem novo efeito.
10. Disco cheio, database unavailable e falha de serialização causam fail closed do produtor exigido, sem ACK falso. Exercitar receipts agrupados e falhas de decrypt.
11. Cutover com lease: nenhum writer concorrente Evolution/WAHA para a mesma conexão; rollback restaura roteamento e deixa backlog identificado.

Os testes acima **não foram executados nesta auditoria**. Não há alegação de benchmark, throughput, consumo por sessão, garantia de não bloqueio ou suporte de WhatsApp oficial.

## 13. Regras para o adaptador Broker/JRConversa

Proposta de fronteira: provider WAHA normaliza para o contrato interno já usado pelo Broker; o domínio do JRConversa permanece consumidor desse contrato. Cada capability deve ter implemented_in_provider, exposed_by_broker, supported_by_jrconversa e homologated independentes. Exemplo: canais e status podem estar implementados no fornecedor, mas ainda não renderizados no JR; o sistema não deve tratá-los silenciosamente como texto DM.

Broker é autoridade para tenancy, conexão, idempotência, fila, histórico normalizado, custódia de mídia, autorização, estados de entrega e auditoria. WAHA mantém sessão e protocolo. JRConversa não recebe chave administrativa WAHA, não conhece banco/socket interno e não despacha fora do outbox Broker.

Guardar referências antigas Evolution como provider=evolution e novas como provider=waha, com geração de conexão. A migração de auth não é conversão de arquivos; parear sessão nova e fazer cutover de ownership. Nenhuma prova desta pesquisa permite importar sessões Baileys diretamente no WhatsMeow.

Apps internos e normalizações automáticas de telefone só devem ser ativados com política explícita. Para começar, WAHA_APPS_ENABLED=false evita o caminho Chatwoot paralelo. Se futuramente ativar apps úteis sem fila, explicitar allowlist e garantir que eles não enviem mensagens fora do ledger.

## 14. Fontes canônicas

### Releases, imagens e build

- **S01** https://github.com/devlikeapro/waha/releases/tag/2026.11.1
- **S02** https://github.com/devlikeapro/waha/blob/985aa2de9cadd2eb9320418b669da98ed69fba30/waha.config.json
- **S03** https://github.com/devlikeapro/gows-plus/tree/b4ef66df58ab5454151b662d81c3f31174e22491
- **S04** https://hub.docker.com/layers/devlikeapro/waha/gows-2026.11.1/images/sha256-c1a5ec9829927917cac14cd368d1bd15aa935b33e78db251494b20dba3302c21
- **S05** https://hub.docker.com/layers/devlikeapro/waha/gows-arm-2026.11.1/images/sha256-b29474ab937c09ac07089724336a85f58a14c2bb6177fc2c9031fab2c69ec347
- **S06** https://github.com/devlikeapro/waha/blob/985aa2de9cadd2eb9320418b669da98ed69fba30/.github/workflows/build.yaml
- **S07** https://waha.devlike.pro/blog/waha-2026-6/
- **S08** https://github.com/devlikeapro/waha/blob/985aa2de9cadd2eb9320418b669da98ed69fba30/Dockerfile
- **S09** https://github.com/devlikeapro/gows-plus/blob/b4ef66df58ab5454151b662d81c3f31174e22491/Dockerfile

### Contratos de código fixados

- **S10** https://github.com/devlikeapro/waha/blob/985aa2de9cadd2eb9320418b669da98ed69fba30/src/structures/chatting.dto.ts
- **S11** https://github.com/devlikeapro/waha/blob/985aa2de9cadd2eb9320418b669da98ed69fba30/src/core/engines/gows/session.gows.core.ts
- **S12** https://github.com/devlikeapro/gows-plus/blob/b4ef66df58ab5454151b662d81c3f31174e22491/src/server/messages.go
- **S13** https://github.com/devlikeapro/whatsmeow/blob/0ceff98a675edfe6ca39813cb8ad25c381f7b32f/client.go
- **S14** https://github.com/devlikeapro/whatsmeow/blob/0ceff98a675edfe6ca39813cb8ad25c381f7b32f/send.go
- **S15** https://github.com/devlikeapro/waha/blob/985aa2de9cadd2eb9320418b669da98ed69fba30/src/modules/waha-webhook/WebhookPlugin.sender.ts
- **S16** https://github.com/devlikeapro/gows-plus/blob/b4ef66df58ab5454151b662d81c3f31174e22491/src/server/events.go
- **S17** https://github.com/devlikeapro/gows-plus/blob/b4ef66df58ab5454151b662d81c3f31174e22491/src/gows/gows.go
- **S18** https://github.com/devlikeapro/gows-plus/blob/b4ef66df58ab5454151b662d81c3f31174e22491/src/gows/storage_event_handler.go
- **S19** https://github.com/devlikeapro/waha/blob/985aa2de9cadd2eb9320418b669da98ed69fba30/src/core/health/WAHAHealthCheckServiceCore.ts
- **S20** https://github.com/devlikeapro/waha/blob/985aa2de9cadd2eb9320418b669da98ed69fba30/src/config.service.ts
- **S21** https://github.com/devlikeapro/waha/blob/985aa2de9cadd2eb9320418b669da98ed69fba30/src/core/engines/gows/store/GowsAuthFactoryCore.ts
- **S22** https://github.com/devlikeapro/waha/blob/985aa2de9cadd2eb9320418b669da98ed69fba30/src/apps/app_sdk/env.ts
- **S23** https://github.com/devlikeapro/waha/blob/985aa2de9cadd2eb9320418b669da98ed69fba30/src/api/apikeys.controller.ts
- **S24** https://github.com/devlikeapro/waha/blob/985aa2de9cadd2eb9320418b669da98ed69fba30/src/structures/apikeys.dto.ts
- **S25** https://github.com/devlikeapro/waha/blob/985aa2de9cadd2eb9320418b669da98ed69fba30/src/api/sessions.controller.ts
- **S26** https://github.com/devlikeapro/waha/blob/985aa2de9cadd2eb9320418b669da98ed69fba30/src/api/auth.controller.ts
- **S27** https://github.com/devlikeapro/waha/blob/985aa2de9cadd2eb9320418b669da98ed69fba30/src/structures/enums.dto.ts
- **S29** https://github.com/devlikeapro/waha/blob/985aa2de9cadd2eb9320418b669da98ed69fba30/src/core/utils/ids.ts
- **S30** https://github.com/devlikeapro/waha/blob/985aa2de9cadd2eb9320418b669da98ed69fba30/src/core/utils/reactive.ts
- **S31** https://github.com/devlikeapro/waha/blob/985aa2de9cadd2eb9320418b669da98ed69fba30/src/structures/webhooks.dto.ts
- **S33** https://github.com/devlikeapro/whatsmeow/blob/0ceff98a675edfe6ca39813cb8ad25c381f7b32f/message.go
- **S34** https://github.com/devlikeapro/whatsmeow/blob/0ceff98a675edfe6ca39813cb8ad25c381f7b32f/receipt.go
- **S35** https://github.com/devlikeapro/waha/blob/985aa2de9cadd2eb9320418b669da98ed69fba30/src/structures/media.dto.ts
- **S36** https://github.com/devlikeapro/waha/blob/985aa2de9cadd2eb9320418b669da98ed69fba30/src/core/media/local/MediaLocalStorageConfig.ts
- **S37** https://github.com/devlikeapro/waha/blob/985aa2de9cadd2eb9320418b669da98ed69fba30/src/core/media/local/MediaLocalStorage.ts
- Controllers completos: https://github.com/devlikeapro/waha/tree/985aa2de9cadd2eb9320418b669da98ed69fba30/src/api
- Base e limitações: https://github.com/devlikeapro/waha/blob/985aa2de9cadd2eb9320418b669da98ed69fba30/src/core/abc/session.abc.ts
- Store PostgreSQL: https://github.com/devlikeapro/waha/blob/985aa2de9cadd2eb9320418b669da98ed69fba30/src/core/storage/psql/PsqlStore.ts
- Pin efetivo WhatsMeow: https://github.com/devlikeapro/gows-plus/blob/b4ef66df58ab5454151b662d81c3f31174e22491/src/go.mod
- Env Go: https://github.com/devlikeapro/gows-plus/blob/b4ef66df58ab5454151b662d81c3f31174e22491/src/env.go

### Documentação atual, sem pin de versão

- **S28** https://waha.devlike.pro/docs/how-to/security/
- **S32** https://waha.devlike.pro/docs/how-to/events/
- https://waha.devlike.pro/docs/engines/gows/
- https://waha.devlike.pro/docs/how-to/engines/
- https://waha.devlike.pro/docs/how-to/sessions/
- https://waha.devlike.pro/docs/how-to/send-messages/
- https://waha.devlike.pro/docs/how-to/receive-messages/
- https://waha.devlike.pro/docs/how-to/chats/
- https://waha.devlike.pro/docs/how-to/storages/
- https://waha.devlike.pro/docs/how-to/observability/

Essas páginas são documentação móvel. Divergência entre elas e código foi resolvida em favor dos controllers/implementação da tag fixada, com necessidade de validação dinâmica explicitada.
