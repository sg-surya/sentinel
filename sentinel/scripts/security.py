"""Bounded static security review cues; never emit matched source or values."""
import re
from collections import Counter

RULES = {
    'secret_literal': r'''(?i)\b(?:api[_-]?key|client[_-]?secret|password|access[_-]?token|private[_-]?key)\s*[:=]\s*["'][^"'\s]{8,}["']''',
    'html_injection_sink': r'\bdangerouslySetInnerHTML\b|\.innerHTML\s*=',
    'dynamic_execution': r'\b(?:eval|exec|new Function)\s*\(',
    'raw_query_candidate': r'\b(?:query|execute|\$queryRawUnsafe)\s*\(',
    'auth_guard_marker': r'(?i)\b(?:requireAuth|authenticate|verifyToken|isAuthenticated|authorize|authMiddleware|jwt\.verify)\b',
    'authorization_marker': r'(?i)\b(?:tenantId|ownerId|roleCheck|hasPermission|isAdmin|row.level.security)\b',
    'request_protection_marker': r'(?i)\b(?:csrf|helmet|rateLimit|rateLimiter|cors|sanitize|zod|sameSite|httpOnly)\b',
    'insecure_cookie_candidate': r'(?i)\b(?:httpOnly|secure)\s*:\s*false\b',
    'client_storage_marker': r'\b(?:localStorage|sessionStorage)\.(?:setItem|getItem)\s*\(',
}
COMPILED = {k: re.compile(v) for k, v in RULES.items()}

class Security:
    def __init__(self):
        self.counts = Counter()
        self.candidates = []
    def inspect(self, path, source):
        for line, text in enumerate(source.splitlines(), 1):
            for kind, pattern in COMPILED.items():
                if pattern.search(text):
                    self.counts[kind] += 1
                    if len(self.candidates) < 1000:
                        self.candidates.append({'kind': kind, 'path': path, 'line': line})
    def finalize(self, inventory):
        return {'counts': dict(self.counts), 'candidates': self.candidates,
                'omitted_candidates': sum(self.counts.values()) - len(self.candidates),
                'dependency_advisories': 'NOT_VERIFIED',
                'limitations': ['Pattern matches are review cues, not vulnerabilities or proof of protection.',
                                'No active requests, dependency lookup, secret values, runtime identity or tenant isolation verification.']}
