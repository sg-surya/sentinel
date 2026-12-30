"""Feature and integration evidence cues without source literals or external calls."""
import re
from collections import Counter
from decimal import Decimal, InvalidOperation

RULES={
    'placeholder_candidate':r'(?i)\b(?:TODO|FIXME|not implemented|coming soon|mockData|dummyData|fakeData)\b',
    'synthetic_delay_candidate':r'\bsetTimeout\s*\(',
    'request_candidate':r'\b(?:fetch|axios\.(?:get|post|put|patch|delete)|requests\.(?:get|post)|httpx\.(?:get|post))\s*\(',
    'timeout_marker':r'\b(?:AbortController|AbortSignal\.timeout|timeout)\b',
    'retry_marker':r'(?i)\b(?:retry|retries|backoff|maxRetries)\b',
    'response_validation_marker':r'\b(?:safeParse|response\.ok|raise_for_status|validateResponse)\b',
    'ai_call_candidate':r'\b(?:chat\.completions\.create|responses\.create|generateContent|messages\.create)\s*\(',
    'quota_marker':r'(?i)\b(?:max_tokens|max_output_tokens|quota|rateLimit|tokenBudget)\b',
    'persistence_marker':r'\b(?:insert|upsert|create|save|setDoc|addDoc)\s*\(',
}
PATTERNS={k:re.compile(v) for k,v in RULES.items()}

class Features:
    def __init__(self): self.counts=Counter();self.candidates=[]
    def inspect(self,path,source):
        for line,data in enumerate(source.splitlines(),1):
            for kind,pattern in PATTERNS.items():
                if pattern.search(data):
                    self.counts[kind]+=1
                    if len(self.candidates)<1000:
                        self.candidates.append({'kind':kind,'path':path,'line':line})
    def finalize(self,inventory):
        return {'counts':dict(self.counts),'candidates':self.candidates,
                'omitted_candidates':sum(self.counts.values())-len(self.candidates),
                'provider_candidates':inventory.get('integration_details',[]),
                'limitations':['Markers do not establish feature behavior, request execution, response handling or actual spend.',
                               'No provider calls or price lookup. Confirm explicit user journeys and cost assumptions.']}

def estimated_token_cost(requests,input_tokens,output_tokens,input_rate,output_rate):
    """Estimate charges for supplied rates per million tokens, excluding all other charges."""
    try: values=[Decimal(str(i)) for i in (requests,input_tokens,output_tokens,input_rate,output_rate)]
    except InvalidOperation as exc: raise ValueError('Invalid cost assumptions') from exc
    if any(not x.is_finite() or x<0 or x>Decimal('1e15') for x in values):
        raise ValueError('Cost assumptions must be finite and within bounds')
    n,i,o,ri,ro=values
    if any(x!=x.to_integral_value() for x in (n,i,o)): raise ValueError('Counts must be integers')
    return n*(i*ri+o*ro)/Decimal(1000000)
