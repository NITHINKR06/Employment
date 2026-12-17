output "network_name" {
  description = "Docker bridge network connecting ProMarket HA services."
  value       = module.network.network_name
}

output "redis_container" {
  description = "Managed Redis cache container name."
  value       = module.cache.container_name
}

output "prometheus_url" {
  description = "Local Prometheus UI URL."
  value       = "http://localhost:9090"
}

output "grafana_url" {
  description = "Local Grafana UI URL."
  value       = "http://localhost:3001"
}
