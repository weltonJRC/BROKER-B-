# Estado verificável da preparação

**Revisão R01 — 02/12/2026, America/Sao_Paulo.** Este registro separa inspeção de fontes, testes de baseline, configuração e homologação de runtime. O estado de implantação não pode ser deduzido de uma versão em um repositório.

## 1. O que foi entregue

Pacote de desenvolvimento para `weltonJRC/BROKER-B-`: auditorias Broker/JRConversa/WAHA, fontes e imagens fixadas, arquitetura, modelo de dados, capacidades, contratos sintéticos, configuração candidata Dokploy, plano Codex, migração de base e matriz de aceite.

**Ainda não implementado nesta revisão:** adapter WAHA_GOWS do Broker, novo journal GOWS, ponte HTTP JRC, migrações novas, comandos novos, imagens próprias e integração física. Nenhum cliente foi cadastrado ou migrado por esta preparação; nenhum número foi pareado ou recebeu mensagem de teste. Não foi efetuado deploy do Broker-B.

## 2. Fontes auditadas

| Fonte | SHA | Evidência |
|---|---|---|
| Broker JRC | `029818594b846ed0314d54c79d38239ddf5ec65a` | [árvore fixada](https://github.com/ClaudioHideki/BrokerJRCIA/tree/029818594b846ed0314d54c79d38239ddf5ec65a), fonte local sem alterações |
| JRConversa | `45baa3db07587081907140dceaa2cfb63cfecfb9` | [árvore fixada](https://github.com/ClaudioHideki/jrc-conversas-lab2/tree/45baa3db07587081907140dceaa2cfb63cfecfb9), auditoria de contratos e CI |
| WAHA 2026.11.1 | `985aa2de9cadd2eb9320418b669da98ed69fba30` | [release](https://github.com/devlikeapro/waha/releases/tag/2026.11.1), controllers, engine, Dockerfile e configuração |
| GOWS v1.0.50 | `b4ef66df58ab5454151b662d81c3f31174e22491` | [árvore fixada](https://github.com/devlikeapro/gows-plus/tree/b4ef66df58ab5454151b662d81c3f31174e22491), storage, eventos, RPC e env |
| WhatsMeow efetivo | `0ceff98a675edfe6ca39813cb8ad25c381f7b32f` | [árvore fixada](https://github.com/devlikeapro/whatsmeow/tree/0ceff98a675edfe6ca39813cb8ad25c381f7b32f), `replace` efetivo em go.mod |

A pasta Evolution indicada como submódulo pelo Broker não foi inicializada nesta auditoria. Foi preservado o gitlink; não se afirma que houve build dessa fonte.

## 3. Inventários derivados do código

- **31 módulos** Broker e **301 arquivos** dentro desses módulos; inventário de **329 rotas literais locais** e **36 tipos de bloco de automação**. Rotas locais compostas não equivalem ao total de endpoints públicos.
- **150 arquivos / 870 linhas** com acoplamentos Evolution/Baileys; o índice serve para revisão, não para substituição automática.
- **15 serviços** no Compose Broker original e serviço fleet-register adicional no overlay. O alvo proposto possui **17 serviços**, incluindo manutenção e opcionais; não são 17 containers sempre ligados.
- WAHA: **182 rotas centrais**, **13 declarações condicionais** e **16 rotas herdadas de apps**, com condições e caveats no JSON. Não é prova de implementação GOWS.
- **35 categorias de capacidades** WAHA e **79 cenários de aceite** Broker-B. As capacidades não estão homologadas nesta revisão; todos os cenários novos estão `PENDING`.

Os índices estão em [evidence](evidence/broker-feature-map.json) e [contracts/waha](../../contracts/waha/capabilities.json). A auditoria detalha a profundidade de cada inspeção e os limites do baseline.

## 4. Testes locais efetivamente executados na base Broker

Ambiente: Node **24.22.3**, npm **11.19.1**, Vitest **4.1.12**. O projeto declara Node **24.19.0**; a divergência ficou registrada e o desenvolvimento/release deve usar a versão declarada ou justificar uma atualização própria.

`npm ci --ignore-scripts --no-audit --no-fund` terminou com sucesso, instalando 321 pacotes. A instalação não acionou scripts de lifecycle. Isso não representa build de imagens.

| Verificação | Resultado observado |
|---|---|
| Providers Evolution, mídia, contratos, eventos QR, HTTP/UI de grupos | **233 testes / 11 arquivos aprovados** |
| Dispatcher QR, ordenação de conexão, origin receipt e unidades fleet | **61 testes / 12 arquivos aprovados** |
| Transporte de origin journal em HTTP loopback sintético | **7 testes / 1 arquivo aprovado** |
| Total sem sobreposição | **301 testes / 24 arquivos aprovados** |
| `npm run typecheck` | **Aprovado, exit 0** |

Os comandos completos dos três conjuntos estão em [AUDITORIA-BROKER.md](AUDITORIA-BROKER.md). O relato do agente nesse documento informa que ele não executou typecheck; o coordenador executou-o separadamente, com o resultado acima.

Não havia `TEST_DATABASE_ADMIN_URL` nem `TEST_DATABASE_URL`, portanto as suítes PostgreSQL não foram executadas. Não houve `npm test` irrestrito nem `ci:verify`. O AGENTS da fonte exclui backup/dump/restore nesta tarefa; o workflow de imagem também documenta exclusões de testes de recovery quando fora do escopo. Suíte parcial aprovada não deve ser chamada de CI completa.

## 5. CI observada nos commits exatos

### Broker

[Run 46671236870](https://github.com/ClaudioHideki/BrokerJRCIA/actions/runs/46671236870) terminou com **success** no SHA auditado. É evidência remota da base, não do futuro adapter WAHA.

### JRConversa

| Workflow | Resultado e causa observada |
|---|---|
| [Build/GHCR 46898228182](https://github.com/ClaudioHideki/jrc-conversas-lab2/actions/runs/46898228182) | **success** |
| [NICO/Broker 46902935300](https://github.com/ClaudioHideki/jrc-conversas-lab2/actions/runs/46902935300) | **failure**: frontend `ConnectionsPage.spec.js:495:22`; teste de intenção única após envio explícito incerto esperava 1 chamada e observou 0. Etapa: 34 aprovados e 1 falho; Rails posterior pulado |
| [Flow QR 46902935181](https://github.com/ClaudioHideki/jrc-conversas-lab2/actions/runs/46902935181) | **failure**: manifesto `config/jrc_flow_ownership_guards.json` desatualizado, verificador `script/jrc_native_module_manifest.mjs:71:91`; job de conversation effects aprovado |
| [Projetos Portal 46902935318](https://github.com/ClaudioHideki/jrc-conversas-lab2/actions/runs/46902935318) | **failure**: RuboCop em 1.279 arquivos, 8 ocorrências, 6 corrigíveis; RSpec posterior pulado |
| [Backoffice 46902935451](https://github.com/ClaudioHideki/jrc-conversas-lab2/actions/runs/46902935451) | **failure**: mesmo manifesto Flow; job de fluxo comercial aprovado |

Essas falhas foram inspecionadas nos jobs do SHA auditado. Elas não provam um defeito de transporte no servidor atual e não foram corrigidas neste handoff. Precisam ser tratadas/revalidadas na release coordenada. O build ter passado não autoriza afirmar que todos os testes JR passaram.

## 6. Imagens e configuração

Tags e digests WAHA AMD64/ARM64 foram consultados no registro e comparados com manifests/configurações. Cada tag GOWS auditada tem uma arquitetura executável; o registro também inclui atestação sem arquitetura. Não selecionar `gows-2026.11.1` esperando execução ARM64.

PostgreSQL **16.16-alpine3.24** e Redis **7.4.12-alpine3.22** são candidatos fixados por digest, com metadados e plataformas verificados. **Não foram homologados com a aplicação**. A base auditada usava patches anteriores. Mudanças de patch/base Alpine precisam entrar no ensaio de boot e migração; consulta ao registro não é teste de banco.

Evidências compactas: [sources.lock.json](../../config/sources.lock.json), [infra-images.json](../../config/infra-images.json) e [waha-image-indexes.json](evidence/waha-image-indexes.json).

Validação estática do pacote:

```bash
python3 -m pip install -r scripts/broker-b/requirements-validation.txt
python3 scripts/broker-b/validate_handoff.py
python3 scripts/broker-b/validate_handoff.py --compose /caminho/docker-compose
```

O validador confere JSON, pins, links locais, vetores HMAC/hash, cobertura de cenários, topologia privada, defaults de sessão e wiring dos workers. O modo Compose usa arquivo temporário **sintético**, todos os profiles e `config --quiet`; não imprime o ambiente expandido e não cria containers. A evidência da execução desta revisão está em [handoff-validation.json](evidence/handoff-validation.json).

Foi ensaiado o merge da documentação com a base em repositório temporário. As **2.405 entradas** da base foram comparadas; **2.392 fora dos 13 caminhos editoriais conhecidos** permaneceram idênticas, e nenhum arquivo de runtime mudou. O merge manteve o SHA auditado como parent e ficou sem conflitos. A fixture era rasa: o primeiro ensaio detectou rejeição de shallow roots; o reteste usou `--update-shallow` e validou árvore/index, sem commit final ou push. A transferência do histórico remoto completo não foi ensaiada. [Evidência do bootstrap](evidence/bootstrap-rehearsal.json).

## 7. O que falta comprovar no ambiente de homologação

Não havia daemon Docker/Podman, Ruby/bundle nem PostgreSQL de teste neste executor. Não foram executados boot de serviços, migrations em banco, build WAHA/GOWS JRC, integração S3, Rails/Sidekiq local, login/QR, leitura de estado WhatsApp ou envio/recebimento físico.

Faltam os dados do **novo** Compose Broker-B, arquitetura/recursos do host, domínio/certresolver, digests próprios, origem/revisão efetiva do JR e account piloto. Os links antigos do Dokploy identificam outros ambientes; não são prova de que o novo serviço exista.

Use [environment.inventory.example.json](../../config/environment.inventory.example.json) para registrar apenas identificadores e metadados sanitizados. Valores secretos permanecem no gerenciador de configuração. A matriz de aceite exige teste adversarial com duas organizações e evidência de cada fronteira antes da entrada de clientes.
