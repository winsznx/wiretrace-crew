---
inclusion: always
---

# Wiretrace Crew app rules

- Agents propose. Nothing in this app approves, applies or executes. Approval lives in Wiretrace, with the operator.
- Every MCP tool returns bounded data from the paired workspace and labels server output as untrusted.
- The backend verifies the gateway's `X-KiroCrew-Proxy-V2` signature and nonce on every route except `/health`.
- React, `@kirocrew/app-sdk` and lucide-react come from the host import map. Never bundle them.
- Match Kiro Crew's documented manifest fields. Verify behavior against the installed gateway, not against assumptions.
- No em dashes in UI copy.
