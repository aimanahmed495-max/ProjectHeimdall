# WCAG accessibility audit

Automated audit of the live operations console login page.

| Item | Value |
|---|---|
| Tool | Lighthouse 13.5.0 (Chrome DevTools), Chromium 158.0.0.0 |
| Mode | Desktop emulation, single page session, initial page load |
| URL tested | https://heimdall.aimanahmed.page (login screen, logged out) |
| Captured | 2026-12-03 11:28 PM CST |
| Category | Accessibility only |

## Result

- **Accessibility score: 100**
- Passed audits: 17
- Not applicable: 46
- Failed audits: none reported
- Additional items Lighthouse lists for manual checking: 10 (keyboard focusability, interactive element purpose and state, logical tab order, visual order follows DOM order, no focus trap, focus moves to new content, HTML5 landmarks, offscreen content hidden from assistive technology, custom control labels, custom control ARIA roles)

Evidence: [screenshots/lighthouse-accessibility-login.png](screenshots/lighthouse-accessibility-login.png)

## Limits of this audit

- Lighthouse is automated and detects only a subset of WCAG issues. A score of 100 does not certify conformance.
- Only the logged-out login screen was tested. The authenticated dashboard views were not audited.
- The 10 manual-check items above were **not** performed by hand.
- No second tool (for example axe) was run.
