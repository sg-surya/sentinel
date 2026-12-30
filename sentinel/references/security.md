# Security and identity

Use redacted source evidence and inventory metadata to review server-side permission checks, tenant boundaries, request validation, policies, session protections and relevant headers. A guard marker is not proof of enforcement. Test allowed and denied roles only in explicitly authorized disposable fixtures.

## Credential handling

Credential detection is a deterministic scanner task, not an agent reading task. Use only the scanner's counts, category, file path and line metadata for possible secret literals. Never open a flagged line to inspect or confirm a credential value. Never read credential files, environment values, private keys or authentication tokens into model context. Do not display, copy, validate against a provider, or reconstruct credential material. The bundled bounded redacted inspector is for reviewing non-credential code; its masking is heuristic and not a guarantee. Keep secret candidates suspected unless independently validated by a suitable authorized scanner or human without revealing values. Recommend secure configuration review; rotation if an actual exposure is confirmed by the owner. Dependency advisories remain NOT_VERIFIED until a suitable approved check runs. Do not probe production.

References: OWASP ASVS https://asvs.owasp.org/ and OWASP Top 10 https://owasp.org/Top10/.
