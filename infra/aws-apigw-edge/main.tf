terraform {
  required_version = ">= 1.6.0"
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}

variable "name_prefix" {
  type    = string
  default = "meridian-edge"
}

variable "integration_uri" {
  type        = string
  description = "HTTPS ALB/NLB listener ARN or VPC Link target URI for edge-gateway:8081"
}

variable "vpc_link_id" {
  type        = string
  description = "API Gateway v2 VPC Link ID"
}

variable "throttling_burst_limit" {
  type    = number
  default = 200
}

variable "throttling_rate_limit" {
  type    = number
  default = 100
}

resource "aws_apigatewayv2_api" "edge" {
  name          = "${var.name_prefix}-http-api"
  protocol_type = "HTTP"
}

resource "aws_apigatewayv2_integration" "edge_gateway" {
  api_id                 = aws_apigatewayv2_api.edge.id
  integration_type       = "HTTP_PROXY"
  integration_method     = "ANY"
  integration_uri        = var.integration_uri
  connection_type        = "VPC_LINK"
  connection_id          = var.vpc_link_id
  payload_format_version = "1.0"
}

resource "aws_apigatewayv2_route" "entries" {
  api_id    = aws_apigatewayv2_api.edge.id
  route_key = "POST /v1/entries"
  target    = "integrations/${aws_apigatewayv2_integration.edge_gateway.id}"
}

resource "aws_apigatewayv2_stage" "default" {
  api_id      = aws_apigatewayv2_api.edge.id
  name        = "$default"
  auto_deploy = true

  default_route_settings {
    throttling_burst_limit = var.throttling_burst_limit
    throttling_rate_limit  = var.throttling_rate_limit
  }
}

output "api_endpoint" {
  value = aws_apigatewayv2_api.edge.api_endpoint
}
