# Meridian Core Platform — Detailed Execution Checklist

> **Context:** Fictional FinTech / Core Ledger & Settlement reference (*Meridian*). All credentials, endpoints, and `labs/floci-aws-lab/` manifests are strictly non-production.

Use this checklist to track implementation across **Repository & Docs**, **Core Lab & Dual-Write**, **CRD & AWS Integration**, **Polyglot gRPC Services**, **Dual-Mode Terraform**, **Secure CI/CD & GitOps**, and **System Design Readiness**.

---

## 1. Repository, Docs & Public Fork Hygiene

- [ ] Commit root `README.md` with **Meridian Core Platform** framing
  - [ ] Add non-production / fictional reference disclaimer
  - [ ] Include end-to-end architecture ASCII diagram and UI overview (ArgoCD + Floci `/_floci/ui`)
  - [ ] Document quickstart commands (`kubectl kustomize`, rollout check, reconciler job, drift audit)
- [ ] Publish `docs/polyglot-grpc-architecture.md` and `docs/PLATFORM_REFERENCE.md`
  - [ ] Map toolset responsibilities (ArgoCD, Crossplane, Kyverno, ESO, Floci, PostgreSQL, Terraform)
  - [ ] Document the 4-lab contributor practice track
- [ ] Sanitize repository for public contributors
  - [ ] Remove hardcoded local paths, personal bridge IPs, or upstream-only `repoURL` assumptions
  - [ ] Verify `.gitignore` excludes `.tfstate`, credentials, local kubeconfigs, and stray build artifacts
  - [ ] Add `CODEOWNERS` for `infra/terraform/`, `deploy/overlays/prod/`, and `proto/`

---

## 2. Core Lab & Dual-Write Reconciliation (`labs/floci-aws-lab`)

- [ ] Keep `postgres-init-configmap.yaml` declarative and wired into `kustomization.yaml`
  - [ ] Verify `ledger_events` schema creation survives `pgdata` PVC resets
  - [ ] Confirm `ledger-db-0` passes `pg_isready` and readiness/liveness probes
- [ ] Harden `floci-ledger-reconciler` dual-write semantics
  - [ ] Use a PostgreSQL-capable runtime image for real SQL writes alongside DynamoDB (`floci-ledger-audit`)
  - [ ] Enforce idempotency keys on both sinks (no reliance on distributed 2PC)
  - [ ] Delete SQS receipts only after required sinks succeed; route poison messages to DLQ
- [ ] Audit ArgoCD ownership, drift & endpoint hygiene
  - [ ] Check for resource overlap between `labs/floci-aws-lab` and app/endpoint manifests
  - [ ] Keep parked or `Degraded` WIP apps explicitly documented instead of masking with broad sync skips
  - [ ] Plan migration from legacy `v1` `Endpoints` to `discovery.k8s.io/v1` `EndpointSlice` (especially for Kubernetes 1.33+)

---

## 3. CRD & External AWS Integration

- [ ] Adopt Crossplane v2 namespaced XRD: `LedgerStack` (`platform.meridian.io/v1alpha1`)
  - [ ] Author backing `Composition` in `Pipeline` mode with explicit `CompositionRevision` pinning
  - [ ] Avoid exposing raw ACK CRDs directly to application teams
- [ ] Enforce Kyverno admission & lifecycle guardrails
  - [ ] Reject `LedgerStack` manifests where `spec.environment == "prod"` and `spec.deletionPolicy != "Retain"`
  - [ ] Require owner/cost-center labels, allowed regions, and `dlqEnabled: true` in `prod`
- [ ] Pair with External Secrets Operator & cloud identity
  - [ ] Sync AWS Secrets Manager / KMS-backed values into Kubernetes `Secret`s via `ExternalSecret`
  - [ ] Use EKS Pod Identity (IRSA fallback where required) for controllers and runtime pods—no static keys
  - [ ] Order ArgoCD sync waves: `LedgerStack` (Ready) → `ExternalSecret` (SecretSynced) → workloads

---

## 4. Polyglot gRPC Microservices (Lean v1 Scope: 4 Services + Reconciler)

- [ ] Define shared Protobuf contracts under `proto/ledger/v1/`
  - [ ] Enforce `buf lint` and breaking-change checks before stub generation
  - [ ] Include `idempotency_key` on mutations and propagate correlation/trace metadata
- [ ] Implement the 4 core services + reconciler
  - [ ] `web-ui` (Frontend): HTTP/JSON or gRPC-Web to `edge-gateway` only (no browser gRPC stubs)
  - [ ] `edge-gateway` (Go): Auth, correlation IDs, deadlines, and gRPC client fan-out
  - [ ] `ledger-core` (Go): gRPC server owning PostgreSQL (`ledger-db`) transactions and idempotency
  - [ ] `risk-scorer` (Python): gRPC server + SQS consumer writing audit records to DynamoDB (`floci-ledger-audit`)
  - [ ] `floci-ledger-reconciler` (CronJob): Async reconciliation & drift verification
- [ ] Wire Kubernetes gRPC & `kind` resource hygiene
  - [ ] Set `appProtocol: grpc` on Services and enable `grpc.health.v1.Health` probes
  - [ ] Keep local `kind` replica counts at `1` with explicit CPU/memory requests and limits

---

## 5. Dual-Mode Terraform & Environment Parity

- [ ] Structure `infra/terraform/` for local-to-AWS parity
  - [ ] `envs/lab-floci/`: Override AWS service endpoints to `http://localhost:4566` with dummy local credentials
  - [ ] `envs/aws-dev/` (and `aws-prod`): Remote S3 state with native locking + GitHub Actions OIDC role assumption
- [ ] Define clear ownership boundaries
  - [ ] Terraform: Account/VPC/IAM/EKS/RDS baselines
  - [ ] Crossplane / ArgoCD: App-level claims, secret syncing, and workload rollouts

---

## 6. Secure CI/CD & GitOps Delivery vs. Deployment

- [ ] Identity & runner hardening
  - [ ] Use OIDC (`id-token: write`) with IAM trust policies scoped to repo, branch, and environment
  - [ ] Set workflow default `permissions: {}` and grant least-privilege job scopes
  - [ ] Pin third-party GitHub Actions to full commit SHAs and isolate untrusted fork PRs
- [ ] Shift-left & supply-chain gates
  - [ ] Run `buf lint`, Go/Python unit tests, secret scanning (`gitleaks`/TruffleHog), and SQL migration lints
  - [ ] Run `terraform fmt -check`, `terraform validate`, IaC policy checks, and PR `terraform plan` comments
  - [ ] Build immutable `sha256` images, generate SBOMs, scan CVEs, and attach provenance/Cosign signatures
- [ ] Separate Continuous Deployment from Continuous Delivery
  - [ ] Continuous Deployment (`dev`/`sandbox`): Auto-advance from verified digests; keep ArgoCD Image Updater patched (e.g., past CVE-2026-6388) with tight RBAC and Git write-back
  - [ ] Continuous Delivery (`uat`/`prod` & `terraform apply`): GitHub Environment approvals, `CODEOWNERS`, non-canceling concurrency locks, and Kyverno signature/digest admission checks
  - [ ] Add observability SLOs: queue age, DLQ depth, dual-write mismatch count, PDBs, and Argo Rollouts gates

---

## 7. System Design & Interview Readiness

- [ ] Dual-write vs. 2PC: Explain why idempotent sinks + SQS DLQs beat distributed transactions across SQL and DynamoDB
- [ ] Control-plane vs. data-plane: Articulate why `LedgerStack` (Crossplane v2) wraps AWS APIs and why Git PRs beat live mutating operators
- [ ] Failure & skew triage: Walk through Floci bridge-IP restarts, `EndpointSlice` migration, parked `Degraded` apps, and Floci-to-EKS parity gaps