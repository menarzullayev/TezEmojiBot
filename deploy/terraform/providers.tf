terraform {
  required_version = ">= 1.6"
  required_providers {
    digitalocean = {
      source  = "digitalocean/digitalocean"
      version = "~> 2.0"
    }
    cloudflare = {
      source  = "cloudflare/cloudflare"
      version = "~> 4.0"
    }
  }

  backend "s3" {
    bucket = "tezemoji-tfstate"
    key    = "production/terraform.tfstate"
    region = "us-east-1"
    # Override with your S3-compatible storage:
    # endpoint = "https://fra1.digitaloceanspaces.com"
  }
}

provider "digitalocean" {
  token = var.do_token
}

provider "cloudflare" {
  api_token = var.cloudflare_api_token
}
