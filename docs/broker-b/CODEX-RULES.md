# Broker-B — instruções para o Codex

## Objetivo autorizado

Preparar e implementar, por incrementos, a base completa do Broker JRC com WAHA/GOWS, integração com JRC Conversas e isolamento para vários clientes. O material inicial é especificação; não afirmar que o adaptador já existe.

## Leitura obrigatória

1. `README.md`, `INIT.md`, `config/sources.lock.json`.
2. `docs/broker-b/CODEX.md`, `BOOTSTRAP.md`, `VERIFICACAO.md`.
3. `docs/broker-b/architecture/system-overview.md`, `docs/broker-b/architecture/data-model.md` e ADR 0001.
4. Plano em `docs/superpowers/plans/2026-12-02-broker-b-waha-gows.md`.
5. Depois de importar a base, preservar e ler integralmente o `AGENTS.md` original, README, ROADMAP, TASKS e regras específicas. Estas instruções complementam as anteriores.

## Invariantes

- Preservar as funcionalidades existentes e seus testes; substituição de motor não autoriza reescrever SaaS, remover Meta, Flow, Typebot, parceiros, histórico ou grupos.
- Separar família QR, motor WAHA_GOWS e tipo legado BAILEYS; não mascarar GOWS como Baileys.
- Isolar por organization_id, instance_id, geração, conta/inbox e credencial. O nome da sessão nunca é autorização suficiente.
- Persistir antes de reconhecer custódia. Nunca converter resultado incerto em falha reenviável sem conciliação.
- Nunca reutilizar bancos, volumes, credenciais ou sessões produtivos para testes.
- Manter o JRC Conversas como interface de atendimento e o Broker como único caminho de transporte desta integração.
- Não habilitar automaticamente todos os recursos WAHA. Cada capacidade precisa de contrato, permissão, semântica e teste no GOWS e, quando aplicável, no JRConversa.
- Não prometer exactly-once no WhatsApp, capacidade por quantidade de sessões ou imunidade a bloqueios sem evidência.
- Segredos, tokens, QR Codes, pairing codes, estado WhatsApp, conteúdo e identificadores reais de clientes são proibidos em commits, fixtures e logs.
- Preservar licenças e atribuições de todos os componentes.

## Trabalho e validação

- Implementação em branch isolada. Usar TDD para alterações funcionais conforme a base.
- Na fase de handoff: `python3 scripts/broker-b/validate_handoff.py` e validação Compose com variáveis sintéticas.
- Após importar a base: Node `24.19.0`, `npm ci`, `npm run typecheck` e suítes adequadas antes de commit, conforme AGENTS original e exclusões de recovery do workflow `images.yml`. Não chamar `npm test` irrestrito sem conferir seu escopo.
- Testes PostgreSQL/Redis precisam de instâncias descartáveis e variáveis de teste. Testes pulados não são testes aprovados.
- Não executar `ci:verify` cegamente: ele inclui operações de restore-drill fora deste escopo.
- Build, CI, publicação, implantação, pareamento e aceite físico devem ter evidências separadas.
- Não fazer deploy produtivo, alterar credenciais ou enviar mensagens reais sem tarefa de liberação correspondente. A preparação deste repositório não inicia produção.
- Verificar diff e links, preservar mudanças concorrentes e usar staging por arquivo.
