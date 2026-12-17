# PostgreSQL 16 + Patroni image for 3-node streaming replication & automatic failover.
# Connects to: docker/patroni/patroni.yml and docker-compose.pg-ha.yml

FROM postgres:16

RUN apt-get update && apt-get install -y --no-install-recommends \
    python3 \
    python3-pip \
    python3-psycopg2 \
    curl \
    jq \
    && pip3 install --no-cache-dir --break-system-packages "patroni[etcd3]>=3.3,<4" \
    && apt-get clean \
    && rm -rf /var/lib/apt/lists/*

COPY patroni.yml /etc/patroni/patroni.yml
RUN mkdir -p /var/lib/postgresql/patroni && chown -R postgres:postgres /var/lib/postgresql /etc/patroni

USER postgres
EXPOSE 5432 8008
ENTRYPOINT ["patroni", "/etc/patroni/patroni.yml"]
