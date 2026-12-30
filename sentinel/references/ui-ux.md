# UI/UX and accessibility
Use available authorized browser tooling for public and protected route coverage. Check representative desktop/tablet/mobile viewports (1440/768/375 pixels), navigation links, forms, loading/error/empty/success states, layout overflow, keyboard operation, visible focus, labels and contrast. Record actual browser/device, route, screenshot reference and console errors. Optional axe-core flags candidates, not full WCAG conformance. If runtime unavailable, explicitly label static review. Do not redesign during audit.

### Optional local browser probe
After explicit permission and starting a disposable local test application, use:
`python <skill-dir>/scripts/sentinel.py browser --root <project> --url http://127.0.0.1:8000/ --authorized-local`
Requires an already installed recent Playwright Python package and Chromium (optional --executable). It measures two viewports, HTTP status, horizontal overflow, missing alt and local timing. No automatic installation, sign-in, clicks or form submission. Requests outside the exact loopback origin, requests with query strings, non-GET/HEAD and WebSockets are blocked. GET can still mutate state; never use live data. Record sanitized output as runtime evidence, not automatic PASS.
