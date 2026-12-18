# Contrato publicado pelo k8s-infra (sem ler o state de outro repo).
data "aws_ssm_parameter" "gateway_url" {
  name = "/auto-shop/platform/gateway-url"
}

data "aws_ssm_parameter" "public_ip" {
  name = "/auto-shop/platform/public-ip"
}

data "aws_caller_identity" "current" {}

locals {
  internal_token_parameters = {
    for env in var.environments : env => "/auto-shop/os-service/${env}/internal-token"
  }
}

# A chave de hml vem da Fase 3 (state antigo lambda-auth/hml).
import {
  to = aws_kms_key.jwt["hml"]
  id = "57640c7c-fb9e-4e98-9af3-5623d06ff0e5"
}

import {
  to = aws_kms_alias.jwt["hml"]
  id = "alias/auto-shop/hml/lambda-auth/jwt-signing"
}

resource "aws_kms_key" "jwt" {
  for_each = var.environments

  description              = "Assinatura RS256 do token do cliente (${each.key})"
  customer_master_key_spec = "RSA_2048"
  key_usage                = "SIGN_VERIFY"
  deletion_window_in_days  = 7

  lifecycle {
    prevent_destroy = true
  }
}

resource "aws_kms_alias" "jwt" {
  for_each = var.environments

  name          = "alias/auto-shop/${each.key}/lambda-auth/jwt-signing"
  target_key_id = aws_kms_key.jwt[each.key].key_id
}

data "aws_iam_policy_document" "assume" {
  statement {
    actions = ["sts:AssumeRole"]

    principals {
      type        = "Service"
      identifiers = ["lambda.amazonaws.com"]
    }
  }
}

resource "aws_iam_role" "function" {
  for_each = var.environments

  name               = "${var.name}-${each.key}"
  assume_role_policy = data.aws_iam_policy_document.assume.json
}

data "aws_iam_policy_document" "function" {
  for_each = var.environments

  statement {
    sid       = "WriteLogs"
    actions   = ["logs:CreateLogStream", "logs:PutLogEvents"]
    resources = ["${aws_cloudwatch_log_group.function[each.key].arn}:*"]
  }

  statement {
    sid       = "SignTokens"
    actions   = ["kms:Sign", "kms:GetPublicKey"]
    resources = [aws_kms_key.jwt[each.key].arn]
  }

  statement {
    sid       = "OsServiceInternalToken"
    actions   = ["ssm:GetParameter"]
    resources = ["arn:aws:ssm:${var.region}:${data.aws_caller_identity.current.account_id}:parameter${local.internal_token_parameters[each.key]}"]
  }
}

resource "aws_iam_role_policy" "function" {
  for_each = var.environments

  name   = "runtime"
  role   = aws_iam_role.function[each.key].id
  policy = data.aws_iam_policy_document.function[each.key].json
}

resource "aws_cloudwatch_log_group" "function" {
  for_each = var.environments

  name              = "/aws/lambda/${var.name}-${each.key}"
  retention_in_days = 14
}

# So para criar a funcao. O codigo de verdade e publicado pela CI.
data "archive_file" "placeholder" {
  type        = "zip"
  output_path = "${path.module}/.terraform/placeholder.zip"

  source {
    filename = "lambda_auth/handler.py"
    content  = "def lambda_handler(event, context):\n    return {\"statusCode\": 503}\n"
  }
}

# Fora da VPC: dentro dela, SSM e KMS exigiriam NAT ou VPC endpoints pagos.
resource "aws_lambda_function" "this" {
  for_each = var.environments

  function_name = "${var.name}-${each.key}"
  description   = "Login do cliente por CPF (${each.key})"
  role          = aws_iam_role.function[each.key].arn
  runtime       = "python3.12"
  handler       = "lambda_auth.handler.lambda_handler"
  filename      = data.archive_file.placeholder.output_path

  # Memoria alta por causa da CPU: o API Gateway espera so 1,5 s pelo JWKS, mesmo num cold start.
  memory_size = 1024
  # Cobre o Aurora acordando; o API Gateway desiste em 30 s.
  timeout = 29

  environment {
    variables = {
      OS_SERVICE_URL              = "http://${data.aws_ssm_parameter.public_ip.insecure_value}/${each.key}/os-service"
      OS_INTERNAL_TOKEN_PARAMETER = local.internal_token_parameters[each.key]
      JWT_ISSUER                  = "${data.aws_ssm_parameter.gateway_url.insecure_value}/${each.key}"
      JWT_AUDIENCE                = "auto-shop-api"
      JWT_KID                     = "auto-shop-${each.key}-2026-12"
      JWT_KMS_KEY_ID              = aws_kms_key.jwt[each.key].arn
      PATH_PREFIX                 = "/${each.key}"
    }
  }

  depends_on = [aws_cloudwatch_log_group.function, aws_iam_role_policy.function]

  lifecycle {
    ignore_changes = [filename]
  }
}
