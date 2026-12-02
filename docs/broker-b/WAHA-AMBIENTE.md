# WAHA GOWS — ambiente privado para Compose/Dokploy

Auditoria estática em 2026-12-02: WAHA **2026.11.1**, commit **985aa2de9cadd2eb9320418b669da98ed69fba30**. Configuração proposta, não executada nem homologada com WhatsApp.

## Fragmento confirmado

```yaml
image: devlikeapro/waha:gows-2026.11.1@sha256:21fe3a3be3f500764ab7705609ad045e147845726423e896a90f7ba4ca179b76
platform: linux/amd64
environment:
  WHATSAPP_DEFAULT_ENGINE: GOWS
  WHATSAPP_API_PORT: "3000"
  WAHA_API_KEY: "${WAHA_API_KEY_HASH:?set sha512: followed by the SHA-512 hex digest of the private API key}"
  WAHA_DASHBOARD_ENABLED: "false"
  WHATSAPP_SWAGGER_ENABLED: "false"
  WAHA_APPS_ENABLED: "false"
  WHATSAPP_RESTART_ALL_SESSIONS: "false"
  WAHA_WORKER_RESTART_SESSIONS: "false"
  WHATSAPP_START_SESSION: ""
  WAHA_LOCAL_STORE_BASE_DIR: /app/.sessions
  WHATSAPP_FILES_FOLDER: /app/.media
  WHATSAPP_FILES_LIFETIME: "0"
  WAHA_BASE_URL: http://waha:3000
  WHATSAPP_DOWNLOAD_MEDIA: "true"
  WHATSAPP_FILES_MIMETYPES: ""
  WAHA_API_DOWNLOAD_MEDIA: "true"
  WAHA_API_DOWNLOAD_MEDIA_MIMETYPES: ""
  WAHA_EVENTS_DOWNLOAD_MEDIA: "true"
  WAHA_EVENTS_DOWNLOAD_MEDIA_MIMETYPES: ""
volumes:
  - waha_sessions:/app/.sessions
  - waha_media:/app/.media
expose:
  - "3000"
healthcheck:
  test: ["CMD", "node", "-e", "fetch('http://127.0.0.1:3000/ping',{signal:AbortSignal.timeout(3000)}).then(async r=>{if(!r.ok||(await r.json()).message!=='pong')process.exit(1)}).catch(()=>process.exit(1))"]
  interval: 30s
  timeout: 5s
  start_period: 60s
  retries: 3
```

Use o nome real do serviço privado em WAHA_BASE_URL. Não publicar `ports` nem configurar router Traefik para esse serviço. Associar à rede privada do Broker e a uma rede que permita egress para WhatsApp/proxy. `expose` é documentação de porta, não uma barreira de segurança; isolamento depende de redes/firewall e autorização. O container ainda precisa de egress mesmo quando a API fica privada.

No host ARM64, substituir imagem/plataforma por `devlikeapro/waha:gows-arm-2026.11.1@sha256:748ea1b7d5d58fda52f1041a6e69c9d84fd8d491fdef055086b25b683e4df720`, `linux/arm64`. Não aplicar o digest AMD64 à plataforma ARM.

## Semântica indispensável

- **API key:** `WAHA_API_KEY=sha512:<hex>` funciona; enviar o segredo original em `X-Api-Key`. Plaintext também funciona, mas o hash evita mantê-lo no ambiente WAHA. O segredo original fica no Broker/provisionador. `WAHA_API_KEY_PLAIN` é desnecessário com apps desabilitados. `WAHA_API_KEY_HASH` no fragmento é variável de interpolação do projeto; a variável efetiva reconhecida pelo WAHA é `WAHA_API_KEY`. Nunca definir `WAHA_NO_API_KEY=true`.
- **Apps/MCP:** MCP é um app no registro; `WAHA_APPS_ENABLED=false` desliga todos, inclusive Chatwoot e MCP. Não foi identificada variável própria `WAHA_MCP_ENABLED`. Evitar reaproveitar `WAHA_APPS_ON` de um ambiente anterior. Não habilitar Chatwoot interno para a mesma conexão JRConversa/Broker.
- **Autostart:** `WHATSAPP_RESTART_ALL_SESSIONS=false` não basta. `WAHA_WORKER_RESTART_SESSIONS` tem default **true**. Desligar ambos e deixar `WHATSAPP_START_SESSION` vazio; criar sessões com `start:false` e iniciá-las apenas após o Broker obter ownership exclusivo. Um volume de sessão não pode ser montado em duas instâncias ativas.
- **MIME:** vazio significa todos; a implementação compara prefixos de MIME. Não usar `*` como se fosse wildcard universal. Para capturar todos os tipos, preservar também `ignore.status/groups/channels/broadcast=false` na configuração de sessão e habilitar os eventos/consumidores correspondentes.
- **Mídia:** o default real é `/tmp/whatsapp-files`, lifetime **180 segundos**. O fragmento substitui por volume persistente e lifetime **0**, que desliga GC automático. Isso é retenção provisória, não solução de quota: o Broker deve copiar bytes para sua custódia, calcular SHA-256, confirmar objeto completo e só então permitir descarte por uma política explícita. Montar volume sozinho não altera o default. A mídia já perdida antes do download não é recuperada pelo volume.
- **Health:** `/ping` é liveness de HTTP, retorna `{"message":"pong"}` e está fora dos caminhos de API-key configurados; o comando não contém segredo. `/health` exige API key por padrão e verifica discos e, quando aplicável, Mongo. Não cobre WORKING, PostgreSQL, gRPC, journal/replay nem entrega. Fazer esses checks pelo Broker com sua chave e expor readiness próprio. Não colocar `health` em auth-exclude apenas para simplificar o check.
- **Perfil:** fragmento para API privada e armazenamento local. Não incluir URLs PostgreSQL/Mongo herdadas se esse é o perfil desejado. GOWS suporta SQLite/local ou PostgreSQL; Mongo para sessão é incompatível. `WAHA_BASE_URL` só controla URLs geradas, não bind nem autorização.

## Fontes imutáveis

- [Variáveis gerais, MIME, restart e porta](https://github.com/devlikeapro/waha/blob/985aa2de9cadd2eb9320418b669da98ed69fba30/src/config.service.ts)
- [Restart por worker/sessões](https://github.com/devlikeapro/waha/blob/985aa2de9cadd2eb9320418b669da98ed69fba30/src/core/manager.core.ts)
- [Pasta das sessões](https://github.com/devlikeapro/waha/blob/985aa2de9cadd2eb9320418b669da98ed69fba30/src/core/storage/LocalStoreCore.ts)
- [Defaults de mídia](https://github.com/devlikeapro/waha/blob/985aa2de9cadd2eb9320418b669da98ed69fba30/src/core/media/local/MediaLocalStorageConfig.ts)
- [Filtro MIME](https://github.com/devlikeapro/waha/blob/985aa2de9cadd2eb9320418b669da98ed69fba30/src/core/media/MediaManager.ts)
- [Apps env](https://github.com/devlikeapro/waha/blob/985aa2de9cadd2eb9320418b669da98ed69fba30/src/apps/app_sdk/env.ts), [runtime](https://github.com/devlikeapro/waha/blob/985aa2de9cadd2eb9320418b669da98ed69fba30/src/apps/app_sdk/apps/AppRuntime.ts) e [MCP app](https://github.com/devlikeapro/waha/blob/985aa2de9cadd2eb9320418b669da98ed69fba30/src/apps/mcp/app.module.ts)
- [Auth](https://github.com/devlikeapro/waha/blob/985aa2de9cadd2eb9320418b669da98ed69fba30/src/core/auth/ApiKeyAuthFactory.ts), [registro de paths](https://github.com/devlikeapro/waha/blob/985aa2de9cadd2eb9320418b669da98ed69fba30/src/core/app.module.core.ts) e [ping](https://github.com/devlikeapro/waha/blob/985aa2de9cadd2eb9320418b669da98ed69fba30/src/api/ping.controller.ts)

Evidências brutas da imagem/digest em `docker-evidence`; detalhes em `waha-contract.md`.
