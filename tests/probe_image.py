#!/usr/bin/env python3
"""Operational contract probe for the built rosie image.

The unit suite in tests/test_serve.py exercises the handler in-process. This probe
exercises a *running* organ and asserts the served contract, so a green CI run
cannot stand in for an organ that is broken once packaged.

Assertions:
  * plain GET /healthz is reachability only: 200, exact schema, trace_context=false,
    and no traceparent response header
  * a malformed, zeroed, or unsampled traceparent is rejected with 400
  * a well-formed sampled traceparent with no reachable collector returns 503:
    a 200 plus an echoed traceparent cannot imply export (fail closed)
  * an unknown route is 404

Exit code is non-zero if any assertion fails.
"""
from __future__ import annotations

import json
import os
import sys
import time
import urllib.error
import urllib.request

BASE = os.environ.get("PROBE_BASE_URL", "http://127.0.0.1:7860").rstrip("/")
ORGAN = "rosie"
SCHEMA = "szl.organ.healthz/v2"

VALID = "00-1ed755c47f59e6eb8ba582263710492e-3d38fca2050e1e54-01"
ZERO_TRACE = "00-" + "0" * 32 + "-3d38fca2050e1e54-01"
UNSAMPLED = "00-1ed755c47f59e6eb8ba582263710492e-3d38fca2050e1e54-00"
MALFORMED = "not-a-traceparent"

_results: list[tuple[str, bool, str]] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    _results.append((name, ok, detail))
    print("%s %s%s" % ("PASS" if ok else "FAIL", name, (" :: " + detail) if detail and not ok else ""))


def call(path: str, traceparent: str | None = None):
    headers = {}
    if traceparent is not None:
        headers["traceparent"] = traceparent
    request = urllib.request.Request(BASE + path, headers=headers)
    try:
        with urllib.request.urlopen(request, timeout=10) as response:
            return response.status, {k.lower(): v for k, v in response.headers.items()}, response.read(8192)
    except urllib.error.HTTPError as error:
        return error.code, {k.lower(): v for k, v in error.headers.items()}, error.read(8192)


def body_of(raw: bytes) -> str:
    try:
        return raw.decode("utf-8", "replace")
    except Exception:
        return ""


def wait_ready(seconds: float) -> None:
    """Wait until the organ answers, so container start-up is not a flake."""
    deadline = seconds
    spent = 0.0
    while spent < deadline:
        try:
            with urllib.request.urlopen(BASE + "/healthz", timeout=1) as response:
                if response.status == 200:
                    print("organ ready after %.1fs" % spent)
                    return
        except Exception:
            pass
        time.sleep(0.5)
        spent += 0.5
    print("organ did not become ready within %.0fs" % deadline)


def main() -> int:
    print("probe base: " + BASE)
    wait_seconds = float(os.environ.get("PROBE_WAIT_SECONDS", "0") or 0)
    if wait_seconds > 0:
        wait_ready(wait_seconds)

    status, headers, raw = call("/healthz")
    payload = {}
    try:
        payload = json.loads(body_of(raw))
    except Exception:
        payload = {}
    check("plain poll returns 200", status == 200, "status=%s body=%s" % (status, body_of(raw)[:120]))
    check("schema is %s" % SCHEMA, payload.get("schema") == SCHEMA, "got=%r" % (payload.get("schema"),))
    check("organ is %s" % ORGAN, payload.get("organ") == ORGAN, "got=%r" % (payload.get("organ"),))
    check("status field is ok", payload.get("status") == "ok", "got=%r" % (payload.get("status"),))
    check("plain poll does not claim trace context", payload.get("trace_context") is False,
          "got=%r" % (payload.get("trace_context"),))
    check("plain poll echoes no traceparent", "traceparent" not in headers,
          "headers=%s" % ",".join(sorted(headers)))

    for label, value in (("malformed", MALFORMED), ("zero trace id", ZERO_TRACE), ("unsampled", UNSAMPLED)):
        status, _headers, raw = call("/healthz", value)
        text = body_of(raw)
        check("%s traceparent rejected with 400" % label, status == 400, "status=%s body=%s" % (status, text[:120]))
        check("%s rejection names traceparent_invalid" % label, "traceparent_invalid" in text, text[:120])

    status, _headers, raw = call("/healthz", VALID)
    text = body_of(raw)
    check("sampled traceparent without collector fails closed with 503", status == 503,
          "status=%s body=%s" % (status, text[:160]))
    check("fail-closed rejection names trace_export_unavailable", "trace_export_unavailable" in text, text[:160])

    status, _headers, raw = call("/definitely-not-a-route")
    check("unknown route is 404", status == 404, "status=%s" % status)

    failed = [name for name, ok, _ in _results if not ok]
    print()
    print("%d/%d assertions passed" % (len(_results) - len(failed), len(_results)))
    if failed:
        print("FAILED: " + ", ".join(failed))
        return 1
    print("IMAGE_CONTRACT_OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
