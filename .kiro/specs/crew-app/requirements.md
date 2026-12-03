# Requirements: Wiretrace Crew app

1. WHEN the operator pairs the app with a one-time Wiretrace token THE app SHALL store the credential with mode 600 in its own data folder and never show it again.
2. THE app SHALL expose MCP tools to read an investigation, read redacted evidence, list allowed mutations, propose an experiment, read an experiment result, propose a repair, link a Crew session, list monitors and run a saved probe.
3. IF the operator has not approved experiments THEN a proposed experiment SHALL be refused by Wiretrace and the refusal SHALL reach the agent.
4. THE app SHALL start Conductor work through the host's chat launcher, seeded with the investigation ID.
5. THE backend SHALL reject any request without a valid, unreplayed gateway signature, except `/health`.
6. WHEN a Bot or cron calls `run_saved_probe` with a stale scope hash THE call SHALL be refused.
