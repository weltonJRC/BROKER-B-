# Tarefas — Broker-B

## Preparação desta revisão

- [x] Confirmar acesso e estado inicial do novo repositório.
- [x] Fixar as revisões atuais do Broker e JRConversa.
- [x] Auditar o acoplamento Evolution e os contratos da integração.
- [x] Verificar release, fonte, arquitetura e digests WAHA/GOWS.
- [x] Executar verificações locais descritas em VERIFICACAO.
- [x] Preparar configurações candidatas e pacote para o Codex.

## Execução no Codex

- [ ] Importar base preservando histórico, licenças, instruções e este handoff.
- [ ] Implementar WAHA_GOWS e capabilities sem regressão dos providers existentes.
- [ ] Implementar conexão, identidade, credenciais e isolamento de sessões.
- [ ] Implementar captura/normalização, origem durável e conciliação.
- [ ] Implementar mídia, grupos, histórico e mensagens observadas.
- [ ] Homologar ida e volta com JRConversa e recibos nativos.
- [ ] Fechar os gates existentes do JRConversa antes da release coordenada.
- [ ] Validar toda a composição Dokploy e suas migrações em ambiente descartável.
- [ ] Publicar imagens por commit/digest, implantar piloto e obter evidência física.
- [ ] Dimensionar vários clientes e executar migração coordenada.

O detalhamento executável está no [plano](docs/superpowers/plans/2026-12-02-broker-b-waha-gows.md).
