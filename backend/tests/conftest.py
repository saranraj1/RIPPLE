from __future__ import annotations

import pytest

from app.api.routes import common as routes_common


@pytest.fixture(autouse=True)
def _reset_rate_limits() -> None:
    """Reset in-memory rate-limit buckets between tests so fast CI runners do not cross-contaminate."""
    with routes_common._RATE_LIMIT_LOCK:
        routes_common._RATE_LIMIT_BUCKETS.clear()
        routes_common._RATE_LIMIT_WINDOWS.clear()
        routes_common._RATE_LIMIT_LAST_PRUNE = 0.0
