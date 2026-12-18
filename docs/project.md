# Meridian Core Platform: GitOps, Crossplane & Ledger Control Plane

> **Reference Context:** *Meridian* is a fictional FinTech / Core Ledger & Settlement reference organization used for hands-on platform engineering practice. All credentials, endpoints, and lab manifests in this repository are strictly non-production.

A declarative, GitOps-driven platform engineering reference built around **ArgoCD**, **Crossplane**, **Kyverno**, **External Secrets Operator (ESO)**, **PostgreSQL (`ledger-db`)**, and **Floci** local AWS emulation—extended with polyglot gRPC microservices, dual-mode Terraform, and separate Continuous Deployment / Continuous Delivery boundaries.

---

## Domain & End Goal

This repository models the control plane underneath a **financial ledger reconciliation and settlement** workload. Rather than stopping at a single "hello world" cluster, it is structured to let engineers practice:

1. **GitOps Single Source of Truth (SSOT):** Every cluster add-on, lab overlay, database schema/stateful manifest, and promotion lives in Git (`main`) via pull requests.
2. **Contracted Control Planes & Guardrails:** ArgoCD reconciles desired state, Kyverno enforces admission hygiene, ESO synchronizes secrets, and Crossplane models infrastructure claims.
3. **Realistic Data & Failure Semantics:** SNS/SQS event fan-out, DynamoDB audit records (`floci-ledger-audit`), PostgreSQL persistence (`ledger-db` / `ledger_events`), and idempotent dual-write reconciliation.
4. **Dual-Mode CI/CD:** Fast automated CI + `dev` Continuous Deployment paired with gated `uat`/`prod` Continuous Delivery and Terraform rollouts.
5. **Local-to-Cloud Parity:** Fast iteration on `kind` + Floci locally, with clean seams to graduate to AWS EKS, OIDC/Pod Identity, KMS, and managed RDS.

---

## End-to-End Architecture

```text
[Engineer / Scaffolder / PR]
        │
        ▼ (proto, Terraform, Kustomize, or lab SSOT changes)
[GitHub: main (SSOT)]
   ├── CI Pipeline ──▶ buf lint, unit tests, Kyverno/kustomize checks, <git-sha> images, tf plan
   ├── CD (Auto)   ──▶ dev/sandbox overlays (digest / Image Updater write-back)
   └── CD (Gated)  ──▶ uat/prod promotion PRs & Terraform apply (OIDC -> AWS / Floci lab)
        │
        ▼ (Pull & Reconcile)
[ArgoCD Control Plane] ──▶ Sync waves, drift detection, health gates, diff/rollback UI
        │
        ├── Policy & Secrets: Kyverno admission + ESO (ClusterSecretStore / ExternalSecret)
        ├── Control Plane:    Crossplane / UCP claims (lab: Floci @ :4566 | prod: AWS APIs)
        │
        ▼ (Runtime: kind -> EKS)
[web-ui] ──HTTP/JSON──▶ [edge-gateway (Go)]
                             ├── gRPC (h2c, proto/ledger/v1) ──▶ [ledger-core (Go)] ──▶ PostgreSQL (ledger-db:5432)
                             └── gRPC / SQS ──▶ [risk-scorer (Python)]
                                                     ├── DynamoDB (floci-ledger-audit)
                                                     ├── S3 (platform-floci-artifacts)
                                                     └── Reconciler CronJob (idempotent dual-write)








                                                     .
├── docs/
│   ├── polyglot-grpc-architecture.md   # gRPC contracts, dual-mode Terraform & CI/CD guide
│   └── PLATFORM_REFERENCE.md           # Full reference & 4-lab contributor track
├── labs/
│   └── floci-aws-lab/                  # Kustomize SSOT for Floci + ledger-db + reconciler
│       ├── kustomization.yaml
│       ├── namespace.yaml
│       ├── floci-service.yaml
│       ├── runtime-endpoints-configmap.yaml
│       ├── eso-floci.yaml
│       ├── postgres-backend.yaml
│       ├── postgres-init-configmap.yaml
│       └── reconciler-cronjob.yaml
├── proto/ledger/v1/                    # Shared Protobuf definitions (planned/lab)
├── services/                           # Polyglot gRPC services (planned/lab)
│   ├── edge-gateway/                   # Go
│   ├── ledger-core/                    # Go
│   ├── risk-scorer/                    # Python
│   └── web-ui/                         # Frontend
├── infra/terraform/
│   ├── envs/lab-floci/                 # Endpoints pointed at http://localhost:4566
│   └── envs/aws-dev/                   # Real AWS + GitHub Actions OIDC
└── README.md