FROM python:3.12-slim

WORKDIR /app

RUN apt-get update \
    && apt-get install -y --no-install-recommends ca-certificates tini \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

COPY agent.py decision.py exchange.py portfolio.py ./

# Persist the paper-portfolio JSON in a volume-friendly location.
ENV PORTFOLIO_PATH=/data/portfolio.json
RUN mkdir -p /data \
    && groupadd --system trader \
    && useradd  --system --gid trader --home-dir /app trader \
    && chown -R trader:trader /app /data
USER trader

VOLUME ["/data"]

ENTRYPOINT ["/usr/bin/tini", "--"]
CMD ["python", "-u", "agent.py"]
