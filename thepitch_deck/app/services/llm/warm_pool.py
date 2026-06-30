"""
LLM Warm Pool — Pre-warms model connections on startup.

Sends a lightweight "ping" request to each LLM provider in the background
during app startup. This:
  1. Validates API keys are still functional before user traffic arrives
  2. Keeps HTTP connection pools warm (avoids cold-start latency on first real request)
  3. Identifies dead/misconfigured providers early and logs them

The warm pool runs as a fire-and-forget background task. It never blocks
startup and never raises into the lifespan. Results are logged and optionally
stored for the /health/pipeline endpoint.
"""

from __future__ import annotations

import asyncio
import time
from dataclasses import dataclass, field
from typing import Any, Optional

import structlog

logger = structlog.get_logger(__name__)

# Models to warm (in priority order — most-used first)
# Only warm models that are typically at the head of routing chains.
_WARM_TARGETS: list[str] = [
    "gpt-4o-mini",
    "deepseek-v3",
    "groq",
    "cf-qwen",
    "cf-gemma",
    "cf-glm",
    "openrouter-nvidia",
    "openrouter-glm45",
    "openrouter-gemma",
    "openrouter-minimax",
]

# Timeout per model warm attempt (generous to accommodate cold starts)
WARM_TIMEOUT_S = 12.0

# Max concurrent warm requests (don't slam all providers at once)
WARM_CONCURRENCY = 4


@dataclass
class WarmResult:
    """Result of warming a single model."""
    model: str
    healthy: bool
    latency_ms: int = 0
    error: Optional[str] = None


@dataclass
class WarmPoolReport:
    """Aggregate report from the warm pool run."""
    results: list[WarmResult] = field(default_factory=list)
    total_ms: int = 0
    healthy_count: int = 0
    failed_count: int = 0
    skipped_count: int = 0

    def to_dict(self) -> dict[str, Any]:
        return {
            "total_ms": self.total_ms,
            "healthy": self.healthy_count,
            "failed": self.failed_count,
            "skipped": self.skipped_count,
            "models": {
                r.model: {
                    "healthy": r.healthy,
                    "latency_ms": r.latency_ms,
                    "error": r.error,
                }
                for r in self.results
            },
        }


# Singleton report (accessible from health endpoints)
_last_report: Optional[WarmPoolReport] = None


def get_last_warm_report() -> Optional[WarmPoolReport]:
    """Get the most recent warm pool report for health dashboards."""
    return _last_report


async def warm_model(model_name: str) -> WarmResult:
    """Send a minimal request to one model to warm the connection.
    
    Uses the existing health_check() method on BaseLLMClient which sends
    a trivial 'ping' message with max_tokens=5.
    """
    from app.services.llm.model_router import ModelRouter

    start = time.monotonic()
    try:
        router = ModelRouter.get_instance()
        client = router._clients.get(model_name)
        if not client:
            return WarmResult(model=model_name, healthy=False, error="not_registered")

        healthy = await asyncio.wait_for(
            client.health_check(),
            timeout=WARM_TIMEOUT_S,
        )
        elapsed = int((time.monotonic() - start) * 1000)

        if healthy:
            logger.info("warm_pool_model_ready", model=model_name, latency_ms=elapsed)
            return WarmResult(model=model_name, healthy=True, latency_ms=elapsed)
        else:
            logger.warning("warm_pool_model_unhealthy", model=model_name, latency_ms=elapsed)
            return WarmResult(model=model_name, healthy=False, latency_ms=elapsed, error="empty_response")

    except asyncio.TimeoutError:
        elapsed = int((time.monotonic() - start) * 1000)
        logger.warning("warm_pool_model_timeout", model=model_name, latency_ms=elapsed)
        return WarmResult(model=model_name, healthy=False, latency_ms=elapsed, error="timeout")
    except Exception as e:
        elapsed = int((time.monotonic() - start) * 1000)
        error_msg = str(e)[:200]
        logger.warning("warm_pool_model_error", model=model_name, latency_ms=elapsed, error=error_msg)
        return WarmResult(model=model_name, healthy=False, latency_ms=elapsed, error=error_msg)


async def run_warm_pool(
    targets: Optional[list[str]] = None,
    concurrency: int = WARM_CONCURRENCY,
) -> WarmPoolReport:
    """Run the warm pool against all target models.
    
    Called as a background task during app startup. Results are stored
    in the module-level singleton for health endpoint access.
    
    Args:
        targets: Model names to warm. Defaults to _WARM_TARGETS.
        concurrency: Max concurrent warm requests.
    
    Returns:
        WarmPoolReport with per-model results.
    """
    global _last_report

    model_list = targets or _WARM_TARGETS
    start = time.monotonic()
    semaphore = asyncio.Semaphore(concurrency)

    async def _bounded_warm(model: str) -> WarmResult:
        async with semaphore:
            return await warm_model(model)

    logger.info("warm_pool_starting", target_count=len(model_list))

    results = await asyncio.gather(
        *[_bounded_warm(m) for m in model_list],
        return_exceptions=True,
    )

    report = WarmPoolReport(total_ms=int((time.monotonic() - start) * 1000))

    for i, result in enumerate(results):
        if isinstance(result, Exception):
            wr = WarmResult(model=model_list[i], healthy=False, error=str(result)[:200])
            report.results.append(wr)
            report.failed_count += 1
        else:
            report.results.append(result)
            if result.healthy:
                report.healthy_count += 1
            else:
                report.failed_count += 1

    _last_report = report

    logger.info(
        "warm_pool_complete",
        total_ms=report.total_ms,
        healthy=report.healthy_count,
        failed=report.failed_count,
        models_checked=len(model_list),
    )

    return report
