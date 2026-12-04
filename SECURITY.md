# Security policy

## Reporting a vulnerability

Please report vulnerabilities privately through GitHub's "Report a vulnerability" button on this
repository (Security tab). Do not open a public issue for a security problem. Include steps to
reproduce, the affected version or commit, and the impact you observed.

You can expect an acknowledgement within 3 days.

## Scope

This app reads evidence from a paired Wiretrace workspace and lets agents propose experiments and repairs. Issues that matter most:

- an agent or tool approving, applying or executing something through this app
- the pairing credential reaching an agent prompt, a log or the browser
- a request reaching the backend without a valid, unreplayed gateway signature
- a tool reading evidence outside the paired workspace

Wiretrace's own boundaries are described in its [security guide](https://github.com/winsznx/wiretrace/blob/main/docs/security.md).
