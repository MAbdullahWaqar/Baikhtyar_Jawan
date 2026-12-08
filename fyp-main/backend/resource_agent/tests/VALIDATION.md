# Implementation validation

This records the component-only validation before the later authorized bridge
integration. For the current handoff and scope audit, see
[INTEGRATION_VALIDATION.md](INTEGRATION_VALIDATION.md).

Verified: 2026-10-21T15:03:33.374006+00:00

Model: `qwen3:4b-instruct-2507-q4_K_M`. Indexed 2647 canonical local resources.

29 offline tests passed. All five real-Qwen smoke checks passed. Tavily was a controlled empty/error tool in the smoke checks; no live Tavily requests were made. These checks validate operation, not general relevance accuracy.

| Live case | Outcome | Local resources | Web fallback attempted | Time |
| --- | --- | ---: | --- | ---: |
| english | success | 1 | False | 48.47s |
| urdu | success | 1 | False | 42.58s |
| roman_urdu | success | 1 | False | 44.88s |
| mixed | success | 1 | False | 36.64s |
| empty_corpus_web_error | no_results | 0 | True | 5.62s |

All 124 recorded files outside the agent are unchanged, including the resource datasets. No dependencies or shared configuration were modified.

Raw traces: [live_smoke_results.json](live_smoke_results.json). Code hashes: [validation.json](validation.json). Scope audit: [scope_verification.json](scope_verification.json).

The shared comparison bridge remains unchanged and can independently invoke its Tavily-only branch. The local-first guarantee applies to the new recommendation controller and the ResourceAgent run/search entry points.
