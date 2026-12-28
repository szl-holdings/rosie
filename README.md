# rosie (rebuilt organ v2)

A rebuilt SZL five-space organ for the szl-build-env five-organ acceptance
stack. See [HONEST_PROVENANCE.md](HONEST_PROVENANCE.md) for the exact
provenance statement: the historical rosie source repository is unavailable,
and this repository is a new, separately owned rebuild - not a restoration.

## Scope and data boundary

Clinical scope and data classification are UNKNOWN. The excerpt does not establish that rosie is not a clinical tool, has no PHI or no patient data, or is synthetic-only. The stated egress boundary is fail-closed OTLP export to loopback or cluster-local destinations configured through the endpoint variables below. No other egress exists.

## Contract

- A plain `GET /healthz` checks process reachability. HTTP 200 with
  `trace_context: false` carries no span acknowledgment.
- For a tracing check, send one sampled W3C `traceparent` with fresh, nonzero
  trace and parent span IDs. Invalid or duplicate headers return HTTP 400.
  Require HTTP 200, `trace_context: true`, `span_exported: true` and one
  response `traceparent` with the same trace ID and a new sampled span ID.
  A failed export returns HTTP 503 with `trace_export_unavailable` and no
  successful trace acknowledgment. Check the collector and its acknowledgment
  before retrying. A plain health check cannot clear this failure.
- The exporter accepts only loopback or cluster-local destinations
  (`*.svc` or `*.svc.cluster.local`). Keep the collector within this boundary.
- Stdlib plus pinned `cryptography==50.0.2` and vendored `szl_dsse` receipt-signing modules.

## Configuration

| Variable | Meaning |
|---|---|
| `PORT` | Listen port (default 7860) |
| `OTEL_EXPORTER_OTLP_ENDPOINT` | Preferred OTLP/HTTP base URL, for example `http://opentelemetry-collector.szl.svc:4318`. The exporter appends `/v1/traces`. |
| `SZL_OTLP_ENDPOINT` | Used only if the preferred variable is absent or empty. |

## Tests

```
python -m unittest discover -s tests -v
```

## Publication

Pushes to protected main run `.github/workflows/ghcr-build-push.yml`, which
builds the root Dockerfile, pushes by immutable digest to
`ghcr.io/szl-holdings/rosie`, and keyless-signs it with the exact workflow
identity the szl-build-env supply-chain gate verifies.

## Khipu receipt-signing contract (added 2026-12-12)

- `GET /healthz` behavior is unchanged.
- `GET /khipu/pubkey` returns the active PEM public key as 200 `text/plain`, or a generic 503 when unavailable.
- `GET /metrics` returns Prometheus text counters.
- `POST /khipu/sign` and `POST /khipu/verify` require exactly one ASCII-decimal `Content-Length`, reject `Transfer-Encoding`, cap request bodies at 16 KiB, and reject duplicate JSON keys and non-finite constants. Sign returns a DSSE envelope signed with the runtime persistent key; verify returns `{"verified": bool}`. Both return honest 503s when the crypto stack is unavailable; healthz is unaffected.



## Organ hologram (added 2026-12-26)

- `GET /` serves a self-contained WebGL khipu hologram page (`holo.html`):
  no external scripts, styles, fonts, or assets; the only network activity is
  same-origin `/metrics` polling for live counters. All readiness-contract
  routes keep the behavior described above, including separate plain and
  traced health checks.
- If `holo.html` is absent at runtime, `GET /` fails closed to the previous
  `404 route_not_found` behavior.


## What this is NOT

- rosie is not a restoration of the historical source repository. That repository is unavailable, and this repository is a new, separately owned rebuild.
- rosie does not admit OTLP span export beyond loopback or cluster-local (`*.svc`, `*.svc.cluster.local`) destinations configured through the endpoint variables above.
- `POST /khipu/sign` and `POST /khipu/verify` do not accept `Transfer-Encoding`, bodies over 16 KiB, duplicate JSON keys, or non-finite constants. Both require exactly one ASCII-decimal `Content-Length`.
- The Khipu operations are not unconditionally available: signing and verification return 503 when the crypto stack is unavailable, while healthz is unaffected.
