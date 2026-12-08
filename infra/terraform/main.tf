locals {
  name = "obsp"
}

data "aws_caller_identity" "me" {}

resource "aws_kinesis_stream" "p0" {
  name             = "${local.name}-p0-stream"
  shard_count      = 1
  retention_period = 24
  stream_mode_details {
    stream_mode = "PROVISIONED"
  }
}

resource "aws_kinesis_stream" "bulk" {
  name             = "${local.name}-bulk-stream"
  shard_count      = 1
  retention_period = 24
  stream_mode_details {
    stream_mode = "PROVISIONED"
  }
}

resource "aws_s3_bucket" "demo" {
  bucket        = "${local.name}-demo-${data.aws_caller_identity.me.account_id}"
  force_destroy = true
}

resource "aws_s3_bucket_public_access_block" "demo" {
  bucket                  = aws_s3_bucket.demo.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_ssm_parameter" "shed_level" {
  name  = "/${local.name}/shed_level"
  type  = "String"
  value = "0"
  lifecycle {
    ignore_changes = [value]
  }
}

resource "aws_sns_topic" "p0_alerts" {
  name = "${local.name}-p0-alerts"
}

resource "aws_sns_topic_subscription" "email" {
  count     = var.alert_email == "" ? 0 : 1
  topic_arn = aws_sns_topic.p0_alerts.arn
  protocol  = "email"
  endpoint  = var.alert_email
}
