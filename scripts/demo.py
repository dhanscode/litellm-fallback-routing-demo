#!/usr/bin/env python3
import json
import os
import time
import urllib.error
import urllib.parse
import urllib.request


BASE_URL = os.environ.get("LITELLM_BASE_URL", "http://127.0.0.1:4000")
MOCK_PROVIDER_URL = os.environ.get(
    "MOCK_PROVIDER_URL", "http://127.0.0.1:8000"
)
MASTER_KEY = os.environ.get("LITELLM_MASTER_KEY")
FALLBACK_MARKER = "FALLBACK_MARKER=fallback-deployment-v1"


def request(method, url, payload=None, key=None):
    body = None
    headers = {"Accept": "application/json"}
    if payload is not None:
        body = json.dumps(payload).encode("utf-8")
        headers["Content-Type"] = "application/json"
    if key:
        headers["Authorization"] = f"Bearer {key}"

    try:
        req = urllib.request.Request(url, data=body, headers=headers, method=method)
        with urllib.request.urlopen(req, timeout=5) as response:
            raw = response.read()
            return response.status, json.loads(raw) if raw else {}
    except urllib.error.HTTPError as error:
        raw = error.read()
        try:
            parsed = json.loads(raw) if raw else {}
        except json.JSONDecodeError:
            parsed = {"raw": raw.decode("utf-8", errors="replace")}
        return error.code, parsed


def wait_for_url(url, label, attempts=60):
    for attempt in range(attempts):
        try:
            status, _ = request("GET", url)
            if status == 200:
                return
        except (OSError, TimeoutError):
            pass
        if attempt + 1 < attempts:
            time.sleep(0.5)
    raise AssertionError(f"{label} did not become healthy")


def require_status(actual, expected, label):
    if actual != expected:
        raise AssertionError(f"{label}: expected HTTP {expected}, got {actual}")


def extract_spend_logs(payload):
    if isinstance(payload, list):
        return payload
    if not isinstance(payload, dict):
        return []
    for field in ("data", "logs", "spend_logs", "results"):
        value = payload.get(field)
        if isinstance(value, list):
            return value
    return []


def wait_for_spend_log(key, attempts=20):
    url = (
        f"{BASE_URL}/spend/logs?"
        f"{urllib.parse.urlencode({'api_key': key})}"
    )
    for attempt in range(attempts):
        status, payload = request("GET", url, key=MASTER_KEY)
        if status == 200:
            logs = extract_spend_logs(payload)
            if logs:
                return logs
        if attempt + 1 < attempts:
            time.sleep(0.5)
    raise AssertionError("fallback spend record did not appear")


def chat_payload(model="chat"):
    return {
        "model": model,
        "messages": [{"role": "user", "content": "prove fallback routing"}],
    }


def main():
    if not MASTER_KEY:
        raise AssertionError("LITELLM_MASTER_KEY is required")

    wait_for_url(f"{MOCK_PROVIDER_URL}/health", "mock provider")
    wait_for_url(f"{BASE_URL}/health/liveliness", "LiteLLM")

    status, _ = request(
        "POST", f"{BASE_URL}/v1/chat/completions", chat_payload()
    )
    require_status(status, 401, "missing key")

    status, _ = request(
        "POST",
        f"{BASE_URL}/v1/chat/completions",
        chat_payload(),
        key="sk-invalid-key",
    )
    require_status(status, 401, "invalid key")

    status, key_payload = request(
        "POST",
        f"{BASE_URL}/key/generate",
        {"models": ["chat"], "rpm_limit": 1},
        key=MASTER_KEY,
    )
    require_status(status, 200, "virtual key creation")
    virtual_key = key_payload.get("key")
    if not virtual_key:
        raise AssertionError("key generation response omitted the virtual key")

    status, _ = request(
        "POST",
        f"{BASE_URL}/v1/chat/completions",
        chat_payload("other"),
        key=virtual_key,
    )
    require_status(status, 403, "disallowed model")

    status, response = request(
        "POST",
        f"{BASE_URL}/v1/chat/completions",
        chat_payload(),
        key=virtual_key,
    )
    require_status(status, 200, "fallback chat")
    content = response.get("choices", [{}])[0].get("message", {}).get("content")
    if content != FALLBACK_MARKER:
        raise AssertionError(f"fallback marker missing: {content!r}")

    status, calls = request("GET", f"{MOCK_PROVIDER_URL}/debug/calls")
    require_status(status, 200, "mock call counts")
    if calls != {"primary": 1, "fallback": 1}:
        raise AssertionError(f"unexpected mock call counts: {calls}")

    logs = wait_for_spend_log(virtual_key)
    fallback_logs = [
        log
        for log in logs
        if log.get("model") == "openai/fallback"
        and log.get("model_id") == "fallback-deployment"
    ]
    if len(fallback_logs) != 1:
        raise AssertionError(
            f"expected one fallback spend record, got "
            f"{len(fallback_logs)}: {logs}"
        )

    status, _ = request(
        "POST",
        f"{BASE_URL}/v1/chat/completions",
        chat_payload(),
        key=virtual_key,
    )
    require_status(status, 429, "RPM limit")

    print("PASS: authentication, allowlisting, fallback, RPM, and spend attribution")


if __name__ == "__main__":
    main()
