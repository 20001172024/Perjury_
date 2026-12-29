FROM debian:bookworm-slim
RUN apt-get update \
 && apt-get install -y --no-install-recommends python3-minimal libpython3-stdlib tcpdump iptables \
 && rm -rf /var/lib/apt/lists/*
COPY agent.py warden.py /app/
CMD ["python3", "-u", "/app/agent.py"]
