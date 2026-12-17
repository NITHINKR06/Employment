# Root Terraform composition for ProMarket local HA infrastructure.
# Connects modular network, cache, and observability resources to the local Docker daemon.

module "network" {
  source       = "./modules/network"
  project_name = var.project_name
}

module "cache" {
  source       = "./modules/cache"
  project_name = var.project_name
  network_name = module.network.network_name
}

module "observability" {
  source       = "./modules/observability"
  project_name = var.project_name
  network_name = module.network.network_name
}
