# LiteLLM Fallback Routing Demo

A focused demo of how LiteLLM routes a public model alias to a deterministic primary deployment, falls back after a hard HTTP failure, and applies virtual-key governance. Built with Copilot to showcase working knowledge of model orchestration.

## Architecture

```mermaid
flowchart LR
  C[Client] -->|/v1/chat/completions| P[LiteLLM Proxy]
  P -->|primary deployment: 503| M[Mock Provider]
  P -->|fallback deployment: 200| M
  P --> D[(Named PostgreSQL volume)]
  M -->|deterministic marker| P
```

The public alias is `chat`. Both deployments belong to that model group. The primary deployment has `order: 1` and the fallback deployment has `order: 2`; LiteLLM's `router_settings.fallbacks` route `chat` to the fallback deployment ID after the primary's retryable 503. The client only requests `chat`.

The mock provider exposes:

- `primary`: always HTTP 503.
- `fallback`: always HTTP 200 with `FALLBACK_MARKER=fallback-deployment-v1`.

## Run

Requirements: Docker with Compose v2, GNU Make, and Python 3.10+.

On Windows, the Makefile uses the `py -3` launcher. On other platforms it uses
`python3`. Override the launcher with `make demo PYTHON=python` if needed.

```bash
git clone <repository-url>
cd litellm-fallback-routing-demo
make demo
```

`make demo` starts the stack, runs the verifier, and tears down the containers and named test volume. The committed `.env.example` contains development-only demo values, not production secrets.

For CI-style validation without running the demo:

```bash
make check
```

For only the focused mock-provider tests:

```bash
make test
```

## Observed golden path

The verifier proves:

1. Missing and invalid keys receive HTTP 401.
2. A virtual key created with `models: ["chat"]` can call `chat`.
3. Calling `other` is denied with HTTP 403.
4. `chat` receives HTTP 200 and the deterministic fallback marker.
5. The primary mock endpoint receives one call and the fallback endpoint receives one call.
6. One spend log row is attributable to the virtual key and fallback model.
7. A second `chat` call exceeds the key's RPM limit and receives HTTP 429.

The verification script uses bounded startup and spend-log retries. It fails on unexpected status, missing marker, wrong call counts, missing spend attribution, or container errors. The Makefile trap guarantees Compose teardown, including `-v`.

## Design and limits

- **PostgreSQL:** LiteLLM's virtual-key and spend state require PostgreSQL. One local named volume provides that state for this single-instance demo.
- **Proxy routing:** routing happens in LiteLLM, not in a client SDK.
- **Redis:** omitted because the demo is single-instance.
- **RPM:** one low limit is easy to verify deterministically. Budget reset behavior is not part of this MVP.
- **Loopback-only:** Compose binds ports to `127.0.0.1`.
- **Pinned images:** LiteLLM, PostgreSQL, and the Python mock-provider base are pinned in `config/pinned-images.env`.
- **No provider credentials:** the mock provider is local and deterministic.
- **Hard failures only:** 503 triggers fallback. Empty, malformed, or refused HTTP 200 responses remain a known limitation.
- **Local proof:** this is not a production HA architecture, load test, or complete FinOps platform.

Omitted components are deliberate scope decisions, not forgotten requirements.

## Official documentation

- [LiteLLM Proxy](https://docs.litellm.ai/docs/proxy)
- [LiteLLM Proxy Docker](https://docs.litellm.ai/docs/proxy/docker)
- [Docker Compose specification](https://docs.docker.com/reference/compose-file/)
- [GitHub Actions workflow syntax](https://docs.github.com/en/actions/writing-workflows/workflow-syntax-for-github-actions)
- [k6 thresholds](https://grafana.com/docs/k6/latest/using-k6/thresholds/)
- [pip-tools](https://pip-tools.readthedocs.io/)

## Routing fundamentals

- A **model alias** is the stable public name requested by a client.
- A **deployment** is a concrete provider/model/API configuration behind that alias.
- A **model group** contains interchangeable deployments for one public alias.
- A **routing group** applies a routing strategy to selected model names.
- A **model access group** controls whether a virtual key may call a model; it does not choose the deployment.
- Authentication and access checks happen before routing.
- A routing strategy chooses an eligible deployment.
- A fallback is an ordered route for retryable hard failures such as 429, 5xx, and timeout.
- HTTP 200 with malformed, empty, or refused content is not automatically a failed route. Detecting that requires application-layer quality logic.

## Routing pattern references

- [LiteLLM Routing](https://medium.com/@aiforhuman/litellm-routing-e02004053602)
- [LiteLLM routing in 2026: 4 patterns that run in production](https://llmtest.io/blog/litellm-routing-patterns-2026)
- [How to route LLM prompts in 2026: cheap first, escalate on fail](https://llmtest.io/blog/llm-prompt-routing-cheap-first-escalate-2026)
- [Build an LLM fallback chain in 10 minutes](https://llmtest.io/blog/llm-fallback-chain)
