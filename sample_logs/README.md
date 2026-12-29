# TraceLens AI Sample Log Scenarios

These three reproducible synthetic datasets are automatically seeded on first startup and can also be uploaded manually through the **Log Explorer**:

1. **`01_database_connection_failure.log`** (pipe-delimited `.log` with multi-line exception trace and 1 intentional malformed line)
   - Services: `order-service`, `inventory-service`, `billing-service`, `api-gateway`, `ops-monitor`
   - Failure pattern: PostgreSQL connection pool exhaustion and idle-in-transaction leak

2. **`02_auth_failure_spike.json`** (structured JSON array)
   - Services: `auth-service`, `api-gateway`
   - Failure pattern: Brute-force credential spike + stale JWT signing key signature mismatches

3. **`03_api_timeout_degradation.csv`** (structured CSV)
   - Services: `api-gateway`, `payment-service`
   - Failure pattern: Downstream payment timeout cascade, retries, circuit breaker open, and 504 SLA breach
