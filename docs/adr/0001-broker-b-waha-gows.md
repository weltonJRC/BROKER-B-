# ADR 0001 — Broker-B com WAHA/GOWS

- **Data:** 02/12/2026.
- **Estado:** desenho adotado para implementação; homologação pendente.
- **Fontes:** `config/sources.lock.json`, auditorias Broker/WAHA/JRConversa.

## Contexto

O usuário escolheu WAHA com motor Go para uma nova instalação no Dokploy, preservando a base Broker JRC e sua integração de atendimento. A auditoria encontrou acoplamentos Evolution em provider, callbacks, dispatcher, grupos, histórico, fleet e configuração; também encontrou garantias que o webhook stock WAHA não oferece.

## Decisões

1. Derivar a base completa do Broker, sem reconstrução parcial do SaaS.
2. Usar WAHA 2026.11.1/GOWS v1.0.50 fixados por fonte e imagem; novo `ProviderKind=WAHA_GOWS`, família pública `QR`, valores legados preservados.
3. Manter o Broker como única integração de transporte com JRConversa. Desabilitar a app Chatwoot WAHA nesse caminho.
4. Isolar Broker-B fisicamente do stack atual e manter isolamento lógico/roles/RLS por tenant dentro do B.
5. Um proprietário por sessão/geração. Escala por atribuição de novas sessões a nós, não por réplicas concorrentes da mesma sessão.
6. Distinguir piloto funcional stock de homologação de origem durável. Implementar journal JRC em PostgreSQL dedicado, integrado ao produtor GOWS com semântica de ACK comprovada; não atribuir essa garantia ao stock.
7. Preservar intenção/idempotência/UNKNOWN/leases/fencing e recibos live do JRConversa. ID de mensagem pré-gerado não autoriza retry cego.
8. Piloto em account JRConversa dedicada. Migração da account atual exige plano coordenado; multi-Broker simultâneo na mesma account fica como evolução explícita separada.
9. Preservar Meta, SaaS, planos, API parceira, Flow, Typebot, grupos, histórico, mídia e módulos existentes; capacidades WAHA adicionais têm contrato e gates próprios.

## Consequências

A mudança é maior que uma troca de URL/image e exige trabalho em alguns consumidores do provider e no runtime. A UI do JRConversa pode preservar seu protocolo desde que o Broker mantenha a fachada; bugs/gates existentes do JR precisam ser tratados na release coordenada. O motor stock serve para aprender o contrato e parear o piloto, mas não é aprovação automática de clientes em produção.

## Aceite

Testes de isolamento e falha, contratos de mídia/status/grupos, migrações limpas e incrementais, CI exata, imagens fixadas, piloto físico e capacidade medida. Ver `docs/broker-b/ACEITE.md`.
