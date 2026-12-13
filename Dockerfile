FROM debian:trixie-slim

ENV DEBIAN_FRONTEND=noninteractive

RUN apt-get update && apt-get install -y --no-install-recommends \
    ca-certificates \
    python3 \
    libatomic1 \
    libpipewire-0.3-0 \
    libpulse0 \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

COPY updater.py /app/updater.py

RUN chmod 755 /app/updater.py

ENTRYPOINT ["python3", "/app/updater.py"]
