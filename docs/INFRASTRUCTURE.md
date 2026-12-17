# ProMarket Infrastructure as Code (Terraform)

ProMarket uses modular Terraform (`infra/terraform/`) backed by the `kreuzwerker/docker` provider so the entire HA infrastructure can be planned, applied, inspected for drift, and destroyed locally with zero cloud spend.

## Modules
- `modules/network`: Isolated Docker bridge network (`promarket-ha-net`).
- `modules/cache`: Redis 7 cache container.
- `modules/observability`: Prometheus and Grafana containers.

## Usage
```bash
cd infra/terraform
terraform init
terraform plan -out=tfplan
terraform apply tfplan
terraform destroy
```

If `terraform` is not installed on your host, run via Docker:
```bash
docker run --rm -v "$(pwd)/infra/terraform:/workspace" -w /workspace hashicorp/terraform:1.9 validate
```
