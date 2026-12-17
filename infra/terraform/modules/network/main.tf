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

resource "docker_network" "promarket_net" {
  name   = "${var.project_name}-ha-net"
  driver = "bridge"
}

output "network_name" {
  value = docker_network.promarket_net.name
}
