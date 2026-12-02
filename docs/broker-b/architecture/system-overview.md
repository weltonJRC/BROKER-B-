# Especificação de arquitetura — Broker-B R01

**Data:** 02/12/2026. **Estado:** desenho para implementação no Codex, baseado nas revisões de `config/sources.lock.json`. Nenhum recurso novo é declarado pronto por estar descrito aqui.

## 1. Resultado esperado

Um Broker multicliente que preserve o produto atual e permita canais QR servidos por WAHA/GOWS. O JRC Conversas continua responsável pela experiência do operador, conversas, distribuição e módulos próprios; o Broker continua responsável por identidade de transporte, sessões, normalização, custódia, filas, permissões, limites e integrações. O motor executa o transporte WhatsApp e não substitui o SaaS.

A base deve ser importada integralmente. A matriz do Broker e a matriz WAHA são listas de cobertura: cada funcionalidade recebe um estado verificável. Recursos disponíveis em outra engine WAHA não são automaticamente recursos GOWS. Uma função sem representação no JRConversa exige contrato e UI próprios, ou deve permanecer declarada indisponível nessa interface.

## 2. Topologia e propriedade

```mermaid
flowchart TD
  Users[Clientes e operadores] --> Web[Painel Broker e JRConversa]
  Web --> API[API Broker-B]
  JR[JRConversa Rails e Sidekiq] <--> API
  API --> PG[PostgreSQL Broker-B]
  PG --> Workers[Workers por responsabilidade]
  Workers --> WAHA[WAHA GOWS atribuído]
  WAHA <--> WA[WhatsApp]
  WAHA --> Journal[Journal de origem durável]
  Journal --> API
  Workers --> S3[Custódia de mídia privada]
  Workers --> Redis[Redis Broker-B]
```

É uma topologia proposta. O journal em origem é trabalho de implementação e homologação; não existe automaticamente na imagem stock. O fluxo JRConversa/WAHA não possui um conector direto adicional nesta arquitetura.

- Um único projeto Compose `broker-b` no Dokploy pode conter vários containers; não é um único container para toda a aplicação.
- Somente o painel/proxy público entra na rede Traefik. API, PostgreSQL, Redis, sessões e WAHA ficam em redes privadas. Processos que chamam WhatsApp, JRConversa ou S3 precisam de egress explícito.
- Cada sessão é atribuída a exatamente um nó WAHA e uma geração. Aumentar réplicas de um serviço usando as mesmas sessões não é estratégia de escala.
- API e workers podem escalar com claims transacionais, leases e fencing. O pool de motores escala por novas atribuições, sem compartilhar uma sessão ativa entre dois proprietários.
- No piloto, armazenamento local persistente de sessões é aceitável com único escritor. A migração para storage PostgreSQL WAHA é uma escolha própria, com usuário/banco dedicados; não reutiliza tabelas do Broker.

## 3. Taxonomia de providers e compatibilidade

**Decisão:** acrescentar `WAHA_GOWS` ao tipo interno. `BAILEYS` e `META` permanecem válidos. A família pública de `/v1/channels` permanece `QR` para os dois transportes QR. A configuração de adapter pode usar o identificador `waha_gows`.

As rotas legadas `/v1/instances`, `/v1/provider-accounts` e `/v1/messaging/channels` têm enums `BAILEYS|META`. Ampliar o schema de modo explícito, atualizar o cliente Broker-B e registrar a mudança; não enviar `BAILEYS` quando o motor real é GOWS. Testar clientes que fazem switches estritos e preservar respostas para registros legados.

Introduzir o predicado único `isQrProviderKind(kind)` e capacidades registradas por provider. Descoberta, onboarding JRConversa, workers, grupos, API parceira, lifecycle, limites, UI e filtros SQL devem usar a mesma elegibilidade. Não substituir todas as ocorrências textuais de Evolution/Baileys: contratos históricos e o provider legado ainda precisam permanecer válidos.

`WhatsAppProvider` e `WhatsAppProviderAdmin` já definem provisionamento, conexão, status, disconnect, lookup, reconcile e deprovision. Implementar `WahaProviderAdapter` preservando deadline/AbortSignal, erros públicos sanitizados e reconciliação de criação. Os clientes de mensagens, grupos, workspace e mídia existentes são superfícies adicionais; implementar equivalentes sem esconder dependência direta Evolution em workers.

## 4. Invariantes multitenant

1. Resolver `organization_id` da autenticação e da rota/vínculo autorizado, nunca confiar no tenant enviado no webhook ou no session name.
2. Consultar atribuição `(organization_id, instance_id, provider_account_id, engine_node_id, session_name, generation)` antes de qualquer operação. Sessões devem ter nomes opacos derivados de identificadores internos, sem telefone ou nome comercial.
3. Eventos de uma geração antiga não podem alterar identidade, status, custódia ou callbacks de uma sessão recriada.
4. Broker PostgreSQL conserva RLS e roles segregadas. Todas as tabelas novas e chaves estrangeiras usam o tenant; chaves únicas incluem escopo de instância/geração quando necessário.
5. A chave administrativa WAHA fica no backend e serve para provisionamento controlado. Chaves por sessão, quando usadas, têm ações explicitamente limitadas e são cifradas. Nunca são a autenticação pública do cliente Broker.
6. Mídia é isolada por organização, mensagem e autorização; cache de mídia/QR não pode usar apenas provider message ID global. URLs externas são temporárias e autorizadas. URLs privadas WAHA não são repassadas ao navegador JRConversa.
7. Quotas, suspensão, rate limits, tamanho de arquivo, concorrência e capacidade são aplicados por tenant antes do efeito. Uma empresa com fila grande não pode monopolizar todos os workers.
8. Logs, métricas e suporte usam IDs internos e códigos de falha, sem payload, telefone, QR, tokens ou URLs assinadas.
9. Catálogos, buscas, reconciliação, retries, exportação, histórico, administração delegada e suporte também são operações isoladas — não apenas as rotas de envio.
10. Testar duas empresas com nomes de sessão semelhantes, mesmo texto, IDs de provedor repetidos e credenciais trocadas. A expectativa é bloqueio cruzado, não ausência de erro.

## 5. Envio e resultado incerto

Preservar o caminho intenção → mensagem canônica/outbox → claim → registro de tentativa → efeito externo → evidência/recibo. Os registros de intenção e trabalho continuam transacionais; enqueue ocorre após COMMIT e há recovery para perda entre commit e enqueue.

Para GOWS, o endpoint de texto aceita `id` fornecido pelo cliente e existe geração de ID pela API. Persistir o ID escolhido **antes** do POST, junto da tentativa, instância e geração. O código GOWS também propaga `request.id` em mídia, mas o DTO público de mídia não o declara: comprovar com teste de contrato da imagem exata antes de depender dessa capacidade.

Um ID pré-gerado não prova idempotência do POST no servidor. Timeout após escrita, conexão fechada depois de aceite, resposta inválida e crash antes do commit local produzem `UNKNOWN`. Conciliar por ID, sessão, chat, direção, geração e evidência; não gerar outro ID para reenviar a mesma intenção. Se não houver prova suficiente, manter em revisão. Conteúdo igual não é chave de deduplicação.

ACKs avançam monotonicamente: aceite do servidor pode sustentar SENT; confirmação de dispositivo DELIVERED; leitura READ; áudio tocado deve preservar o evento PLAYED e sua representação aprovada. `WORKING` e HTTP 2xx não são DELIVERED. ACK de grupo não significa que todos os participantes leram; manter evidência por participante quando disponível.

## 6. Recepção e garantia de origem

### 6.1 Piloto funcional stock

O webhook autenticado pode alimentar uma inbox persistente do Broker. Verificar HMAC SHA512 sobre os bytes exatos e a atribuição sessão/engine. `X-Webhook-Request-Id`, `body.id` e `payload.id` têm significados distintos: tentativa HTTP, evento e mensagem. Deduplicar por fonte/instância/geração/evento; normalizar mensagens e progressões ACK por suas chaves próprias.

O ACK HTTP só sai após o COMMIT da custódia exigida. Erros transitórios persistentes precisam gerar falha observável e fila de revisão, sem descarte silencioso. Isso melhora a fronteira do Broker, mas **não recupera um evento perdido antes de chegar nele**.

### 6.2 Gate de origem durável

Na versão auditada, WAHA WebhookSender mantém retries em memória, e o stream GOWS possui caminho de descarte por buffer cheio. O armazenamento GOWS também é assíncrono em relação à emissão. Portanto, webhook + Redis no Broker não demonstra paridade com o journal do Broker atual.

O trabalho de produção deve instrumentar o produtor GOWS nos pontos identificados no relatório WAHA: `GoWS.handleEvent`, construção da sessão e registro do handler. O WhatsMeow efetivamente fixado oferece `SynchronousAck`, `EnableDecryptedEventBuffer` e `AddEventHandlerWithSuccessStatus`. Validar a semântica de cada tipo de evento no commit fixado antes de habilitar essas opções.

Contrato do journal proposto: ID estável; namespace de sessão/geração; payload versionado; hash; sequência por sessão; COMMIT durável antes de liberar ACK/distribuição; replay independente do stream gRPC; confirmação idempotente de custódia do Broker; retenção enquanto houver obrigação. Falha de storage não pode ser convertida em sucesso. Mídia precisa de custódia dos bytes ou obrigação recuperável comprovada, não apenas uma URL que expira.

Usar PostgreSQL dedicado de origem ou armazenamento transacional local com garantia de flush definida. A escolha e o formato precisam de ADR antes do patch. Esta revisão escolhe **PostgreSQL dedicado para o journal JRC de origem**, distinto do banco de sessões GOWS; no início pode ser outro database no mesmo servidor isolado de homologação. Um único escritor lógico por sessão e os índices de escopo são obrigatórios.

A matriz de garantias deve distinguir texto, mídia, grupo, edit/delete/reaction, status, contatos e histórico. O journal atual também tem limites; não reivindicar garantia irrestrita. Testes de crash precisam cobrir antes/depois da decriptação, antes/depois do COMMIT de origem, antes/depois do COMMIT Broker, stream cheio, reinício do Go/Node e mídia indisponível. A promessa é a garantia demonstrada nesses limites, não exactly-once universal do WhatsApp.

## 7. Identidade, grupos, histórico e recursos

- Preservar JIDs `@c.us`, `@lid` e `@g.us`; não converter LID em telefone por substituição de sufixo. Resolver aliases por evidência do provider e escopo da sessão.
- GOWS possui formato contraintuitivo: `from` pode representar o chat, inclusive em saída, e `to` pode ser nulo. Usar `fromMe`, chat/ID e participante segundo o contrato auditado; não reutilizar o parser Evolution.
- Grupo tem identidade própria; participante não é o destinatário do chat. Manter seleção, papel vigente, identidade autorizada, distribuição e revisões do catálogo.
- Histórico é um pipeline distinto do live. Não reler schema Evolution esperando que seja schema WAHA; implementar fonte GOWS, cursores e provas de completude explícitas. Não ativar automação ou nova saída durante replay histórico.
- Recursos adicionais WAHA (reações, edição, exclusão, polls, contatos, localização, presença, labels, status, canais, perfil, proxy e chamadas) entram na matriz de capacidades. Cada operação autorizada exige resultado, eventos de retorno, representação no Broker e compatibilidade JRConversa definidos. Não publicar botões para métodos `NotImplemented` do GOWS.

## 8. JRConversa e funcionalidades preservadas

Preservar o plano de controle `/v1/integrations/chatwoot/control`, callback HMAC de inbox, intenções humanas, live ingress, recibos, grants, distribuição, atendimento, campanhas Broker, Flow e NICO. O contrato detalhado está em [JRCONVERSA](../JRCONVERSA.md).

A account piloto é dedicada. O código atual impede duas origens por account e impede reatribuir uma inbox vinculada como simples edição. Migração por account ou evolução multi-Broker são tarefas explícitas, sem apagar histórico/recibos/bindings para contornar a restrição.

Meta oficial continua no provider próprio. SaaS/RBAC/planos/quotas, UI, API parceira/CCLX, Typebot, automações e observabilidade não são removidos. Alterações de transporte precisam passar os testes de regressão desses consumidores.

## 9. Escala e operação

Não estabelecer capacidade por contagem de sessões sem medir volume, mídia, reconexões e concorrência. Medir percentis por etapa, backlog por tenant, tempo de claim, taxa de UNKNOWN, dedupe, erros de mídia, sessões fora de WORKING, uso de CPU/memória, conexões PostgreSQL e crescimento do journal.

Aprovar cenários progressivos com pelo menos duas empresas, limites por empresa, filas concorrentes e falha de um motor. Registrar a taxa de mensagens e a janela temporal; “250 mil mensagens” sem período não dimensiona infraestrutura. Planejar novos nós e atribuições antes de aumentar concorrência ilimitadamente.

Critérios completos em [ACEITE](../ACEITE.md). Deploy e migração continuam etapas separadas da escrita de código.
