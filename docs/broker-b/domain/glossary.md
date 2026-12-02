# Glossário

| Termo | Definição neste projeto |
|---|---|
| Organização/tenant | Empresa isolada pelo Broker em dados, permissões, credenciais e quotas. |
| Instância | Identidade lógica do canal WhatsApp no Broker. |
| Sessão WAHA | Sessão do motor, vinculada a uma instância e a uma geração. Não é credencial de cliente. |
| GOWS | Motor Go do WAHA que usa a biblioteca WhatsMeow. |
| Família QR | Contrato público de canal por pareamento; distinto da implementação do motor. |
| ProviderKind | Tipo interno: BAILEYS e META existentes; WAHA_GOWS proposto. |
| Account/inbox | Conta e caixa do JRC Conversas, validadas junto à organização e integração. |
| Journal de origem | Registro persistido no produtor antes de descartar a obrigação de entrega ao Broker. |
| Outbox/integration_jobs | Obrigações persistidas pelo Broker para processamento e entrega. |
| UNKNOWN | Resultado de efeito externo não comprovado. Requer conciliação antes de reenvio. |
| ACK | Confirmação cujo significado depende da etapa: custódia local, servidor WhatsApp, dispositivo ou leitura. |
| Fencing | Impedimento de um proprietário antigo de executar efeitos após mudança de geração/lease. |
| Custódia de mídia | Posse verificável dos bytes, hash, MIME e referência até o recibo exigido. |
| PERSISTED / MEDIA_PENDING | Recibos distintos no protocolo live do JRC Conversas; somente o primeiro inclui a mensagem persistida. |
