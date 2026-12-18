terraform {
  required_version = ">= 1.6.0"
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}

provider "aws" {
  region                      = "us-east-1"
  access_key                  = "floci"
  secret_key                  = "floci"
  skip_credentials_validation = true
  skip_metadata_api_check     = true
  skip_requesting_account_id  = true
  s3_use_path_style           = true

  endpoints {
    s3             = "http://localhost:4566"
    secretsmanager = "http://localhost:4566"
    sqs            = "http://localhost:4566"
    sns            = "http://localhost:4566"
    dynamodb       = "http://localhost:4566"
    kms            = "http://localhost:4566"
    iam            = "http://localhost:4566"
    sts            = "http://localhost:4566"
  }
}

resource "aws_kms_key" "ledger_key" {
  description             = "Local Floci KMS key for checkout-ledger-service"
  deletion_window_in_days = 7
}

resource "aws_s3_bucket" "ledger_artifacts" {
  bucket = "checkout-ledger-artifacts-local"
}

resource "aws_dynamodb_table" "ledger_idempotency" {
  name         = "checkout-ledger-idempotency-local"
  billing_mode = "PAY_PER_REQUEST"
  hash_key     = "idempotency_key"

  attribute {
    name = "idempotency_key"
    type = "S"
  }
}

resource "aws_sns_topic" "ledger_events_topic" {
  name = "checkout-ledger-events-topic-local"
}

resource "aws_sqs_queue" "ledger_events" {
  name = "checkout-ledger-events-local"
}

resource "aws_secretsmanager_secret" "db_url" {
  name = "/platform/prod/checkout-ledger/database-url"
}

resource "aws_secretsmanager_secret_version" "db_url_val" {
  secret_id     = aws_secretsmanager_secret.db_url.id
  secret_string = "postgresql://ledger:localdev@postgres.internal:5432/ledger"
}

output "floci_endpoint_for_kind" {
  value = "http://host.docker.internal:4566"
}
output "kms_key_id" {
  value = aws_kms_key.ledger_key.key_id
}
output "dynamodb_table" {
  value = aws_dynamodb_table.ledger_idempotency.name
}
output "sns_topic_arn" {
  value = aws_sns_topic.ledger_events_topic.arn
}
output "s3_bucket" {
  value = aws_s3_bucket.ledger_artifacts.bucket
}
output "sqs_queue_url" {
  value = aws_sqs_queue.ledger_events.url
}
