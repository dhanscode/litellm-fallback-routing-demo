# LiteLLM Fallback Routing Demo

## 1. Objective

Build a small, clone-to-run GitHub project that demonstrates one common LiteLLM routing problem:

> A client calls a virtual-key-protected model alias. The primary deployment deterministically returns a retryable hard failure, LiteLLM falls back to a second deployment, and the client receives a successful response without changing its request.

The repository should prove that LiteLLM performs routing and governance, not merely that a mock HTTP service returns a successful response.

Recommended repository name: `litellm-fallback-routing-demo`.

## 2. Scope Rationale

The project focuses on the smallest behavior that is both useful and recognizable:

- One public model alias.
- One primary deployment.
- One fallback deployment.
- One virtual key with model allowlisting.
- One RPM limit.
- One deterministic end-to-end verification.

This scope demonstrates a real availability-routing pattern while keeping setup, test time, and maintenance small enough for a GitHub profile project.

The project deliberately does not attempt to be a complete gateway platform. PostgreSQL, Redis, multiple gateway instances, load testing, broad FinOps reporting, key rotation, and production operations are outside the MVP.

## 3. Routing Fundamentals

The README should include a short, reader-friendly routing fundamentals section before the quick start. It should explain:

- A **model alias** is the stable public name a client requests.
- A **deployment** is a concrete provider/model/API configuration behind that alias.
- A **model group** contains interchangeable deployments for one public alias.
- A **routing group** applies a routing strategy to selected model names.
- A **model access group** controls whether a virtual key may call a model; it does not choose the deployment.
- Authentication and access checks happen before routing.
- A routing strategy chooses a healthy deployment from the eligible candidates.
- A fallback is an ordered route for retryable hard failures such as 429, 5xx, and timeout.
- LiteLLM does not automatically treat HTTP 200 with malformed, empty, or refused content as a failed route.

The write-up should close by explaining why this project focuses on hard-error fallback:

- It is a common production failure mode.
- It is easy to demonstrate deterministically.
- It uses a small configuration surface.
- It shows the gateway's routing behavior without requiring real provider credentials.
- Quality gates and soft-failure detection require application-layer logic and are intentionally omitted.

## 4. Success Criteria

The project is complete when:

1. A fresh clone starts the demo with one Docker Compose command.
2. The client uses the OpenAI-compatible `/v1/chat/completions` API.
3. A missing key receives HTTP 401.
4. An invalid key receives HTTP 401.
5. A valid virtual key can call only the allowlisted model alias.
6. A disallowed model alias is denied.
7. The primary deployment deterministically returns a retryable hard failure.
8. LiteLLM falls back to the secondary deployment and returns HTTP 200.
9. The response identifies the fallback deployment or contains a deterministic fallback marker.
10. One spend record is attributable to the virtual key and fallback model.
11. An RPM violation is denied.
12. One verification command proves the complete flow and tears down cleanly.
13. The README explains the architecture, commands, limits, and routing fundamentals.

## 5. Minimal Architecture

```text
Client
  -> LiteLLM Proxy (/v1/chat/completions)
       -> primary mock deployment (deterministic 503)
       -> fallback mock deployment (deterministic 200)
       -> local SQLite database (virtual-key, gateway, and spend state)

Mock provider
  -> deterministic OpenAI-compatible endpoints

Verification script
  -> provisions a virtual key
  -> checks authentication, allowlisting, fallback, RPM, and spend attribution
```

The mock provider should expose two model names or two deterministic endpoints:

- `primary`: always returns a retryable 503.
- `fallback`: always returns HTTP 200 with a fixed response marker.

The public request should use one alias such as `chat`. The client should not know which deployment handled the request.

## 6. Required Scope

### Runtime

- LiteLLM Proxy with an OpenAI-compatible `/v1` API.
- One deterministic mock provider.
- Local SQLite state persisted in a named volume.
- A pinned LiteLLM image tag/digest.
- A pinned mock-provider base image.
- Docker Compose loopback port binding.
- Development-only `.env.example`; no committed secrets.

### Routing

- One public alias.
- One primary deployment and one fallback deployment.
- LiteLLM `fallbacks` configuration.
- A bounded retry count and timeout.
- A deterministic response marker from the fallback deployment.

### Governance

- Virtual-key creation.
- Model allowlisting.
- One low RPM limit.
- Missing-key and invalid-key denial.
- Disallowed-model denial.

RPM is the MVP limit because it is easier to verify deterministically than budget reset behavior. Budget enforcement can be discussed as a later extension.

### Evidence

- One `make demo` or `make verify` command.
- A small Python integration verifier.
- Assertions for HTTP status, fallback marker, key attribution, and one spend record.
- Bounded startup retries and guaranteed Compose teardown.
- A concise README with architecture, commands, observed behavior, limitations, and source links.

## 7. Explicit Non-Goals

- Kubernetes, Helm, or hosted infrastructure.
- Real model providers or paid API calls.
- PostgreSQL or Redis.
- Multi-instance gateway deployment.
- Weighted, semantic, complexity, latency, cost, or provider-budget routing.
- Soft-failure detection or application quality gates.
- Key rotation and team-management APIs.
- Full FinOps reporting or dynamic benchmark rendering.
- k6 load tests or latency claims.
- Prometheus, Grafana, tracing, or dashboards.
- Production backup, restore, disaster recovery, or HA.
- A comprehensive runbook.
- A long-form routing textbook or a survey of every LiteLLM strategy.
- Multiple lint profiles, lock-file compilation, and a large CI matrix.

## 8. Repository Shape

```text
docker-compose.yml
Dockerfile.mock-provider
config/litellm_config.yaml
config/pinned-images.env
.env.example
scripts/demo.py
tests/mock_provider.py
tests/test_demo.py
Makefile
README.md
.github/workflows/ci.yml
```

Keep the verifier small. Prefer one `scripts/demo.py` that provisions a key and exercises the flow. Keep tests focused on externally visible behavior rather than implementation details.

## 9. Verification Flow

1. Start LiteLLM Proxy and the mock provider.
2. Wait for both health endpoints with bounded retries.
3. Create a virtual key with:
   - An allowlist containing `chat`.
   - A low RPM limit.
4. Verify missing and invalid credentials return 401.
5. Verify a model outside the allowlist is denied.
6. Call `chat` with the valid virtual key.
7. Verify the primary received one call and returned 503.
8. Verify the fallback received one call and returned a deterministic success.
9. Verify the client received HTTP 200 and the fallback marker.
10. Verify one spend record identifies the virtual key and fallback model.
11. Exceed the RPM limit and verify the next request is denied.
12. Tear down the stack, including the test database volume.

The verifier should fail on any unexpected status, missing marker, missing spend record, or container error.

## 10. README Requirements

The README should make the project understandable in a few minutes:

- A one-sentence project purpose.
- A short routing-fundamentals write-up.
- A Mermaid architecture diagram.
- Exact fresh-clone commands.
- The observed golden-path behavior.
- The limits of the demonstration.
- A source/reference section.

The README should explicitly connect the fundamentals to the implementation:

- One public alias.
- One primary deployment.
- One fallback deployment.
- One allowlisted virtual key.
- One RPM limit.
- Deterministic mock responses.
- SQLite for local, single-instance state.

The README should explain that omitted components are deliberate scope decisions, not forgotten requirements.

## 11. Source References

The routing write-up should cite:

### Official further reading

- LiteLLM Proxy: https://docs.litellm.ai/docs/proxy
- LiteLLM Proxy Docker: https://docs.litellm.ai/docs/proxy/docker
- Docker Compose specification: https://docs.docker.com/reference/compose-file/
- GitHub Actions workflow syntax: https://docs.github.com/en/actions/writing-workflows/workflow-syntax-for-github-actions
- k6 thresholds: https://grafana.com/docs/k6/latest/using-k6/thresholds/
- pip-tools: https://pip-tools.readthedocs.io/

### Collected routing clippings

- `LiteLLM Routing`: https://medium.com/@aiforhuman/litellm-routing-e02004053602
- `LiteLLM routing in 2026: 4 patterns that run in production`: https://llmtest.io/blog/litellm-routing-patterns-2026
- `How to route LLM prompts in 2026: cheap first, escalate on fail`: https://llmtest.io/blog/llm-prompt-routing-cheap-first-escalate-2026
- `Build an LLM fallback chain in 10 minutes`: https://llmtest.io/blog/llm-fallback-chain

The README should distinguish official documentation from secondary clippings and should not present clipping claims as authoritative LiteLLM specifications.

## 12. Principal-Engineering Evidence

The repository should demonstrate engineering judgment without inflating scope:

- **Explicit trade-offs:** SQLite versus PostgreSQL; proxy routing versus SDK-local routing; Redis omitted because the demo is single-instance.
- **Failure-mode boundaries:** only hard HTTP failures trigger fallback; soft failures remain a known limitation.
- **Deterministic tests:** no paid provider, external network, or timing-dependent output.
- **Contract verification:** assert public API behavior, not implementation details.
- **Operational basics:** pinned images, health checks, bounded retries, teardown, loopback binding, and no committed secrets.
- **Minimal CI:** validate Compose configuration and run the demo on pull requests and pushes to main.

## 13. Implementation Order

1. Create the Compose topology and pinned configuration.
2. Implement the deterministic mock provider.
3. Configure the public alias and primary/fallback route.
4. Add virtual-key provisioning and allowlist/RPM policy.
5. Write the end-to-end verifier.
6. Add spend-attribution assertion.
7. Add focused CI.
8. Write the README, routing-fundamentals section, and source references.

## 14. Definition of Done

- `make demo` works from a clean clone with Docker and Compose.
- One command proves authentication, allowlisting, fallback, RPM denial, and spend attribution.
- The demo uses no real provider credentials.
- The README clearly states that this is a local, single-instance proof rather than a production architecture.
- The README contains a concise routing-fundamentals write-up that distinguishes model aliases from deployments, access control from routing, and hard-error fallback from soft-failure quality checks.
- The README cites official documentation and the collected routing clippings.
- The README explains why the selected scope is one deterministic fallback route, one allowlisted virtual key, one RPM limit, and SQLite.
- The repository contains no secrets, generated database files, caches, or reports.
