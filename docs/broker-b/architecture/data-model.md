# Modelo de dados — extensão proposta

Revisão R01. O schema existente do Broker é preservado. Esta é uma especificação de migrações, não SQL já instalado.

## Entidades existentes a conservar

`organizations`, usuários/papéis, contas de provider, instâncias, canais, mensagens, mídia, inbox/outbox, `integration_jobs`, vínculos JRConversa, intenções humanas, tentativas, leases, revisões, limites, operações de onboarding, automações, grants, histórico e fleet. Nomes adicionais e índices devem ser conferidos na revisão importada; não substituir o schema por tabelas simplificadas.

## Extensões propostas

| Entidade lógica | Chave/escopo | Conteúdo e regra |
|---|---|---|
| Provider WAHA | provider account da organização | tipo WAHA_GOWS, nó autorizado, credencial cifrada, referência imutável da versão e capacidades |
| Atribuição de sessão | org + instance + generation | node_id, session_name, status, lease/fencing, identidade observada/aprovada; uma atribuição ativa |
| Inbox de eventos WAHA | org + instance + generation + source_event_id | bytes/hash/tipo/versionamento, estado de normalização, erro sanitizado; mesmo ID com hash diferente conflita |
| Tentativa de saída | org + canonical_message_id + attempt_id | intenção, lease_token, provider_id pré-alocado quando disponível, fase, request_hash, resultado/UNKNOWN e prova |
| Alias de identidade | org + instance + generation + jid | LID/PN/grupo, evidência e validade; sem resolução global entre tenants |
| ACK de destinatário | org + instance + generation + provider_message_id + participant | estado monotônico e timestamp da fonte; não declarar leitura de todo grupo por um recibo |
| Journal de origem JRC | source_id + session_generation + event_id | sequência, conteúdo/hash, estado/ack de custódia, tentativas, obrigação de mídia; credencial e banco separados |
| Manifesto de mídia | org + media_id | bytes/tamanho/MIME/hash, storage object privado, obrigações de retenção e recibos |

As tabelas podem estender estruturas existentes se o contrato e os índices já atenderem. Evitar duas outboxes concorrentes para a mesma intenção.

## Constraints e RLS

- Chaves estrangeiras compostas devem carregar organization_id para impedir referências cruzadas.
- RLS nas novas tabelas tenant; acesso administrativo/fleet/origem separado e auditável.
- Índices de idempotência incluem instância/geração quando a fonte pode reutilizar IDs.
- Guards antes e depois de chamadas externas: confirmar revisão de credencial, destino, identidade e ownership.
- Eventos duplicados não apagam a prova original; divergência de hash gera conflito.
- Mensagens antigas continuam atribuídas ao motor original, mesmo após um novo pareamento GOWS.

## Enum e migração

Adicionar `WAHA_GOWS` a `provider_kind` é uma alteração real de schema. O migrator Drizzle auditado executa todas as migrations pendentes numa transação. PostgreSQL não permite usar um valor novo de enum antes do commit que o adicionou. **Dois arquivos de migration não garantem duas transações.**

Implementar uma fase explícita de atualização do enum com commit, seguida das migrations que usam o valor, ou reformular os novos objetos para que não o usem até uma fase posterior validada. Registrar a decisão, travas, idempotência e estado de migração; nunca editar o journal de migrations para aparentar aplicação. Testar instalação limpa e upgrade da base exata, com falha e retomada entre fases.

Fonte PostgreSQL: https://www.postgresql.org/docs/16/sql-altertype.html (seção Notes). Fonte local auditada: `apps/api/src/db/migrate.ts` e `drizzle-orm@0.45.2/pg-core/dialect.js`.

## Separação física e migração de dados

Broker-B tem banco/roles/Redis/volumes próprios. GOWS não usa migrations Prisma da Evolution. Estado de autenticação Evolution não é importado como sessão GOWS. O novo pareamento deve comprovar identidade e proprietário.

A migração de clientes deve especificar o conjunto de identidades, histórico, recibos, anexos, quotas, vínculos JR e intenções pendentes a preservar. Não copiar segredos via Git nem executar importação de dados reais como parte de npm install/build/start. Operações de retenção, backup e restauração existentes permanecem documentadas no produto; não foram executadas nesta preparação.
