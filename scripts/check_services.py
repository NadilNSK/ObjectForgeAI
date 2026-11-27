"""
scripts/check_services.py

Diagnostics utility to check status of local database, Redis, MinIO S3,
and hardware telemetry for ObjectForge AI Phase 02 infrastructure.
"""

import sys
from pathlib import Path

# Add project root to sys.path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from apps.api.core.config import settings
from apps.worker.resources import get_system_telemetry
from apps.api.services.storage_service import storage_service
from apps.api.db.base import engine
from sqlalchemy import text
import redis


def main():
    print("=" * 60)
    print("ObjectForge AI — Service Diagnostics & Health Check")
    print("=" * 60)

    # 1. Database
    print(f"[1/4] Checking Database ({settings.DATABASE_URL.split('@')[-1]})...", end=" ")
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        print("✓ CONNECTED (PostgreSQL 16)")
    except Exception as e:
        print(f"✗ FAILED: {e}")

    # 2. Redis
    print(f"[2/4] Checking Redis ({settings.REDIS_URL})...", end=" ")
    try:
        r = redis.from_url(settings.REDIS_URL, socket_timeout=2.0)
        r.ping()
        print("✓ CONNECTED (Redis 7)")
    except Exception as e:
        print(f"✗ FAILED: {e}")

    # 3. MinIO S3
    print(f"[3/4] Checking MinIO S3 ({settings.S3_ENDPOINT})...", end=" ")
    try:
        buckets = [settings.S3_BUCKET_EVIDENCE, settings.S3_BUCKET_ARTIFACTS]
        ready = all(storage_service.client.bucket_exists(b) for b in buckets)
        if ready:
            print(f"✓ CONNECTED (Buckets: {buckets})")
        else:
            print("! PARTIAL (Buckets not all present)")
    except Exception as e:
        print(f"✗ FAILED: {e}")

    # 4. Hardware Telemetry
    print("[4/4] Hardware & Worker Resource Telemetry:")
    telemetry = get_system_telemetry()
    print(f"      CPU: {telemetry['cpu']['logical_cores']} logical cores ({telemetry['cpu']['percent_used']}% utilized)")
    print(f"      RAM: {telemetry['memory']['available_gb']} GB available / {telemetry['memory']['total_gb']} GB total")
    gpu = telemetry['gpu']
    if gpu['available']:
        print(f"      GPU: {gpu['device_name']} ({gpu['total_vram_mb']} MB VRAM)")
    else:
        print("      GPU: None (Honest CPU Fallback Active)")

    print("=" * 60)
    print("Diagnostics complete.")


if __name__ == "__main__":
    main()
