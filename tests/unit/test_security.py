import hashlib
import hmac
import time

from src.utils.security import SlidingWindowRateLimiter, verify_meta_signature, verify_slack_signature


def test_verify_meta_signature_valid():
    secret = "app-secret"
    body = b'{"hello":"world"}'
    digest = hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
    header = f"sha256={digest}"
    assert verify_meta_signature(secret, body, header) is True


def test_verify_meta_signature_invalid():
    assert verify_meta_signature("app-secret", b"{}", "sha256=deadbeef") is False


def test_verify_meta_signature_missing_header():
    assert verify_meta_signature("app-secret", b"{}", "") is False


def test_verify_slack_signature_valid():
    secret = "slack-secret"
    timestamp = str(int(time.time()))
    body = b"payload=abc"
    base_string = f"v0:{timestamp}:{body.decode()}"
    computed = "v0=" + hmac.new(secret.encode(), base_string.encode(), hashlib.sha256).hexdigest()
    assert verify_slack_signature(secret, timestamp, body, computed) is True


def test_verify_slack_signature_stale_timestamp_rejected():
    secret = "slack-secret"
    old_timestamp = str(int(time.time()) - 3600)
    body = b"payload=abc"
    base_string = f"v0:{old_timestamp}:{body.decode()}"
    computed = "v0=" + hmac.new(secret.encode(), base_string.encode(), hashlib.sha256).hexdigest()
    assert verify_slack_signature(secret, old_timestamp, body, computed) is False


def test_rate_limiter_allows_up_to_limit_then_blocks():
    limiter = SlidingWindowRateLimiter(max_requests=3, window_seconds=60)
    key = "whatsapp:1234"
    assert limiter.allow(key) is True
    assert limiter.allow(key) is True
    assert limiter.allow(key) is True
    assert limiter.allow(key) is False


def test_rate_limiter_keys_are_independent():
    limiter = SlidingWindowRateLimiter(max_requests=1, window_seconds=60)
    assert limiter.allow("user-a") is True
    assert limiter.allow("user-b") is True
    assert limiter.allow("user-a") is False
