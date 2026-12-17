# Runbook: PostgreSQL Primary Failover

## Symptoms
- `/api/v1/health/ready` returns `503` (`database: error`).
- HAProxy stats (`:7000`) shows `postgres_primary` backend down.

## Diagnosis
1. Check Patroni cluster state:
   ```bash
   docker exec promarket-pg-2 patronictl -c /etc/patroni/patroni.yml list
   ```
2. Check etcd health:
   ```bash
   docker exec promarket-etcd etcdctl endpoint health
   ```

## Recovery
- Patroni automatically elects a new primary within ~10–15s (`ttl: 15`, `loop_wait: 5`).
- Verify HAProxy port `5000` routes to the new primary:
  ```bash
  psql postgresql://promarket:promarket@127.0.0.1:5000/promarket_py -c "SELECT pg_is_in_recovery();"
  ```
- Rejoin the failed node as a standby (`pg_rewind` runs automatically if `use_pg_rewind: true`).
