"""Optional read-only-style browser probe for explicitly authorized local test apps.

GET/HEAD can still have server side effects. Use only disposable data.
"""
import re
from urllib.parse import urlsplit
from collections import Counter

def origin(url):
    p=urlsplit(url)
    if p.scheme not in ('http','https') or p.hostname not in ('127.0.0.1','localhost','::1') or p.username or p.password or p.query or p.fragment:
        raise ValueError('Use an explicit loopback HTTP(S) URL without credentials, query or fragment')
    return p.scheme,p.hostname,p.port or (443 if p.scheme=='https' else 80)

def probe(url, executable=None):
    target=origin(url)
    from playwright.sync_api import sync_playwright
    results=[]
    with sync_playwright() as pw:
        args={'headless':True}
        if executable: args['executable_path']=executable
        browser=pw.chromium.launch(**args)
        try:
            for width,height in [(360,800),(1280,800)]:
                context=browser.new_context(viewport={'width':width,'height':height},service_workers='block',accept_downloads=False)
                blocked=Counter(); errors=Counter()
                def guard(route):
                    try: allowed=origin(route.request.url)==target
                    except ValueError: allowed=False
                    if not allowed or route.request.method not in ('GET','HEAD'):
                        blocked['requests']+=1; route.abort()
                    else:
                        # Never follow redirects: they may change origin without a second routing callback.
                        try:
                            response=route.fetch(max_redirects=0,timeout=10000)
                            if 300 <= response.status < 400:
                                blocked['requests']+=1; route.abort()
                            else: route.fulfill(response=response)
                        except Exception:
                            blocked['requests']+=1; route.abort()
                context.route('**/*',guard)
                if not hasattr(context,'route_web_socket'):
                    raise RuntimeError('Playwright with WebSocket routing is required')
                context.route_web_socket('**/*',lambda ws: ws.close())
                page=context.new_page()
                page.on('pageerror',lambda _: errors.update(['page_errors']))
                page.on('console',lambda msg: errors.update(['console_errors']) if msg.type=='error' else None)
                try:
                    response=page.goto(url,wait_until='load',timeout=15000)
                    metrics=page.evaluate("""() => ({
                      horizontal_overflow: document.documentElement.scrollWidth > innerWidth,
                      images_missing_alt: [...document.images].filter(x=>!x.hasAttribute('alt')).length,
                      navigation_ms: Math.round(performance.getEntriesByType('navigation')[0]?.duration || 0)
                    })""")
                    results.append({'width':width,'height':height,'http_status':response.status if response else None,
                                    **metrics,**dict(errors),'blocked_requests':blocked['requests']})
                finally: context.close()
        finally: browser.close()
    return {'measurements':results,'scope':'Single explicitly authorized loopback page; no interaction, external requests or authentication.',
            'limitations':['Local synthetic timings, not Core Web Vitals or production latency. GET may have side effects. Use disposable local data.','Query-bearing requests and redirects blocked; no accessibility conformance claim.']}

class WebSignals:
    def __init__(self): self.counts=Counter(); self.candidates=[]
    def inspect(self,path,source):
        patterns={'image_missing_alt_candidate':r'<img\b(?![^>]*\balt\s*=)[^>]*>',
                  'unlabelled_input_candidate':r'<input\b(?![^>]*(?:aria-label|aria-labelledby|id)\s*=)[^>]*>',
                  'loading_marker':r'\b(?:isLoading|Suspense|loadingState)\b',
                  'error_marker':r'\b(?:ErrorBoundary|errorState|catch)\b',
                  'lazy_loading_marker':r'\b(?:React\.lazy|loading=["\']lazy|import\s*\()'}
        for kind,pattern in patterns.items():
            for match in re.finditer(pattern,source,re.I):
                self.counts[kind]+=1
                if len(self.candidates)<1000:
                    self.candidates.append({'kind':kind,'path':path,'line':source.count('\n',0,match.start())+1})
    def finalize(self):
        return {'counts':dict(self.counts),'candidates':self.candidates,
                'omitted_candidates':sum(self.counts.values())-len(self.candidates),
                'limitations':['Static heuristic candidates; component semantics, responsive layout and performance require runtime evidence.']}
