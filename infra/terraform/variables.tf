variable "project_name" {
  description = "Prefix applied to all Docker networks, volumes, and containers."
  type        = string
  default     = "promarket"
}

variable "api_replicas" {
  description = "Number of FastAPI backend replicas behind NGINX."
  type        = number
  default     = 3
}

variable "api_memory_mb" {
  description = "Memory limit per FastAPI container (MB) for vertical scaling tuning."
  type        = number
  default     = 512
}

variable "nginx_port" {
  description = "Host port exposed by NGINX load balancer."
  type        = number
  default     = 8080
}
