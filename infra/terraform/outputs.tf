output "bucket" {
  value = aws_s3_bucket.demo.bucket
}
output "p0_stream" {
  value = aws_kinesis_stream.p0.name
}
output "bulk_stream" {
  value = aws_kinesis_stream.bulk.name
}
output "level_param" {
  value = aws_ssm_parameter.shed_level.name
}
output "sns_topic" {
  value = aws_sns_topic.p0_alerts.arn
}
