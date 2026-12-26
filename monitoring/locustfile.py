"""
Load Test Scenarios — Role A
Simulates realistic e-commerce traffic patterns using Locust.

Usage:
  # Web UI (interactive):
  locust -f locustfile.py --host=http://localhost:8000

  # Headless (for benchmarks):
  # Low load:
  locust -f locustfile.py --host=http://localhost:8000 --users 10 --spawn-rate 2 --run-time 60s --headless --csv=results/low

  # Medium load:
  locust -f locustfile.py --host=http://localhost:8000 --users 50 --spawn-rate 10 --run-time 60s --headless --csv=results/medium

  # High load:
  locust -f locustfile.py --host=http://localhost:8000 --users 200 --spawn-rate 20 --run-time 60s --headless --csv=results/high

  # Stress test:
  locust -f locustfile.py --host=http://localhost:8000 --users 500 --spawn-rate 50 --run-time 120s --headless --csv=results/stress
"""

import random
from locust import HttpUser, task, between, tag


class ECommerceUser(HttpUser):
    """
    Simulates a realistic e-commerce user:
    - Browses products frequently (high weight)
    - Creates orders sometimes (medium weight)
    - Makes payments less often (low weight)
    
    The weights mirror real traffic patterns:
    ~60% browsing, ~25% ordering, ~15% paying
    """

    wait_time = between(0.1, 0.5)  # Time between tasks per user

    # ---- Browsing (most common) ----

    @tag("browse")
    @task(10)
    def list_products(self):
        self.client.get("/products", name="/products")

    @tag("browse")
    @task(5)
    def get_product(self):
        product_id = random.randint(1, 8)
        self.client.get(f"/products/{product_id}", name="/products/[id]")

    @tag("browse")
    @task(2)
    def get_missing_product(self):
        """Intentionally requests non-existent products to generate 404 + WARN logs."""
        product_id = random.randint(50, 99)
        self.client.get(f"/products/{product_id}", name="/products/[id] (404)")

    # ---- Orders (medium frequency) ----

    @tag("order")
    @task(4)
    def create_order(self):
        product_id = random.randint(1, 8)
        quantity = random.randint(1, 3)
        self.client.post(
            "/orders",
            json={"product_id": product_id, "quantity": quantity},
            name="/orders",
        )

    @tag("order")
    @task(1)
    def create_bad_order(self):
        """Order with excessive quantity to trigger stock warnings."""
        self.client.post(
            "/orders",
            json={"product_id": random.randint(1, 8), "quantity": 9999},
            name="/orders (bad qty)",
        )

    # ---- Payments (least common, most critical) ----

    @tag("payment")
    @task(3)
    def process_payment(self):
        method = random.choice(["credit_card", "credit_card", "credit_card", "paypal", "crypto"])
        self.client.post(
            "/payments",
            json={
                "order_id": random.randint(1000, 9999),
                "amount": round(random.uniform(10.0, 500.0), 2),
                "method": method,
            },
            name="/payments",
        )

    # ---- Health check (background noise) ----

    @tag("infra")
    @task(1)
    def health_check(self):
        self.client.get("/health", name="/health")
