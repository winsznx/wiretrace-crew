# Wiretrace for Kiro Crew

A Kiro Crew app that lets Conductor workers investigate MCP integration failures recorded by [Wiretrace](https://github.com/winsznx/wiretrace).

Wiretrace runs the same read-only MCP probe through the official MCP SDK and the real Kiro CLI, and records where they diverge. This app hands that evidence to Crew. Protocol, environment, reduction and verification workers propose experiments through scoped tools, and Wiretrace runs those experiments under the limits the operator approved. Workers can propose. They cannot approve, apply or execute.

Verified with Kiro Crew 0.14.1 and Kiro CLI 3.8.1 on macOS.

## Install

```bash
kirocrew app install https://github.com/winsznx/wiretrace-crew.git --ref main
```

Open the Crew dashboard, go to **App Store → Installed → Wiretrace** and enable it. Crew asks you to trust a third-party app before it runs the app's backend and MCP server.

The gateway installs the Python dependencies from `requirements.txt` (`mcp==2.3.0`, `httpx`). The UI bundle in `ui/dist/` is committed, as Crew requires; rebuild it with `cd ui && pnpm install && pnpm build`.

## Pair with Wiretrace

1. Start Wiretrace locally (see its [setup guide](https://github.com/winsznx/wiretrace/blob/main/docs/setup.md)).
2. In Wiretrace, open **Setup** and select **Create Crew pairing token**.
3. In Crew, open **Wiretrace**, paste the token and select **Pair**.

## Use it

- **Investigate.** Pick a run with a stable target failure and select **Investigate in Conductor**, or use the Command Bar entry **Investigate with Wiretrace**. The conductor follows the `wiretrace-investigation` skill: it links the session, delegates to the workers, polls experiment results, replans once and reports. Approve experiments on the Wiretrace run page first.
- **Monitor.** For a saved Wiretrace monitor, select **Set up a Bot schedule**. The Bot calls `run_saved_probe` with the monitor's scope hash while the Crew gateway runs. To let the included hourly job run unattended, approve its tools with `kirocrew cron update <job id> --approval-mode auto`, then resume it. Its agent can only use this app's tools.

## What is in this repository

```
app.json                    manifest
server/wiretrace_mcp.py     MCP tools (official MCP Python SDK)
server/wiretrace_link.py    pairing state and the Wiretrace API client
backend/server.py           loopback backend; verifies the gateway's v2 proxy signature
agents/                     four investigation workers and the monitor agent, limited to @wiretrace:wiretrace
skills/                     the conductor's investigation skill
ui/                         the app page (React, built with esbuild, host modules external)
```

## Security

- The pairing credential is stored in the app's data folder with mode 600, and that folder is listed in `agentReadOnlyDirs`.
- The backend rejects any request without a valid, unreplayed `X-KiroCrew-Proxy-V2` signature, except `/health`.
- Every tool reaches only the paired workspace. Evidence from servers under test is labeled untrusted.

See [SECURITY.md](SECURITY.md).

## License

MIT
