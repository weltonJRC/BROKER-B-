# Imagens, fontes e build

## O que existe nesta revisão

A imagem oficial WAHA/GOWS foi identificada por tag/digest e metadata OCI, sem executar o container. `deploy/waha/Dockerfile` é um wrapper stock para piloto e mantém uma label `durable-origin=not-implemented`. Não é a imagem final com journal, nem uma compilação própria do Go.

A API/workers e o painel Broker-B ainda precisam ser construídos a partir do código implementado no Codex. As variáveis `BROKER_B_API_IMAGE`, `BROKER_B_WEB_IMAGE` e `BROKER_B_WAHA_IMAGE` são obrigatórias na composição alvo e não têm um digest fictício.

## Cadeia de fontes fixada

- Broker `029818594b846ed0314d54c79d38239ddf5ec65a`.
- WAHA `985aa2de9cadd2eb9320418b669da98ed69fba30`.
- GOWS `b4ef66df58ab5454151b662d81c3f31174e22491`.
- WhatsMeow efetivo `0ceff98a675edfe6ca39813cb8ad25c381f7b32f`, selecionado pelo replace do go.mod.
- Dashboard WAHA é dependência adicional fixada pelo `waha.config.json`; manter a proveniência mesmo desativado no runtime.

O Dockerfile WAHA oficial baixa o binário GOWS publicado; não compila esse Go. Para a imagem JRC, compilar o Go com os patches e incorporar o binário resultante. Não alterar a tag upstream nem afirmar que uma imagem com patches é o stock original.

## Receita de produção a implementar no Codex

1. Guardar fontes/upstreams e patches em diretórios controlados, com SHA e licenças. Usar submódulo ou fonte vendorizada com manifesto explícito; não baixar branch móvel durante build.
2. Criar `infra/waha/Dockerfile.jrc` e `infra/waha/patches/` na base importada. A receita deve compilar o GOWS JRC e a camada WAHA necessária, sem Chromium (`USE_BROWSER=none`, engine GOWS).
3. Fixar imagens de build e ferramentas. O Dockerfile GOWS auditado usa Go `1.26.10-bookworm`, instala protobuf generators com `@latest` e pacotes apt sem snapshot. Fixar versões compatíveis antes de chamar a receita reproduzível.
4. Implementar patches mínimos documentados: captura persistente antes do aceite aplicável, replay/receipt, preservação do plaintext e ACK síncrono, tratamento de falhas agrupadas, shutdown, DTO de id em mídia conforme contrato, autenticação dos RPCs/HTTP JRC e TLS verificável no sender HTTPS.
5. Preservar e executar os testes upstream. No Dockerfile WAHA, o estágio `test` é separado e não participa automaticamente do build de release; invocá-lo explicitamente.
6. Executar os testes JRC de contrato, crash, custódia, isolamento e comportamento da imagem final. Registrar versão reportada, engine, hashes e capabilities; não confiar somente na label.
7. Criar imagens API/web de um único commit Broker-B. Workers usam a API correspondente. Atualizar workflows herdados para o destino `weltonJRC/BROKER-B-` e nomes GHCR próprios; não publicar por engano nos nomes `claudiohideki/brokerjrcia-*`.
8. Publicar somente a revisão aprovada e registrar digests retornados pelo registry. Atualizar Compose com esses digests, completar inventário e executar piloto.

## Atenção a diferenças reais

- WAHA continua Node/NestJS mais subprocesso Go; não é uma reescrita completa do Broker em Go.
- A tag `gows-2026.11.1` auditada é AMD64; ARM usa `gows-arm-2026.11.1`. Os atestados `unknown/unknown` não são outras arquiteturas executáveis.
- A imagem stock tem Node old-space default muito maior que o limite de piloto. O Compose reduz esse orçamento e fixa threadpool; medir RSS/cgo/ffmpeg/Go.
- O sender HTTPS auditado usa `rejectUnauthorized:false`; manter o webhook interno privado no piloto e corrigir/verificar o caminho HTTPS da imagem de produção.
- `stop_grace_period` externo não substitui o timeout interno Go de 3s. Testar drenagem do journal antes de encerrar.
- Não iniciar o motor com sessão de produção para “testar a imagem”. O teste começa com storage vazio e contexto de laboratório.

## Evidência de release

Commit Broker-B; SHAs upstream; patch manifest e hashes; dependências efetivas; toolchain; resultado dos testes; SBOM/proveniência quando disponível; digest por arquitetura; logs sanitizados; status de publicação, implantação e aceite físico separados. O identificador de versão de produção deve ser novo e rastreável.
