terraform {
  required_version = ">= 1.5"
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.70"
    }
  }
}

provider "aws" {
  region = var.region
  default_tags {
    tags = {
      Project  = "obsp"
      Owner    = var.owner
      Purpose  = "observability-pipeline-demo"
      Teardown = "after-demo"
    }
  }
}
