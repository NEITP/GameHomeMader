variable "aws_region" {
  type    = string
  default = "ap-southeast-1"
}

variable "environment" {
  type    = string
  default = "staging"

  validation {
    condition     = contains(["dev", "staging", "prod"], var.environment)
    error_message = "environment must be dev, staging, or prod."
  }
}

variable "service_name" {
  type    = string
  default = "gamehomemader"
}

variable "owner_tag" {
  type    = string
  default = "platform-devops"
}

variable "cost_center" {
  type    = string
  default = "gaming-store"
}

variable "github_repository" {
  type    = string
  default = "NEITP/GameHomeMader"
}

variable "monthly_budget_usd" {
  type    = string
  default = "50"
}

variable "alert_email" {
  type    = string
  default = "devops-alerts@example.com"
}
