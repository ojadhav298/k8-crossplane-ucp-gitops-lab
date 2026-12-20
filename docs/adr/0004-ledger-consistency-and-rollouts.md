# ADR 0004: Ledger Consistency Boundaries & Canary Rollouts

- **Status:** Proposed (feat/edge-gateway-canary)
- **Write posture:** Fail closed on ledger-core unavailability; expose explicit PENDING vs POSTED states rather than silent retries.
- **Dual-write & reconciler:** Keep floci-aws-lab DB/reconciler parity explicitly pending until active reconciler and Postgres workloads exist in-cluster.
- **Metric cardinality:** Track P50, P99, and 5xx rates with bounded labels (namespace, app, channel); never attach account_id or Idempotency-Key.
- **Schema safety:** Separate expand-and-contract DB migrations from Rollout promotions; keep app-floci-endpoints and app-identity-secrets-vault parked.
