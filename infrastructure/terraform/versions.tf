terraform {
  required_version = ">= 1.6.0"

  # Remote encrypted state MUST be configured before staging/production applies.
  # Example (supply real bucket/table via -backend-config):
  # backend "s3" {
  #   encrypt        = true
  #   use_lockfile   = true
  # }

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}

provider "aws" {
  region = var.aws_region

  default_tags {
    tags = {
      Project     = "assignment-wale"
      Environment = var.environment
      ManagedBy   = "terraform"
    }
  }
}
