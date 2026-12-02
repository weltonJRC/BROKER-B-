# Tarefa completa para o Codex — Broker-B

**Revisão R01, 02/12/2026.** Este documento é a tarefa de desenvolvimento. A presença dos arquivos neste repositório não significa que o adapter, o journal ou a implantação já estejam prontos.

## Objetivo

Construir o Broker-B sobre a base **completa** do Broker JRC, acrescentando WAHA com a engine GOWS e preservando todas as funcionalidades existentes, a integração bidirecional com o JRConversa e o isolamento entre várias organizações/clientes. Entregar implementação, testes, imagens por commit/digest, composição Dokploy e evidências separadas de build, implantação e homologação física.

O pedido do produto é seguir os contratos e possibilidades reais do WAHA/GOWS e encaixá-los no produto que já existe. Não transformar este projeto em uma API mínima de envio nem substituir módulos do Broker por endpoints WAHA sem autorização, auditoria e semântica do produto.

## Leitura e fonte de verdade

1. Leia `AGENTS.md` e [CODEX-RULES.md](CODEX-RULES.md). Depois da importação, leia também todas as instruções originais aplicáveis.
2. Leia [BOOTSTRAP.md](BOOTSTRAP.md), [VERIFICACAO.md](VERIFICACAO.md) e [sources.lock.json](../../config/sources.lock.json).
3. Leia [arquitetura](architecture/system-overview.md), [modelo de dados](architecture/data-model.md), [auditoria Broker](AUDITORIA-BROKER.md) e [contrato JRConversa](JRCONVERSA.md).
4. Leia [WAHA/GOWS](WAHA-GOWS.md), [ambiente WAHA](WAHA-AMBIENTE.md), [journal proposto](JOURNAL-CONTRATO-PROPOSTO.md), [Dokploy](DOKPLOY.md) e [imagens](IMAGENS.md).
5. Execute o [plano por etapas](../superpowers/plans/2026-12-02-broker-b-waha-gows.md), fechando os gates de [aceite](ACEITE.md). Atualize a [matriz de cenários](acceptance-matrix.csv) com evidências reais.

Os relatórios citam caminhos da base auditada. Antes da importação, esses arquivos ainda não estão neste repositório. Não crie substitutos vazios para satisfazer referências.

### Pins iniciais

| Componente | Pin |
|---|---|
| Broker | `ClaudioHideki/BrokerJRCIA@029818594b846ed0314d54c79d38239ddf5ec65a` |
| JRConversa | `ClaudioHideki/jrc-conversas-lab2@45baa3db07587081907140dceaa2cfb63cfecfb9` |
| WAHA | `2026.11.1`, commit `985aa2de9cadd2eb9320418b669da98ed69fba30` |
| GOWS | `v1.0.50`, commit `b4ef66df58ab5454151b662d81c3f31174e22491` |
| WhatsMeow efetivo | `0ceff98a675edfe6ca39813cb8ad25c381f7b32f`, seleção do `replace` em go.mod |

Os digests por arquitetura estão no lock. Se novas versões existirem ao iniciar a implementação, registre o delta e homologue; não substitua silenciosamente os pins por `latest`.

## Regras de implementação

### 1. Preservar o produto inteiro

Importe a árvore completa e o histórico da base conforme BOOTSTRAP. Preserve licenças, instruções, migrações, testes, contratos, painel, autenticação, RBAC, organizações, planos/quotas, billing existente, API keys, canais, Meta, BAILEYS, mensageria, mídia, grupos, histórico, automações, Typebot, Flow, parceiros, CCLX, administração e lifecycle.

Use [broker-feature-map.json](evidence/broker-feature-map.json): foram inventariados 31 módulos, com obrigações de preservação por módulo. A existência de código não comprova que cada recurso esteja homologado. Preserve também os limites reais da base: funcionalidades atualmente indisponíveis não devem aparecer como prontas após a mudança de motor.

### 2. Abstrair o motor em todos os consumidores

Adicione `WAHA_GOWS` ao provider interno e `waha_gows` ao adapter/configuração. Preserve `BAILEYS` e `META` para dados e operações legadas. Mantenha `provider: "QR"` na fachada canônica `/v1/channels`. Evolua explicitamente enums de rotas legadas e clientes Broker-B.

Implemente um predicado QR único e switches exaustivos. WAHA não pode cair no ramo Meta por ser diferente de BAILEYS. O adapter de lifecycle sozinho é insuficiente: mensagens, grupos, identidade, mídia, settings, reconciliação, histórico, fleet, workers e UI também dependem da Evolution atual. Use [o índice de acoplamento](evidence/broker-provider-coupling-index.json) como revisão dirigida; não faça substituição global de strings.

### 3. Garantir isolamento desde o banco até o efeito externo

Toda operação deve resolver organização, conta do provider, instância, nó, sessão, geração, destino JR e autorização. Um `session_name` recebido do cliente ou do webhook não autoriza acesso. Preserve RLS, roles segregadas e chaves estrangeiras compostas; novas tabelas devem impedir referências cruzadas também no banco.

Sessões, credenciais e filas precisam de um proprietário ativo, lease e fencing. Chaves de idempotência e caches devem incluir os escopos apropriados. Teste dois tenants com IDs iguais/repetidos, credenciais trocadas, mídia, catálogos, QR, grupos, histórico, retries e administração delegada. Imponha limites e justiça de processamento por organização.

### 4. Construir envio e recepção com provas de custódia

Preserve intenção humana, mensagem canônica, outbox, attempt, enqueue após COMMIT, recuperação, leases e estados incertos. Pré-aloque e persista o ID de provider quando o endpoint e a imagem exata suportarem `id`. Um ID estável não é prova de idempotência física do POST.

Timeout, crash ou resposta ambígua depois de possível envio resultam em `UNKNOWN`, seguido de conciliação. Não gerar nova intenção/ID e reenviar automaticamente. Uma intenção repetida deve produzir uma única operação lógica; duas intenções distintas com texto igual devem continuar distintas.

Verifique HMAC WAHA sobre bytes brutos; separe evento, mensagem e tentativa HTTP. Normalize `fromMe`, chat, participante, LID/PN, IDs serializados e ACKs segundo GOWS, não segundo Evolution. Duplicatas e eventos fora de ordem não podem regredir estado, repetir automação ou criar loop com JRConversa.

### 5. Implementar o journal necessário à garantia declarada

A imagem oficial serve para ensaio funcional; não contém o journal JRC especificado aqui. Implemente a captura no produtor GOWS e a ponte privada Node/HTTP conforme [JOURNAL-CONTRATO-PROPOSTO.md](JOURNAL-CONTRATO-PROPOSTO.md), preservando os contratos de custódia já existentes no Broker.

Escolha e prove a fronteira de COMMIT/ACK por classe de evento, com PostgreSQL dedicado de origem, namespace/geração, sequência, hash, replay e confirmação durável. Trate bytes de mídia e a janela de decriptação separadamente. Gate de produção deve falhar quando a imagem não oferece as capacidades obrigatórias. Webhook com retry em memória não substitui esse trabalho. Não prometer exactly-once universal no WhatsApp.

### 6. Integrar o JRConversa pelos contratos existentes

Mantenha controle/onboarding em `/v1/integrations/chatwoot/control`, autenticação `X-JRC-API-Key`, ator externo e idempotência. Mantenha callback humano assinado, obrigação durável e correlação da intenção. Mantenha live ingress `jrc-live-ingress/1`, hash canônico, lookup de receipt, `PERSISTED`/`MEDIA_PENDING` e atualização monotônica de delivery.

Uma conta JR atual aceita **uma origem de Broker**. Use account piloto dedicada. A mesma account não pode operar dois Brokers apenas criando outra inbox ou adicionando origens à allowlist. A migração posterior exige o procedimento coordenado de [CUTOVER.md](CUTOVER.md).

Conserve distribuição/agentes/times, acesso, notes privadas, atendimento humano, Flow/Typebot/NICO, retomada, templates e campanhas dos providers que já os suportam. Não habilite simultaneamente a app Chatwoot embutida no WAHA. Tokens JR, segredo callback, chave WAHA e chave do journal são contratos distintos.

### 7. Respeitar as capacidades reais

Use [capabilities.json](../../contracts/waha/capabilities.json) e [endpoint-inventory.json](../../contracts/waha/endpoint-inventory.json). Rotas declaradas no controlador não garantem implementação GOWS. Cada função precisa de estado: implementada e testada, implementada ainda não homologada, não suportada, ou fora do contrato atual JR.

Texto, mídia, reply, reações, edição/exclusão, ACK, presença, contatos, grupos, participantes, polls, labels, status, canais, histórico e eventos de chamadas precisam de decisões explícitas. Não apresentar um evento de chamada como telefonia/WebRTC pronta. Não misturar templates oficiais Meta com mensagens QR.

### 8. Entregar todos os serviços e migrações

A composição candidata possui 17 serviços, incluindo tarefas de manutenção. Implemente o wiring em todos os entrypoints: API, mensageria, live mirror, automação, IO, parceiros, scheduler, histórico, lifecycle, sandbox, migrate e engine-register. Use a lista de [services.csv](../../deploy/broker-b/services.csv).

`provision.mjs` original cria Evolution incondicionalmente; deve receber seleção explícita. Drizzle executa migrations pendentes numa transação: acrescentar enum e usá-lo em outro arquivo não resolve a necessidade de COMMIT. Teste instalação limpa, upgrade de 0098, falha e retomada entre fases.

Somente o proxy web é público. PostgreSQL, Redis, WAHA e journal permanecem privados, com volumes/credenciais novos. WAHA não inicia sessões automaticamente. `/ping` mede liveness; readiness do journal/sessão/schema/ownership deve ser específica.

## Validações e limites desta entrega inicial

Há 301 testes de baseline aprovados e `npm run typecheck` aprovado, detalhados em VERIFICACAO. Isso não homologa WAHA. A CI do JRConversa auditado contém falhas conhecidas de frontend, manifesto e lint; o build bem-sucedido não elimina esses gates.

Para cada incremento, escreva testes funcionais que comprovem o contrato antes da alteração, execute o conjunto relevante e registre o resultado. Testes de banco requerem infraestrutura descartável. Para liberação, use commit e digest exatos, PostgreSQL/Redis reais de homologação, dois tenants, JR piloto e WhatsApp físico autorizado.

Não execute comandos agregados com backup/restore proibidos pelas regras locais. Não altere produção, pareie números reais ou envie mensagens reais durante o bootstrap. Conclua as etapas locais autorizadas e deixe o inventário preenchível para a etapa de implantação.

## Entregáveis do desenvolvimento

- Base completa preservada e diff do novo motor revisável.
- Adapter, normalização, capabilities, ingress/egress, journal e todos os workers implementados, com limites explícitos.
- Contratos JR preservados e provas de ida/volta, mídia, ACK, intent/receipt e isolamento.
- Migrations, probes, roles, imagens e Compose validados no ambiente de homologação.
- Matriz de aceite atualizada com executado/aprovado/falho/pulado e links para evidências sanitizadas.
- Inventário de release, capacidade medida, runbook de operação/corte/retorno e pendências conhecidas.

Comece pelo G0 e siga o plano. Não marque uma fase concluída apenas porque há código, um container está healthy ou uma resposta HTTP foi 200.
