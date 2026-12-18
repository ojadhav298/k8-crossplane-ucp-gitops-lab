# k8-crossplane-ucp-gitops-lab
# k8-crossplane-ucp-gitops-lab

GitOps-driven Kubernetes, Crossplane, and local AWS emulation lab designed to test declarative control-plane wiring, policy admission, secret syncing, and event-to-SQL reconciliation without hiding failure boundaries.

## Architecture Overview

```text
Git (main / PRs)
  │
  ├── ArgoCD (App-of-Apps / Applications, drift & health visibility)
  ├── Kyverno (admission & policy guardrails)
  ├── External Secrets Operator (ClusterSecretStore / ExternalSecret)
  ├── Crossplane (control-plane composition & UCP experiments)
  └── labs/floci-aws-lab/ (Kustomize SSOT)
        ├── Floci (http://localhost:4566, /_floci/ui) ── SNS ─▶ SQS ─▶ CronJob reconciler
        │                                                               │
        │                                                               ├── DynamoDB (floci-ledger-audit)
        │                                                               └── PostgreSQL StatefulSet (ledger-db:5432)
        └── S3 (platform-floci-artifacts)


        .
├── labs/
│   └── floci-aws-lab/
│       ├── kustomization.yaml
│       ├── namespace.yaml
│       ├── floci-service.yaml
│       ├── runtime-endpoints-configmap.yaml
│       ├── eso-floci.yaml
│       ├── postgres-backend.yaml
│       ├── postgres-init-configmap.yaml
│       └── reconciler-cronjob.yaml
└── README.md


┌──────────────────────────────────────────┐
                    │   Layer 4: Portal & Self-Service UX      │
                    │   (Backstage / Port / CLI templates)     │
                    └────────────────────┬─────────────────────┘
                                         │ submits typed spec
                                         ▼
                    ┌──────────────────────────────────────────┐
                    │   Layer 3: Contract & PR Broker          │
                    │   (Schema validation, quotas, drift      │
                    │    checks -> opens PR to Git main)       │
                    └────────────────────┬─────────────────────┘
                                         │ merges SSOT
          ┌──────────────────────────────┴──────────────────────────────┐
          ▼                                                             ▼
┌─────────────────────────────────┐           ┌─────────────────────────────────┐
│ Layer 2: Policy & Identity Gate │           │ Layer 1: Existing Lab Fabric    │
│ (Kyverno, ESO, EndpointSlice,   │           │ (ArgoCD, Crossplane, ledger-db, │
│  immutable image digests)       │           │  Floci SNS/SQS/S3/DDB)        │
└─────────────────────────────────┘           └─────────────────────────────────┘