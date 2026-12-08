# Pedagogical integration validation

The user's request to integrate the new agent authorizes the targeted change to
`backend/resource_agent_bridge.py`. The pedagogical source files themselves,
frontend, RAG, learner memory, resource data, dependencies and shared inference
configuration remain unchanged.

The existing path now works as follows:

```text
Pedagogical resource hook / LangGraph resource-coordination node
  -> resource_agent_bridge.fetch_resource_comparison()
  -> RecommendationAgent.run() — Qwen, local resources, eligible Tavily fallback
  -> existing type/title/source/url handoff
  -> recommended_resources and recommended_resources_qwen
```

The legacy function name and response keys are retained for compatibility.
`tavily_only_resources` is empty and its latency is `None`. No independent
Tavily-only comparison search is performed. Web fallback results appear in the
same Qwen recommendation list. `fetch_resources()` also returns that list.

**Verification:** 39 tests passed: 29 component tests and 10 new integration tests.

| Integration behavior | Result |
| --- | --- |
| Real pedagogical hook returns local resources without Tavily | Pass |
| Real graph resource node populates existing response fields | Pass |
| Follow-up without a resource request skips retrieval | Pass |
| Follow-up explicitly requesting a video retrieves resources | Pass |
| No local match invokes one eligible web fallback | Pass |
| Web failure leaves the tutor's resource node usable | Pass |
| Qwen unavailable does not trigger an independent web search | Pass |
| Initialization failures return an empty handoff without sensitive logs | Pass |
| Legacy single-set helper returns new recommendations | Pass |
| Agent factory reuses the new controller | Pass |

The tests exercise real hook, node, bridge and controller code with scripted
Qwen and fake Tavily responses. HTTP is blocked in the integration tests and RAG
construction is replaced with a failing guard. No teaching model, live Tavily,
database or full browser session was exercised. The earlier five real-Qwen
component checks remain documented in [VALIDATION.md](VALIDATION.md); the
recommendation controller and its model configuration were not changed by this
integration.

Run from the repository root:

```sh
backend/.venv/bin/python -B -m unittest discover \
  -s backend/resource_agent/tests -p 'test_*.py' -v
backend/.venv/bin/python -B backend/resource_agent/tests/verify_scope.py --integration
```

The scope audit compares against the original unchanged-file baseline and permits
only the authorized bridge edit. See
[integration_scope_verification.json](integration_scope_verification.json).

To use the integration, restart the backend with local Ollama serving the
configured Qwen model. Set `TAVILY_API_KEY` in the backend environment for web
fallback. The existing frontend resource panel and response format require no
changes; its old comparison labels remain as they were.
