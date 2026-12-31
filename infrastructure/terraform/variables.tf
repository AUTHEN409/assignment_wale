variable "aws_region" {
  type        = string
  default     = "ap-south-1"
  description = "AWS region (default Mumbai for Indore operations)."
}

variable "environment" {
  type        = string
  description = "Deployment environment: staging or production."

  validation {
    condition     = contains(["staging", "production"], var.environment)
    error_message = "environment must be staging or production."
  }
}

variable "vpc_cidr" {
  type    = string
  default = "10.20.0.0/16"
}

variable "availability_zones" {
  type    = list(string)
  default = ["ap-south-1a", "ap-south-1b"]
}

variable "db_instance_class" {
  type    = string
  default = "db.t4g.small"
}

variable "db_name" {
  type    = string
  default = "acadly"
}

variable "db_master_username" {
  type    = string
  default = "acadly_admin"
}

variable "db_backup_retention_days" {
  type        = number
  default     = 14
  description = "Automated RDS backup retention in days (enables PITR)."
}

variable "redis_node_type" {
  type    = string
  default = "cache.t4g.micro"
}

variable "backend_image" {
  type        = string
  description = "ECR image URI for the FastAPI backend container."
}

variable "secrets_manager_arn" {
  type        = string
  description = "ARN of AWS Secrets Manager secret containing DATABASE_URL, JWT_SECRET_KEY, etc."
}
