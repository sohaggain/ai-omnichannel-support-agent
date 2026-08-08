"""Shared helpers for channel adapters."""
from src.config import get_settings
from src.utils.security import SlidingWindowRateLimiter

_settings = get_settings()
inbound_rate_limiter = SlidingWindowRateLimiter(max_requests=_settings.rate_limit_per_minute, window_seconds=60)
