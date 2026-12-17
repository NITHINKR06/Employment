terraform {
  required_providers {
    docker = {
      source = "kreuzwerker/docker"
    }
  }
}

variable "project_name" {
  type = string
}

variable "network_name" {
  type = string
}

resource "docker_image" "redis" {
  name         = "redis:7-alpine"
  keep_locally = true
}

resource "docker_container" "redis" {
  name  = "${var.project_name}-tf-redis"
  image = docker_image.redis.image_id

  networks_advanced {
    name = var.network_name
  }

  ports {
    internal = 6379
    external = 6380
  }

  restart = "unless-stopped"
}

output "container_name" {
  value = docker_container.redis.name
}
