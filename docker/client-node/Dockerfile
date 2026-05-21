FROM ghcr.io/fatedier/frpc:v0.65.0 AS frpc-bin

FROM python:3.11-slim

WORKDIR /app

COPY --from=frpc-bin /usr/bin/frpc /usr/local/bin/frpc

COPY agent/requirements.txt /app/agent/requirements.txt
RUN pip install --no-cache-dir -r /app/agent/requirements.txt

COPY agent/agent.py /app/agent/agent.py
COPY docker/client-node/service.py /app/service.py
COPY docker/client-node/start.sh /app/start.sh

RUN chmod +x /app/start.sh

CMD ["/app/start.sh"]
