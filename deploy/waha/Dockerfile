# Wrapper de piloto STOCK. Não inclui o futuro journal JRC/GOWS.
ARG WAHA_BASE_IMAGE=devlikeapro/waha:gows-2026.11.1@sha256:21fe3a3be3f500764ab7705609ad045e147845726423e896a90f7ba4ca179b76
FROM ${WAHA_BASE_IMAGE}
LABEL org.opencontainers.image.title="Broker-B WAHA GOWS pilot"
LABEL org.opencontainers.image.source="https://github.com/weltonJRC/BROKER-B-"
LABEL io.jrc.engine.upstream="2026.11.1"
LABEL io.jrc.engine.durable-origin="not-implemented"
ENV WHATSAPP_DEFAULT_ENGINE=GOWS
