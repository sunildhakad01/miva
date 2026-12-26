# MIVA public text demo: gateway + mock appointment backend + PostgreSQL in one container.
# Synthetic data only. Not MediVault, not for real patients. Text mode only (no speech models).
FROM ubuntu:24.04

ENV DEBIAN_FRONTEND=noninteractive
RUN apt-get update \
 && apt-get install -y --no-install-recommends python3.12 python3.12-venv python3-pip postgresql-16 ca-certificates \
 && rm -rf /var/lib/apt/lists/* \
 && pip install --no-cache-dir --break-system-packages uv==0.11.32

RUN useradd --create-home --uid 10001 miva
WORKDIR /app

COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project --compile-bytecode --python /usr/bin/python3.12 && chown -R miva /app

COPY --chown=miva packages packages
COPY --chown=miva integrations integrations
COPY --chown=miva services services
COPY --chown=miva verticals verticals
COPY --chown=miva apps apps
COPY --chown=miva infrastructure/demo/start.sh /app/start.sh

RUN /app/.venv/bin/python -m compileall -q packages integrations services verticals

USER miva
ENV MIVA_ENV=demo \
    PYTHONUNBUFFERED=1 \
    PORT=8000 \
    PATH="/app/.venv/bin:$PATH" \
    PYTHONPATH=/app/packages/common:/app/verticals/healthcare/mock_backend:/app/integrations/medivault:/app/integrations/telephony:/app/services/orchestrator:/app/services/gateway

EXPOSE 8000
CMD ["/app/start.sh"]
