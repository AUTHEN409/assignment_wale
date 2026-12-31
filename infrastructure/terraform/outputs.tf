output "s3_bucket_name" {
  value = aws_s3_bucket.uploads.id
}

output "kms_key_arn" {
  value = aws_kms_key.data.arn
}

output "rds_endpoint" {
  value     = aws_db_instance.postgres.endpoint
  sensitive = true
}

output "redis_primary_endpoint" {
  value     = aws_elasticache_replication_group.redis.primary_endpoint_address
  sensitive = true
}

output "cloudwatch_log_group" {
  value = aws_cloudwatch_log_group.backend.name
}
