# Personas e limites de acesso

| Persona | Acesso esperado |
|---|---|
| Administrador de plataforma JRC | Capacidade, shards, saúde, quotas, auditoria e operação controlada de clientes. Sem exibição habitual de segredos. |
| OWNER/ADMIN da empresa | Canais, integrações e configurações permitidas da própria empresa. |
| Operador JRConversa | Conversas e caixas autorizadas; ações de conexão apenas conforme grants vigentes. |
| Integração parceira | API key com escopos e organização fixos, limites e callbacks próprios. |
| Worker | Papel de banco e credenciais mínimos para a função, claim/lease/fencing e contexto de tenant obrigatório. |
| Motor WAHA | Executa operações de sessões atribuídas; não administra planos, usuários, contas JRConversa ou autorização de clientes. |
