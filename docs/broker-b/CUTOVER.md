# Migração de clientes e retorno

Esta revisão não executa migração de dados, sessões ou contas. O procedimento abaixo define o que o Codex e a operação precisam implementar/provar.

## 1. Piloto sem conflito com o ambiente atual

Criar account JRConversa dedicada, organização Broker-B, usuários/grants de teste e número autorizado para homologação. Banco, Redis, sessão e mídia são próprios. Confirmar tudo com o inventário. Não usar o volume ou banco da Evolution como sessão GOWS.

O piloto deve percorrer painel, onboarding, QR, entrada, saída humana, anexos, ACKs, grupos, histórico, automação e reinício. A imagem stock ajuda a conferir API; só o conjunto com os gates de custódia passa para clientes.

## 2. Unidade de migração

No JR atual, a origem de Broker é única por account. Há bloqueios no modelo, índice, configuração, binding de inbox e Flow. Assim:

- **Conta dedicada nova:** segue o modelo existente.
- **Migrar account existente:** requer operação coordenada de todos os vínculos afetados.
- **A/B na mesma account:** requer evolução multi-Broker do JR, não incluída como capacidade já disponível.

Não apagar vínculos, recibos ou conversas para contornar esses bloqueios. Preservar identidade/histórico e os mecanismos de retenção.

## 3. Plano de corte a implementar

1. Inventariar account, org, inboxes, canais, instâncias, número autorizado, provider IDs, revisions, credenciais, grants, Flow, campanhas, histórico, objetos e obrigações pendentes.
2. Definir quem é dono do transporte/automação em cada fase e qual geração é válida. Registrar a operação de migração de forma durável.
3. Construir/importar dados de negócio autorizados para B preservando IDs ou um mapeamento explícito, sem transferir segredos por Git. Não importar a base inteira cegamente para acelerar o trabalho.
4. Preparar o novo pareamento GOWS e confirmar identidade em ambiente controlado. Não assumir compatibilidade de credenciais/sessão Evolution.
5. Pausar admissão/execução de novas saídas no escopo de corte, registrar watermark, drenar trabalhos comprovadamente seguros e separar UNKNOWN para conciliação. Manter custódia das entradas enquanto houver obrigação; não desligar o receiver para simplesmente zerar fila.
6. Conferir equivalência de histórico, anexos e receipts necessários. Tratar duplicatas entre engines por identidade WhatsApp real e mapeamento de origem; nunca por conteúdo igual. O namespace de geração protege sessões recriadas, mas a migração precisa de regra específica para observações do mesmo original nos dois motores.
7. Transferir ownership/fencing, alterar configuração/control/callback/Flow/revisions no JR de forma coordenada, validar os dois sentidos e impedir o proprietário antigo de enviar.
8. Liberar pequeno lote de operações do novo owner e confirmar evidência ponta a ponta. Crescer somente com métricas e ausência de efeito cruzado.
9. Manter registros antigos como histórico/auditoria; desativar executores antigos apenas após confirmar o novo ownership e suas obrigações.

## 4. Retorno seguro

O retorno deve identificar a fase em que falhou. Se nenhum envio/entrada nova ocorreu em B, o procedimento é mais simples. Se B já recebeu mensagens, preservou arquivos ou enviou, conservar journal/ledger/recibos antes de qualquer retorno de transporte.

Não reiniciar A e B como escritores simultâneos. Não repetir UNKNOWN nem presumir que falta no store implica não enviado. Não executar binário antigo contra schema/linhas WAHA_GOWS sem testar compatibilidade. Voltar a imagem não desfaz bindings JR, migrações ou fatos WhatsApp.

O plano de release deve definir a preservação/restauração de dados com o procedimento operacional autorizado da JRC. Nesta preparação não foram feitos backup, dump, restore ou comandos agregados que os executem.

## 5. Saída do piloto

Registro de commit/digests/runtime; gates CI coordenados; matriz de testes preenchida; identidade e account/inbox corretas; evidência de mídias/status/grupos; taxa e janela do benchmark; quotas e alertas por tenant; operação de migração e retorno ensaiadas em dados descartáveis. Depois disso, a tarefa de release define quais clientes entram e em qual sequência.
