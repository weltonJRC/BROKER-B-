# Importar o Broker completo preservando o handoff

O novo repositório começa com a especificação. O Broker funcional está na fonte auditada. A importação deve preservar a árvore completa, o histórico e as instruções da origem, sem reconstrução manual de módulos.

## 1. Preparar uma branch de desenvolvimento

No clone de `weltonJRC/BROKER-B-`, confirme árvore limpa e leia as instruções. Se houver alterações do usuário, preserve-as e faça a importação em checkout/worktree isolado.

```bash
git status --short
git rev-parse --is-shallow-repository
git switch -c feat/waha-gows
git remote add broker-base https://github.com/ClaudioHideki/BrokerJRCIA.git
git fetch --no-tags broker-base 029818594b846ed0314d54c79d38239ddf5ec65a
git show 029818594b846ed0314d54c79d38239ddf5ec65a:AGENTS.md
```

Se o remote já existir, confira a URL antes de reutilizá-lo. O SHA deve coincidir com `config/sources.lock.json`; não importar o `main` móvel sem comparar o delta. Leia o AGENTS da origem antes de executar seus scripts. Este procedimento não autoriza deploy nem transferência de dados produtivos.

Se o clone tiver histórico raso, complete o histórico a partir do remote correto antes de declarar a importação histórica concluída. Inspecione o stderr do fetch/merge: um fetch local de fonte rasa pode rejeitar shallow roots, e Git pode até responder `Already up to date` junto de erros de leitura de parents. Não basta olhar exit code ou a frase final; confirme a árvore e o parent do merge. Use a fonte GitHub completa na importação definitiva.

## 2. Unir os históricos

```bash
git merge --allow-unrelated-histories --no-commit 029818594b846ed0314d54c79d38239ddf5ec65a
git diff --name-only --diff-filter=U
```

Conflitos `add/add` em documentação de governança são esperados. O merge continua em aberto até resolução e revisão; não use `reset --hard`, `git clean` nem `--force` para terminar a importação.

### Conflitos conhecidos da revisão R01

Nos caminhos abaixo, mantenha integralmente o conteúdo da **origem Broker** e acrescente referências ao pacote Broker-B. O conteúdo inicial deste handoff continua no histórico e as especificações próprias estão em `docs/broker-b/`.

```text
AGENTS.md
INIT.md
README.md
ROADMAP.md
TASKS.md
docs/adr/0000-template.md
docs/adr/README.md
docs/architecture/data-model.md
docs/architecture/system-overview.md
docs/domain/business-rules.md
docs/domain/glossary.md
docs/domain/personas.md
.gitignore
```

`.gitignore` precisa de união das regras: preservar as regras originais e acrescentar proteção para `.env` reais, sessões e artefatos do piloto. Não excluir arquivos `.env.example`. Não resolver automaticamente qualquer caminho desconhecido.

Para cada conflito conhecido de documentação, depois de confirmar que o lado `theirs` é o commit Broker fixado, é possível selecionar a origem com `git checkout --theirs -- CAMINHO`, revisar o arquivo e fazer staging. Os comandos são por arquivo; nunca use `git checkout --theirs .` indiscriminadamente.

Acrescente ao **AGENTS original**, sem apagar suas regras:

```markdown
## Extensão Broker-B

Leia também `docs/broker-b/CODEX-RULES.md`, `docs/broker-b/CODEX.md` e
`docs/broker-b/VERIFICACAO.md`. O plano Broker-B é aditivo à base;
preserve funcionalidades, contratos, isolamento, licenças e dados legados.
```

Acrescente ao README original uma seção com links para `docs/broker-b/CODEX.md`, `docs/broker-b/architecture/system-overview.md`, `docs/broker-b/DOKPLOY.md` e `docs/broker-b/ACEITE.md`. Em ROADMAP/TASKS originais, adicione os links para os arquivos homônimos dentro de `docs/broker-b/`. Em `docs/adr/README.md`, registre o novo ADR, preservando os anteriores.

O material Broker-B em `docs/broker-b/architecture/` e `docs/broker-b/domain/` não substitui os documentos da base em `docs/architecture/` e `docs/domain/`. Revise ambos e reconcilie divergências por ADR conforme a implementação avança.

## 3. Preservar a base antes de alterar comportamento

Confirme que a árvore importada inclui apps/api, apps/web, packages, migrations, scripts, infra, workflows, testes, arquivos de licença e gitlinks. Não remova o submódulo Evolution enquanto o provider legado e seus testes dependerem dele. O gitlink está preservado; a inicialização é uma operação separada, conforme a tarefa precisar.

```bash
git diff --check
git diff --cached --stat
git diff --name-only --diff-filter=U
python3 scripts/broker-b/validate_handoff.py
```

O último comando valida os arquivos do handoff, não o Broker importado. Depois da leitura do AGENTS original e com Node `24.19.0`, execute as verificações de baseline apropriadas. Instalação de dependências não autoriza scripts que atuem em produção. Não use `ci:verify` sem inspeção: o agregador contém restore-drill fora deste escopo.

Antes do commit, confirme que o diff contra o SHA Broker preserva a implementação original: mudanças permitidas nesta fase são o pacote Broker-B, links de governança e resolução editorial documentada. Mudanças de runtime ficam em commits seguintes com seus testes. Verifique também que nenhum segredo ou arquivo de sessão entrou no staging.

Conclua o merge com mensagem que identifique a base e o propósito. A operação produz dois pais e mantém o histórico; não é uma cópia sem origem. Registre o SHA resultante em um arquivo de evidência de implementação, sem modificar os pins históricos desta revisão.

Antes de publicar a branch importada, revise os workflows herdados e os nomes de registry/ambiente. Eles devem apontar para o novo projeto quando aplicável, sem acionar publicação ou deploy nos destinos antigos.

## 4. JRConversa e fontes WAHA

JRConversa continua em seu próprio repositório; não copie Rails/Sidekiq para dentro do Broker. Faça checkout do pin auditado em ambiente separado quando executar testes de integração e correções coordenadas.

WAHA/GOWS podem ser mantidos em forks ou worktrees de fontes fixadas para o build JRC. Registre os commits e patches no manifesto de release. A localização das fontes e o processo de build devem ser reproduzíveis; não editar código dentro de container em execução. Veja [IMAGENS.md](IMAGENS.md).

## Critério de conclusão

G0 concluído exige história e código completos, regras preservadas, nenhum conflito, fonte fixada, diff revisado e verificações documentadas. Não implica adapter WAHA implementado nem servidor implantado.

O procedimento editorial foi ensaiado em repositório temporário, com 2.405 entradas da base e zero diferenças de runtime; veja [bootstrap-rehearsal.json](evidence/bootstrap-rehearsal.json). A fixture local era rasa e o ensaio precisou de `--update-shallow`. Isso prova a preservação da árvore e do parent fixado no merge em aberto, **não** o download de todo o histórico remoto. O merge definitivo e seus testes pertencem ao desenvolvimento.
