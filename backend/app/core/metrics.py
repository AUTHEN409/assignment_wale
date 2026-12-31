"""Zero-dependency, thread-safe, bounded-cardinality application metrics collector.

Security guarantees:
- Never uses user IDs, order IDs, email addresses, or raw URL paths as labels.
- Route labels use matched FastAPI route templates or 'unmatched'.
- Exposed strictly behind ADMIN authentication (never publicly).
"""

from __future__ import annotations

import threading
import time
from collections import defaultdict
from typing import Any

_MAX_ROUTE_LABELS = 120


class MetricsCollector:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._started_at = time.time()
        self._total_requests = 0
        self._status_classes: dict[str, int] = defaultdict(int)
        self._error_4xx = 0
        self._error_5xx = 0
        self._rate_limit_429 = 0
        self._duration_ms_sum = 0.0
        self._duration_ms_max = 0.0
        self._by_route: dict[str, int] = defaultdict(int)

    def record_http_request(
        self,
        *,
        route_template: str,
        status_code: int,
        duration_ms: float,
    ) -> None:
        status_class = f"{status_code // 100}xx"
        with self._lock:
            self._total_requests += 1
            self._status_classes[status_class] += 1
            if 400 <= status_code < 500:
                self._error_4xx += 1
            if status_code >= 500:
                self._error_5xx += 1
            if status_code == 429:
                self._rate_limit_429 += 1
            self._duration_ms_sum += duration_ms
            if duration_ms > self._duration_ms_max:
                self._duration_ms_max = duration_ms
            label = route_template if route_template in self._by_route else (
                route_template if len(self._by_route) < _MAX_ROUTE_LABELS else "other"
            )
            self._by_route[label] += 1

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            avg_ms = (
                round(self._duration_ms_sum / self._total_requests, 2)
                if self._total_requests > 0
                else 0.0
            )
            return {
                "uptime_seconds": round(max(0.0, time.time() - self._started_at), 1),
                "http_requests_total": self._total_requests,
                "http_status_classes": dict(self._status_classes),
                "http_errors_4xx": self._error_4xx,
                "http_errors_5xx": self._error_5xx,
                "rate_limit_rejections_429": self._rate_limit_429,
                "http_duration_ms_avg": avg_ms,
                "http_duration_ms_max": round(self._duration_ms_max, 2),
                "http_requests_by_route": dict(self._by_route),
            }

    def reset(self) -> None:
        with self._lock:
            self._started_at = time.time()
            self._total_requests = 0
            self._status_classes.clear()
            self._error_4xx = 0
            self._error_5xx = 0
            self._rate_limit_429 = 0
            self._duration_ms_sum = 0.0
            self._duration_ms_max = 0.0
            self._by_route.clear()


metrics_collector = MetricsCollector()
