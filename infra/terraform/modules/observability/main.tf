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

resource "docker_image" "prometheus" {
  name         = "prom/prometheus:v2.55.1"
  keep_locally = true
}

resource "docker_image" "grafana" {
  name         = "grafana/grafana:11.3.0"
  keep_locally = true
}

resource "docker_container" "prometheus" {
  name  = "${var.project_name}-tf-prometheus"
  image = docker_image.prometheus.image_id

  networks_advanced {
    name = var.network_name
  }

  ports {
    internal = 9090
    external = 9091
  }

  restart = "unless-stopped"
}

resource "docker_container" "grafana" {
  name  = "${var.project_name}-tf-grafana"
  image = docker_image.grafana.image_id

  networks_advanced {
    name = var.network_name
  }

  ports {
    internal = 3000
    external = 3002
  }

  restart = "unless-stopped"
}
