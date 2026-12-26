"""
E-Commerce Monitoring App — Role A
Generates structured JSON logs + Prometheus metrics for pipeline benchmarking.
"""

import asyncio
import logging
import json
import random
import time
import os
from contextlib import asynccontextmanager
from datetime import datetime

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from prometheus_client import (
    Counter,
    Histogram,
    Gauge,
    generate_latest,
    CONTENT_TYPE_LATEST,
)
from starlette.responses import Response

# ---------------------------------------------------------------------------
# JSON Log Formatter
# ---------------------------------------------------------------------------

class JSONFormatter(logging.Formatter):
    """Outputs each log record as a single JSON line — easy for Fluent Bit to parse."""

    def format(self, record: logging.LogRecord) -> str:
        log_entry = {
            "timestamp": datetime.utcnow().isoformat() + "Z",
            "level": record.levelname,
            "service": "ecommerce-api",
            "message": record.getMessage(),
            "module": record.module,
        }
        if hasattr(record, "extra_data"):
            log_entry.update(record.extra_data)
        return json.dumps(log_entry)


# ---------------------------------------------------------------------------
# Logger Setup
# ---------------------------------------------------------------------------

logger = logging.getLogger("ecommerce")
logger.setLevel(logging.DEBUG)

# Console handler (stdout → Docker logs → Fluent Bit)
console_handler = logging.StreamHandler()
console_handler.setFormatter(JSONFormatter())
logger.addHandler(console_handler)

# File handler (optional — Fluent Bit can also tail this file)
LOG_DIR = "/var/log/app"
os.makedirs(LOG_DIR, exist_ok=True)
file_handler = logging.FileHandler(f"{LOG_DIR}/ecommerce.log")
file_handler.setFormatter(JSONFormatter())
logger.addHandler(file_handler)

# ---------------------------------------------------------------------------
# Prometheus Metrics
# ---------------------------------------------------------------------------

REQUEST_COUNT = Counter(
    "http_requests_total",
    "Total HTTP requests",
    ["method", "endpoint", "status"],
)
REQUEST_DURATION = Histogram(
    "http_request_duration_seconds",
    "Request latency in seconds",
    ["method", "endpoint"],
    buckets=[0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0],
)
PAYMENT_ERRORS = Counter(
    "payment_errors_total",
    "Total failed payment attempts",
)
ORDERS_CREATED = Counter(
    "orders_created_total",
    "Total orders successfully created",
)
ACTIVE_REQUESTS = Gauge(
    "active_requests",
    "Number of requests currently being processed",
)

# ---------------------------------------------------------------------------
# Fake Data
# ---------------------------------------------------------------------------

PRODUCTS = [
    {"id": 1, "name": "Wireless Headphones", "price": 59.99, "stock": 120},
    {"id": 2, "name": "USB-C Hub", "price": 34.99, "stock": 85},
    {"id": 3, "name": "Mechanical Keyboard", "price": 89.99, "stock": 60},
    {"id": 4, "name": "27\" Monitor", "price": 299.99, "stock": 25},
    {"id": 5, "name": "Laptop Stand", "price": 42.99, "stock": 200},
    {"id": 6, "name": "Webcam 1080p", "price": 49.99, "stock": 150},
    {"id": 7, "name": "Mouse Pad XL", "price": 19.99, "stock": 300},
    {"id": 8, "name": "SSD 1TB", "price": 79.99, "stock": 45},
]

# ---------------------------------------------------------------------------
# Request Models
# ---------------------------------------------------------------------------

class OrderRequest(BaseModel):
    product_id: int
    quantity: int = 1


class PaymentRequest(BaseModel):
    order_id: int
    amount: float
    method: str = "credit_card"  # credit_card | paypal | crypto

# ---------------------------------------------------------------------------
# App
# ---------------------------------------------------------------------------

@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Application starting up")
    yield
    logger.info("Application shutting down")


app = FastAPI(title="E-Commerce Monitoring API", version="1.0.0", lifespan=lifespan)

# Global order counter (in-memory, no DB needed)
order_counter = {"next_id": 1000}


# ---------------------------------------------------------------------------
# Middleware — logs & metrics for every request
# ---------------------------------------------------------------------------

@app.middleware("http")
async def observe_request(request: Request, call_next):
    ACTIVE_REQUESTS.inc()
    start = time.perf_counter()

    response = await call_next(request)

    duration = time.perf_counter() - start
    endpoint = request.url.path
    method = request.method
    status = response.status_code

    # Record metrics
    REQUEST_COUNT.labels(method=method, endpoint=endpoint, status=status).inc()
    REQUEST_DURATION.labels(method=method, endpoint=endpoint).observe(duration)
    ACTIVE_REQUESTS.dec()

    # Log every request
    log_data = {
        "extra_data": {
            "endpoint": endpoint,
            "method": method,
            "status": status,
            "duration_ms": round(duration * 1000, 2),
        }
    }

    if status >= 500:
        logger.error(f"{method} {endpoint} → {status} ({duration*1000:.0f}ms)", extra=log_data)
    elif status >= 400:
        logger.warning(f"{method} {endpoint} → {status} ({duration*1000:.0f}ms)", extra=log_data)
    elif duration > 1.0:
        logger.warning(f"Slow request: {method} {endpoint} ({duration*1000:.0f}ms)", extra=log_data)
    else:
        logger.info(f"{method} {endpoint} → {status} ({duration*1000:.0f}ms)", extra=log_data)

    return response


# ---------------------------------------------------------------------------
# Endpoints
# ---------------------------------------------------------------------------

@app.get("/health")
async def health():
    return {"status": "healthy", "timestamp": datetime.utcnow().isoformat()}


@app.get("/products")
async def list_products():
    # Simulate slight variability in response time
    await asyncio.sleep(random.uniform(0.005, 0.02))
    logger.info(f"Listed {len(PRODUCTS)} products")
    return {"products": PRODUCTS, "count": len(PRODUCTS)}


@app.get("/products/{product_id}")
async def get_product(product_id: int):
    await asyncio.sleep(random.uniform(0.003, 0.015))
    product = next((p for p in PRODUCTS if p["id"] == product_id), None)
    if not product:
        logger.warning(f"Product not found: {product_id}")
        raise HTTPException(status_code=404, detail="Product not found")
    return product


@app.post("/orders")
async def create_order(order: OrderRequest):
    """
    Simulates order creation with realistic failure scenarios:
    - 5% chance of internal error (simulates DB timeout, etc.)
    - 3% chance of slow processing (> 2 seconds)
    - Validates product exists and has stock
    """
    product = next((p for p in PRODUCTS if p["id"] == order.product_id), None)

    if not product:
        logger.warning(f"Order failed: product {order.product_id} not found")
        raise HTTPException(status_code=404, detail="Product not found")

    if order.quantity > product["stock"]:
        logger.warning(
            f"Order failed: insufficient stock for product {order.product_id} "
            f"(requested={order.quantity}, available={product['stock']})"
        )
        raise HTTPException(status_code=400, detail="Insufficient stock")

    # Simulate random failures
    if random.random() < 0.05:
        logger.error(
            f"Internal error processing order for product {order.product_id}",
            extra={"extra_data": {"error_type": "db_timeout", "product_id": order.product_id}},
        )
        raise HTTPException(status_code=500, detail="Internal processing error")

    # Simulate occasional slow processing
    if random.random() < 0.03:
        delay = random.uniform(2.0, 4.0)
        logger.warning(f"Slow order processing: {delay:.1f}s delay")
        await asyncio.sleep(delay)
    else:
        await asyncio.sleep(random.uniform(0.05, 0.15))

    order_id = order_counter["next_id"]
    order_counter["next_id"] += 1

    ORDERS_CREATED.inc()
    logger.info(
        f"Order #{order_id} created: product={order.product_id}, qty={order.quantity}",
        extra={"extra_data": {"order_id": order_id, "product_id": order.product_id}},
    )

    return {
        "order_id": order_id,
        "product_id": order.product_id,
        "quantity": order.quantity,
        "total": round(product["price"] * order.quantity, 2),
        "status": "created",
    }


@app.post("/payments")
async def process_payment(payment: PaymentRequest):
    """
    Simulates payment processing — the most critical and failure-prone endpoint.
    - 8% chance of payment rejection
    - 4% chance of gateway timeout (slow + error)
    - 2% chance of fraud detection (slow + rejected)
    - Variable latency depending on payment method
    """
    # Simulate latency by payment method
    latency_map = {
        "credit_card": (0.1, 0.5),
        "paypal": (0.3, 0.8),
        "crypto": (0.5, 2.0),
    }
    min_lat, max_lat = latency_map.get(payment.method, (0.1, 0.5))
    base_delay = random.uniform(min_lat, max_lat)

    # Simulate gateway timeout (4%)
    if random.random() < 0.04:
        delay = random.uniform(3.0, 5.0)
        logger.error(
            f"Payment gateway timeout for order #{payment.order_id} after {delay:.1f}s",
            extra={"extra_data": {
                "error_type": "gateway_timeout",
                "order_id": payment.order_id,
                "method": payment.method,
            }},
        )
        PAYMENT_ERRORS.inc()
        await asyncio.sleep(delay)
        raise HTTPException(status_code=504, detail="Payment gateway timeout")

    # Simulate fraud detection (2%)
    if random.random() < 0.02:
        await asyncio.sleep(random.uniform(1.0, 2.0))
        logger.error(
            f"Fraud detected for order #{payment.order_id}, amount={payment.amount}",
            extra={"extra_data": {
                "error_type": "fraud_detected",
                "order_id": payment.order_id,
                "amount": payment.amount,
            }},
        )
        PAYMENT_ERRORS.inc()
        raise HTTPException(status_code=403, detail="Payment rejected: fraud detected")

    # Simulate payment rejection (8%)
    if random.random() < 0.08:
        await asyncio.sleep(base_delay)
        reason = random.choice(["insufficient_funds", "card_declined", "expired_card"])
        logger.error(
            f"Payment rejected for order #{payment.order_id}: {reason}",
            extra={"extra_data": {
                "error_type": "payment_rejected",
                "reason": reason,
                "order_id": payment.order_id,
            }},
        )
        PAYMENT_ERRORS.inc()
        raise HTTPException(status_code=402, detail=f"Payment rejected: {reason}")

    # Successful payment
    await asyncio.sleep(base_delay)
    logger.info(
        f"Payment OK: order #{payment.order_id}, amount={payment.amount}, method={payment.method}",
        extra={"extra_data": {
            "order_id": payment.order_id,
            "amount": payment.amount,
            "method": payment.method,
        }},
    )

    return {
        "payment_id": f"PAY-{random.randint(100000, 999999)}",
        "order_id": payment.order_id,
        "amount": payment.amount,
        "method": payment.method,
        "status": "completed",
    }


# ---------------------------------------------------------------------------
# Prometheus metrics endpoint
# ---------------------------------------------------------------------------

@app.get("/metrics")
async def metrics():
    return Response(content=generate_latest(), media_type=CONTENT_TYPE_LATEST)
