# APIs, AI and cost
Inventory internal endpoints, external hosts, SDKs, model names where non-sensitive, request sites, environment variable names only. Separate configured vs used vs runtime verified. Inspect timeout, retry, limits, idempotency and failure paths. For AI review prompt/data boundaries, model routing, response validation, token budgets and spend caps. Estimate cost only with verified prices and explicit workload units; otherwise provide formula and needed inputs. Avoid sending requests, invoking paid services or exposing keys without authorization.

Use inventory.feature_api_candidates to locate potential API calls, timeout, retry, quota and validation markers. Never infer a provider pricing plan or actual calls from these markers. For explicitly supplied rates in the same currency per million tokens:
`python <skill-dir>/scripts/sentinel.py cost --requests 1000 --input-tokens 1000 --output-tokens 500 --input-rate 2 --output-rate 4`
This illustrative case estimates 4 currency units, not a current provider quote. Include retries, caching, image/audio/storage charges and rate dates separately.
