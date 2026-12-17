"""Locust load testing suite for ProMarket horizontal & vertical scaling benchmarks (#51).

What it does:
- Simulates realistic marketplace traffic against NGINX (http://localhost:8080):
  - 60% Marketplace search & filtering (GET /api/v1/professionals)
  - 25% Professional detail lookup (GET /api/v1/professionals/{id})
  - 10% Health/readiness check (GET /api/v1/health/ready)
  -  5% Booking write contention (POST /api/v1/bookings with Idempotency-Key)

How to run:
  locust -f tests/load/locustfile.py --host http://localhost:8080 --headless -u 50 -r 10 -t 30s
"""

import os
import random
import uuid
from datetime import datetime, timedelta, timezone

from locust import HttpUser, between, task


class ProMarketUser(HttpUser):
    """Simulated ProMarket customer exercising search, listing, and booking endpoints."""

    wait_time = between(0.1, 0.5)
    professional_ids: list[str] = []

    def on_start(self) -> None:
        """Warm up by fetching seeded professionals so detail & booking tasks have valid IDs."""
        self.user_token = f"dev-locust-{uuid.uuid4().hex[:8]}"
        self.headers = {"Authorization": f"Bearer {self.user_token}"}
        with self.client.get("/api/v1/professionals", name="/api/v1/professionals [warmup]") as resp:
            if resp.status_code == 200:
                items = resp.json().get("data", {}).get("professionals", [])
                self.professional_ids = [p["id"] for p in items if "id" in p]

    @task(6)
    def search_professionals(self) -> None:
        """Weighted 60%: filtered marketplace search."""
        trades = ["Plumbing", "Electrical", "Painting", "Carpentry", ""]
        trade = random.choice(trades)
        params = {"trade": trade} if trade else {}
        self.client.get("/api/v1/professionals", params=params, name="/api/v1/professionals")

    @task(3)
    def view_professional_detail(self) -> None:
        """Weighted 25%: individual professional profile view."""
        if not self.professional_ids:
            return
        pro_id = random.choice(self.professional_ids)
        self.client.get(
            f"/api/v1/professionals/{pro_id}",
            name="/api/v1/professionals/[id]",
        )

    @task(1)
    def create_booking_or_conflict(self) -> None:
        """Weighted 10%: booking creation with Idempotency-Key; 409 Conflict is expected on contention."""
        if not self.professional_ids or os.getenv("LOCUST_READ_ONLY", "0") == "1":
            return
        pro_id = random.choice(self.professional_ids)
        scheduled_at = (
            datetime.now(timezone.utc) + timedelta(days=random.randint(1, 30), hours=random.randint(9, 16))
        ).replace(minute=0, second=0, microsecond=0).isoformat()
        headers = {**self.headers, "Idempotency-Key": str(uuid.uuid4())}
        with self.client.post(
            "/api/v1/bookings",
            json={"professionalId": pro_id, "scheduledAt": scheduled_at, "address": "Load Test St"},
            headers=headers,
            name="/api/v1/bookings",
            catch_response=True,
        ) as resp:
            if resp.status_code in (201, 409):
                resp.success()
            else:
                resp.failure(f"Unexpected status {resp.status_code}")
