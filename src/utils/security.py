"""
Security helpers: webhook signature verification and simple in-memory
rate limiting. These functions are pure and easy to unit test.
"""
import hashlib
import hmac
import time
from collections import defaultdict, deque


def verify_meta_signature(app_secret: str, payload: bytes, signature_header: str) -> bool:
    """
    Verify Meta (WhatsApp Cloud API / Messenger) webhook signatures.

    Meta sends `X-Hub-Signature-256: sha256=<hex-digest>`. We recompute the
    HMAC-SHA256 digest over the raw request body using the app secret and
    compare it in constant time.
    """
    if not signature_header or not app_secret:
        return False
    if not signature_header.startswith("sha256="):
        return False
    expected = signature_header.split("=", 1)[1]
    computed = hmac.new(app_secret.encode(), payload, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, computed)


def verify_slack_signature(
    signing_secret: str, timestamp: str, payload: bytes, signature_header: str
) -> bool:
    """Verify Slack request signatures (v0 signing scheme)."""
    if not signing_secret or not timestamp or not signature_header:
        return False
    # Reject requests older than 5 minutes to prevent replay attacks.
    try:
        if abs(time.time() - float(timestamp)) > 60 * 5:
            return False
    except ValueError:
        return False

    base_string = f"v0:{timestamp}:{payload.decode()}"
    computed = "v0=" + hmac.new(
        signing_secret.encode(), base_string.encode(), hashlib.sha256
    ).hexdigest()
    return hmac.compare_digest(computed, signature_header)


class SlidingWindowRateLimiter:
    """
    Minimal in-process sliding-window rate limiter, keyed by an arbitrary
    identifier (e.g. channel:sender_id). Suitable for a single-instance
    deployment; for multi-instance deployments back this with Redis instead.
    """

    def __init__(self, max_requests: int, window_seconds: int = 60):
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._hits: dict[str, deque] = defaultdict(deque)

    def allow(self, key: str) -> bool:
        now = time.time()
        window = self._hits[key]
        while window and now - window[0] > self.window_seconds:
            window.popleft()
        if len(window) >= self.max_requests:
            return False
        window.append(now)
        return True
