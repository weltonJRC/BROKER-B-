# Broker-B — WAHA/GOWS + JRC Conversas

**Revisão R01 · 02/12/2026 · destino: [weltonJRC/BROKER-B-](https://github.com/weltonJRC/BROKER-B-)**

Este repositório começa como um pacote de engenharia para o desenvolvimento no Codex. Ele contém auditoria das fontes, arquitetura, contratos, configuração do Dokploy, matriz de funcionalidades e critérios de homologação. **O adaptador WAHA ainda precisa ser implementado. Não é uma imagem pronta do Broker com WAHA.**

O objetivo é aproveitar a base completa do Broker JRC e acrescentar WAHA com GOWS como motor de conexões QR, preservando multiempresa, painel, API, planos, permissões, Meta, grupos, mídia, histórico, automações, parceiros e integração bidirecional com o JRC Conversas.

## Comece aqui

1. Leia [o prompt completo para o Codex](docs/broker-b/CODEX.md).
2. Confira [as fontes e versões fixadas](config/sources.lock.json) e [as evidências](docs/broker-b/VERIFICACAO.md).
3. Importe a base auditada usando [o procedimento de inicialização](docs/broker-b/BOOTSTRAP.md). Preserve os arquivos deste pacote e as instruções do projeto original.
4. Siga [a especificação](docs/broker-b/architecture/system-overview.md) e [o plano de implementação](docs/superpowers/plans/2026-12-02-broker-b-waha-gows.md).
5. Use [o runbook do Dokploy](docs/broker-b/DOKPLOY.md), com os gates e os serviços separados por responsabilidade.

## Bases verificadas

| Componente | Referência observada |
|---|---|
| Broker atual | `ClaudioHideki/BrokerJRCIA`, `main`, `029818594b846ed0314d54c79d38239ddf5ec65a` |
| JRC Conversas | `ClaudioHideki/jrc-conversas-lab2`, `main`, `45baa3db07587081907140dceaa2cfb63cfecfb9` |
| WAHA | `2026.11.1`, `985aa2de9cadd2eb9320418b669da98ed69fba30` |
| GOWS | `devlikeapro/gows-plus`, `v1.0.50` |
| Imagem GOWS AMD64 | `devlikeapro/waha:gows-2026.11.1`, fixada por digest no Compose |
| Imagem GOWS ARM64 | `devlikeapro/waha:gows-arm-2026.11.1`, digest diferente |

Essas referências comprovam fontes e artefatos consultados, não a versão atualmente executada por cada cliente. A versão mais recente foi verificada em 02/12/2026; novas versões exigem nova comparação e homologação.

## Decisões principais

- O Broker continua sendo a fronteira de autenticação, autorização, cobrança e isolamento. Clientes e navegadores não recebem a chave administrativa WAHA.
- A API canônica de canais continua usando a família `QR`. O novo tipo interno é `WAHA_GOWS`; os valores legados `BAILEYS` e `META` são preservados.
- JRC Conversas → Broker → WAHA/GOWS é o caminho de saída. A entrada retorna pelo Broker. A aplicação Chatwoot embutida no WAHA fica desativada para não criar uma segunda entrega.
- Banco, Redis, sessões e armazenamento do Broker-B são isolados do Broker atual. Uma sessão tem um único proprietário ativo, com geração e fencing.
- O webhook padrão do WAHA não é um journal persistente. A paridade de captura exige o trabalho e os testes de falha descritos na especificação.
- O JRC Conversas atual permite uma origem de Broker por conta. O piloto usa uma conta separada. A migração de uma conta existente é coordenada; não se resolve apenas criando outra inbox.
- HTTP 200/202, `WORKING`, imagem construída e teste unitário são evidências diferentes de entrega e leitura no aparelho.

## Documentação

- [Auditoria do Broker](docs/broker-b/AUDITORIA-BROKER.md)
- [Contrato e capacidades WAHA/GOWS](docs/broker-b/WAHA-GOWS.md)
- [Contrato proposto do journal durável](docs/broker-b/JOURNAL-CONTRATO-PROPOSTO.md)
- [Integração com o JRC Conversas](docs/broker-b/JRCONVERSA.md)
- [Modelo de dados e isolamento](docs/broker-b/architecture/data-model.md)
- [Aceite, testes e cenários de falha](docs/broker-b/ACEITE.md)
- [Imagens, build e cadeia de fontes](docs/broker-b/IMAGENS.md)
- [Migração e retorno](docs/broker-b/CUTOVER.md)
- [Decisão arquitetural](docs/adr/0001-broker-b-waha-gows.md)

## Configurações

`deploy/waha/compose.yaml` prepara somente o motor isolado, sem cadastrar ou parear números. `deploy/broker-b/compose.target.yaml` é a composição candidata completa para **depois** da implementação do adaptador e dos gates. Não deve ser utilizada com a imagem original do Broker esperando suporte a WAHA.

Todos os valores de domínio, credenciais e capacidade são configurados no ambiente. Exemplos são sintéticos. Não colocar arquivos `.env` reais, sessões, QR Codes, telefones ou conteúdo de clientes no Git.
