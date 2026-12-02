# Aceite e validação — Broker-B

A matriz de cenários está em [acceptance-matrix.csv](acceptance-matrix.csv). Todos os cenários novos começam em **PENDING**. Os 301 testes aprovados da base são evidência de partida; não marcam cenários WAHA como concluídos.

## Gates

| Gate | Critério para avançar |
|---|---|
| G0 — Base | Fonte completa importada no SHA fixado; instruções/licenças preservadas; build/typecheck/testes registrados |
| G1 — Contratos | WAHA_GOWS reconhecido em todos os consumidores; família QR preservada; Meta/BAILEYS sem regressão; capacidades explícitas |
| G2 — Sessões | Provisionamento/QR/identidade/reconexão, um proprietário e testes negativos entre tenants |
| G3 — Mensagens | Intenção persistida, tentativa antes do POST, UNKNOWN conservado, ACK monotônico, sem duplicidade por retry |
| G4 — Origem | Journal/ACK/replay comprovados por classe de evento e testes de crash; stock webhook não basta |
| G5 — Mídia/grupos/histórico | Custódia de bytes, hashes, limites, grupos/participantes/LID, live + replay sem duplicação ou automação indevida |
| G6 — JRConversa | Controle, onboarding, callbacks, live receipts, mídia/ACK, grants, distribuição, Flow/Typebot/NICO e account piloto |
| G7 — Operação | Migrations em fases, roles/RLS, todos os entrypoints, Compose, imagens, readiness e segredos corretos |
| G8 — Clientes | CI exata aprovada, piloto físico, carga medida com vários tenants e plano de corte/retorno |

## Ensaios essenciais e evidência esperada

- **Dois tenants:** executar os mesmos fluxos com empresas A/B. Trocar tokens, IDs, session, generation, inbox, anexos e credenciais; registrar recusas sem efeitos cruzados. Incluir catálogos, QR, histórico, retries e suporte delegado.
- **Idempotência:** uma intenção entregue três vezes gera uma saída; duas intenções diferentes com o mesmo texto geram duas saídas. Preservar intent_id, canonical message ID, provider raw/serialized ID e receipt.
- **Janela incerta:** interromper após o POST e antes do commit, e após o commit antes da resposta. O sistema não deve produzir um novo envio por timeout sem prova de falha anterior.
- **Origem:** matar Go, Node, consumer, banco e transporte nas fronteiras documentadas; lotar buffers; reiniciar e conferir sequências/lacunas. Não confundir replay de store eventual com journal de eventos.
- **Mídia:** imagem, áudio, vídeo e documento, incluindo formatos usados pelos clientes (JPEG/PNG, Ogg/Opus, PDF, Excel, CSV e ZIP). Conferir bytes, SHA256, nome, MIME, sentido, anexo individual e recibo. Um formato suportado por WAHA pode não estar liberado em todos os módulos do Broker; registrar rejeição explícita onde o contrato atual não aceita.
- **Limites reais JR:** live ingress aceita mídia até 16 MiB, com escrow pendente limitado por account. `MEDIA_PENDING` precisa evoluir para `PERSISTED` e message_id; mídia temporária perdida não pode ser marcada entregue.
- **ACKs:** mensagem/ACK fora de ordem, READ repetido, receipt de grupo por participante, geração antiga e external observed. HTTP aceito e sessão WORKING não substituem delivery/read.
- **Atendimento:** resposta pública, nota privada, anexo, CSAT, saudação, troca de agente/time, handoff, retomada e revogação de acesso. Não criar loop de espelho.
- **Funcionalidade completa:** percorrer a matriz dos 31 módulos e a de 35 categorias WAHA. Preservar funcionalidades existentes; recursos limitados/indisponíveis ficam explícitos. Contar rotas não demonstra suporte.
- **Escala:** declarar carga em mensagens/segundo, duração, distribuição por tenant, mídia, sessões ativas e reconexões. Registrar p50/p95/p99 por etapa, throughput, backlog, CPU, RSS, OOM, conexões DB e volume de storage. Comparar com o baseline sob a mesma carga; fixar metas antes da aprovação.

## Evidência por execução

Registrar commit e image digest de API, web, WAHA/GOWS, Rails e Sidekiq; versão/migrations PostgreSQL; configuração sanitizada; ID de execução; número de testes executados, aprovados, falhos e pulados; tipo de provider; cenário e artefatos. Não incluir telefone, nome de cliente, QR, token, payload privado ou URL assinada no repositório.

Uma prova de envio físico deve correlacionar a intenção no JR, mensagem canônica Broker, tentativa, provider ID, evento/ACK e recibo de volta. Uma prova de entrada deve correlacionar origem, custódia, mensagem Broker, live ingress e mensagem exibida no JR. O relato visual de uma mensagem isolada não substitui essa correlação.

## Suítes existentes

Ver comandos precisos nas auditorias. Priorizar providers, `qr-events`, `qr-dispatcher`, receipt, fleet, grupos, segurança de mídia, `chatwoot-live-receipts`, `chatwoot-human-intents`, `qr-outbound-observation`, onboarding, conversation cycles e autenticação. Integração PostgreSQL e storage exigem ambientes descartáveis.

No JRConversa, preservar specs de obrigação, live ingress, receipts, control/inbox, campanhas, mídia, Flow e testes de UI. A CI do SHA auditado tem falhas identificadas em UI, manifesto e lint. Corrigir/revalidar os gates antes de uma release coordenada; não simplesmente atualizar snapshots para silenciar falhas.

Não rodar `ci:verify` sem inspecionar: o agregador inclui restore-drill fora do escopo desta preparação. O plano lista testes adequados por incremento.
