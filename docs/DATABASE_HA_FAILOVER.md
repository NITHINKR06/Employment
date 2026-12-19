# Database High Availability & Automatic Failover

ProMarket runs a **3-node PostgreSQL 16 cluster** managed by **Patroni** and **etcd**, fronted by **HAProxy** for automatic read-write primary and read-only replica routing.

## Cluster Topology

```mermaid
flowchart LR
    App["FastAPI Instances"] -->|"RW :5000"| HAP["HAProxy (:7000 stats & /metrics)"]
    App -->|"RO :5001"| HAP
    HAP -->|"GET /primary -> 200"| PG3["pg-node-3 (Leader)"]
    HAP -->|"GET /replica -> 200"| PG1["pg-node-1 (Streaming Replica)"]
    HAP -->|"GET /replica -> 200"| PG2["pg-node-2 (Streaming Replica)"]
    PG3 <-->|"WAL Streaming"| PG1
    PG3 <-->|"WAL Streaming"| PG2
    PG1 & PG2 & PG3 <-->|"TTL 20s Lease"| Etcd["etcd (:2379)"]
```

- **Port `5000` (`postgres_primary`):** Routes writes exclusively to the Patroni node returning `200 OK` on `GET /primary`.
- **Port `5001` (`postgres_replicas`):** Balances read-only queries (`leastconn`) across standbys returning `200 OK` on `GET /replica`.
- **Port `7000` (`stats`):** Serves the HAProxy HTML dashboard at `/` and Prometheus metrics at `/metrics`.

## Observed Live Failover Result

![HAProxy Stats — Patroni Primary & Replicas](images/haproxy-stats.png)

| Measurement | Observed Result (`./scripts/test_failover.sh`) |
|---|---|
| **Pre-failover Primary** | `promarket-pg-1` |
| **Streaming Replicas** | `pg-node-2` & `pg-node-3` (`streaming`, `0 MB` lag) |
| **Fault Injected** | `docker kill promarket-pg-1` |
| **New Primary Elected** | `promarket-pg-3` |
| **RTO (Recovery Time Objective)** | **29.5s** |
| **RPO (Recovery Point Objective)** | **0 lost** out of 20 pre-failover committed probe rows |
| **Post-failover Write/Read** | **PASS** |

## How to Reproduce Manually

### Step 1: Start the PostgreSQL HA Stack
```bash
docker compose -f docker-compose.pg-ha.yml up -d
```

### Step 2: Confirm Leader & Streaming Replicas
```bash
docker exec promarket-pg-1 patronictl -c /etc/patroni/patroni.yml list
```
Wait until one node shows `Leader | running` and both standbys show `Replica | streaming` with `0` MB lag.

### Step 3: Run the Controlled Failover Test
```bash
./scripts/test_failover.sh
```
This script verifies a streaming replica is ready, writes 10 probe rows, kills the active primary container (`docker kill`), polls until a standby promotes and accepts writes, and reports exact RTO and RPO.

### Step 4: Inspect HAProxy Stats UI
Open [http://localhost:7000](http://localhost:7000) in your browser to see `postgres_primary` (1/1 active) and `postgres_replicas` (2/2 active), or check [http://localhost:7000/metrics](http://localhost:7000/metrics) for Prometheus metrics.

### Step 5: Restore the Killed Node
```bash
docker compose -f docker-compose.pg-ha.yml start pg-node-1 pg-node-2 pg-node-3
```
Patroni automatically rejoins the recovered container as a streaming replica.
