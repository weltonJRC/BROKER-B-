# Regras de negócio

1. Cada operação é autorizada pelo tenant, papel, escopo e vínculo vigente; nem UUID válido nem session name concedem acesso.
2. Uma mesma intenção repetida não pode gerar nova saída; duas intenções humanas distintas com texto igual devem continuar distintas.
3. Uma falha após o POST não demonstra ausência de envio. Preservar UNKNOWN, consultar evidência e não reenviar automaticamente.
4. Histórico, replay, mensagem observada no telefone, evento de status e resposta humana têm origens diferentes; não podem ativar o mesmo fluxo indiscriminadamente.
5. Um canal possui um proprietário de transporte e um executor de automação por ciclo. Trocas exigem revisão e fencing.
6. Arquivos precisam de bytes verificáveis, MIME, tamanho, nome e hash; URL temporária sem custódia não conclui entrega.
7. Empresas suspensas, limites, quotas, consentimentos já existentes e permissões devem continuar sendo aplicados antes do efeito externo.
8. O piloto Broker-B usa account JRConversa separada. A conta atual não suporta simultaneamente duas origens sem evolução adicional do contrato.
9. Recursos sem implementação, sem suporte GOWS ou sem homologação não devem aparecer como disponíveis na interface.
10. Resultados de teste, CI, imagem, deploy e entrega física são estados independentes e auditáveis.
