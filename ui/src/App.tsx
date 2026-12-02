import { useCallback, useEffect, useState } from "react";
import { useAppApi, useChatLauncher, useNotify } from "@kirocrew/app-sdk";
import { Badge, Btn, Card, CardTitle, EmptyState, ErrorNotice, Input, PageHeader } from "@kirocrew/app-sdk/ui";

const BASE = "/apps/wiretrace/api";

type Status = { paired: boolean; message?: string; api_base?: string; workspace_id?: string; error?: string };
type Investigation = {
  id: string;
  state: string;
  outcome: string | null;
  scenario_id: string | null;
  scenario_label: string;
  summary: string;
  failure_signature: { stage: string; failure_class: string } | null;
  first_divergence: { stage: string; explanation: string } | null;
  crew_session_id: string | null;
  created_at: string;
};
type Detail = Investigation & { experiments_approved: boolean; probe: { tool: string } };
type Monitor = { id: string; name: string; status: string; schedule: string; scope_hash: string; next_due_at: string | null; last_outcome: string | null; native_bot_id: string | null };

const OUTCOME: Record<string, string> = {
  failure_reproduced: "Failure reproduced",
  both_passed: "Both clients passed",
  both_failed: "Both clients failed",
  client_divergence: "Client divergence",
  inconclusive: "Inconclusive",
  repair_verified: "Repair verified",
  cancelled: "Cancelled",
};

function outcomeVariant(o: string | null): "ok" | "err" | "warn" | "muted" {
  if (o === "both_passed" || o === "repair_verified") return "ok";
  if (o === "failure_reproduced" || o === "both_failed" || o === "client_divergence") return "err";
  if (o === "inconclusive") return "warn";
  return "muted";
}

function message(e: unknown): string {
  if (e && typeof e === "object" && "message" in e) return String((e as { message: unknown }).message);
  return "Request failed";
}

function Pairing({ onPaired }: { onPaired: () => void }) {
  const api = useAppApi();
  const notify = useNotify();
  const [apiBase, setApiBase] = useState("http://127.0.0.1:8000");
  const [token, setToken] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  return (
    <Card>
      <CardTitle>Connect to your local Wiretrace runner.</CardTitle>
      <p className="text-sm text-muted" style={{ marginBottom: 12 }}>
        In Wiretrace, open Setup and select Create Crew pairing token. Paste it here. The token is single use. This app can read redacted evidence and propose experiments in that workspace. It cannot approve, apply or run anything.
      </p>
      <form
        onSubmit={async (e) => {
          e.preventDefault();
          setBusy(true);
          setError(null);
          try {
            await api.post(`${BASE}/pair`, { api_base: apiBase, pairing_token: token.trim() });
            notify("Paired with Wiretrace.", { type: "success" });
            onPaired();
          } catch (err) {
            setError(message(err));
          } finally {
            setBusy(false);
          }
        }}
        style={{ display: "grid", gap: 10, maxWidth: 520 }}
      >
        <label className="text-sm">
          Wiretrace API URL
          <Input value={apiBase} onChange={(e) => setApiBase(e.target.value)} />
        </label>
        <label className="text-sm">
          Pairing token
          <Input value={token} onChange={(e) => setToken(e.target.value)} placeholder="wtp_…" />
        </label>
        {error ? <ErrorNotice message={error} /> : null}
        <div>
          <Btn type="submit" disabled={busy || !token.trim()}>{busy ? "Pairing…" : "Pair"}</Btn>
        </div>
      </form>
    </Card>
  );
}

function InvestigationPanel({ id, onLinked }: { id: string; onLinked: () => void }) {
  const api = useAppApi();
  const { openChat } = useChatLauncher();
  const [detail, setDetail] = useState<Detail | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let alive = true;
    api
      .get<Detail>(`${BASE}/investigations/${id}`)
      .then((d) => alive && setDetail(d))
      .catch((e) => alive && setError(message(e)));
    return () => {
      alive = false;
    };
  }, [api, id]);

  if (error) return <ErrorNotice message={error} />;
  if (!detail) return <p className="text-sm text-muted">Loading investigation…</p>;
  const canInvestigate = !!detail.failure_signature && ["baseline_complete", "awaiting_repair_approval"].includes(detail.state);
  return (
    <Card>
      <CardTitle>
        {detail.scenario_id ?? detail.probe.tool} <Badge variant={outcomeVariant(detail.outcome)}>{OUTCOME[detail.outcome ?? ""] ?? detail.state}</Badge>
      </CardTitle>
      <p className="text-sm" style={{ margin: "6px 0" }}>{detail.summary || "No result yet."}</p>
      {detail.first_divergence ? <p className="text-sm text-muted">First divergence at {detail.first_divergence.stage}. {detail.first_divergence.explanation}</p> : null}
      {detail.scenario_label === "controlled" ? <p className="text-sm text-muted">Controlled test scenario. Not evidence that a historical defect still exists.</p> : null}
      <div style={{ display: "flex", gap: 8, alignItems: "center", marginTop: 12, flexWrap: "wrap" }}>
        <Btn
          disabled={!canInvestigate}
          onClick={() => {
            openChat({
              message: `Use the wiretrace-investigation skill to investigate Wiretrace run ${detail.id}.`,
              autoSend: true,
            });
            onLinked();
          }}
        >
          Investigate in Conductor
        </Btn>
        {!detail.experiments_approved && canInvestigate ? (
          <span className="text-sm text-muted">Approve experiments on the Wiretrace run page first. Workers cannot approve them.</span>
        ) : null}
        {!canInvestigate ? <span className="text-sm text-muted">Available after a stable target failure.</span> : null}
      </div>
      <p className="text-sm text-muted" style={{ marginTop: 10 }}>
        {detail.crew_session_id ? `Investigation linked to Crew session ${detail.crew_session_id}.` : "Not linked to a Crew session yet. The conductor links it when it starts."}
      </p>
    </Card>
  );
}

function Monitors() {
  const api = useAppApi();
  const { openChat } = useChatLauncher();
  const [monitors, setMonitors] = useState<Monitor[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => {
    api.get<Monitor[]>(`${BASE}/monitors`).then(setMonitors).catch((e) => setError(message(e)));
  }, [api]);
  if (error) return <ErrorNotice message={error} />;
  if (!monitors) return null;
  return (
    <Card>
      <CardTitle>Regression monitors</CardTitle>
      {monitors.length === 0 ? (
        <p className="text-sm text-muted">No regression monitors. Save an approved probe in Wiretrace to create one.</p>
      ) : (
        <ul style={{ display: "grid", gap: 10, marginTop: 8 }}>
          {monitors.map((m) => (
            <li key={m.id} className="text-sm">
              <strong>{m.name}</strong> <Badge variant={m.status === "active" ? "ok" : m.status === "blocked" ? "err" : "warn"}>{m.status}</Badge>
              <div className="text-muted">
                {m.schedule} · last {m.last_outcome ?? "not run"} · {m.native_bot_id ? `Bot ${m.native_bot_id}` : "no Bot linked"}
              </div>
              <div style={{ marginTop: 6 }}>
                <Btn
                  disabled={m.status !== "active"}
                  onClick={() =>
                    openChat({
                      message:
                        `Create a bot named Wiretrace Monitor with the goal of keeping Wiretrace monitor ${m.id} checked. ` +
                        `Add a custom schedule every hour that calls the wiretrace run_saved_probe tool with monitor_id ${m.id}, ` +
                        `scope_hash ${m.scope_hash}, bot_id "Wiretrace Monitor" and schedule_instance "${m.id}:<UTC date and hour>", then reports the result.`,
                      autoSend: false,
                    })
                  }
                >
                  Set up a Bot schedule
                </Btn>
              </div>
            </li>
          ))}
        </ul>
      )}
      <p className="text-sm text-muted" style={{ marginTop: 10 }}>Bots run only while your Crew gateway is running. A missed schedule is not a passing check.</p>
    </Card>
  );
}

export default function WiretracePage() {
  const api = useAppApi();
  const [status, setStatus] = useState<Status | null>(null);
  const [runs, setRuns] = useState<Investigation[]>([]);
  const [selected, setSelected] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    try {
      const s = await api.get<Status>(`${BASE}/status`);
      setStatus(s);
      if (s.paired && !s.error) setRuns(await api.get<Investigation[]>(`${BASE}/investigations`));
    } catch (e) {
      setError(message(e));
    }
  }, [api]);

  useEffect(() => {
    void load();
  }, [load]);

  return (
    <>
      <PageHeader
        title="Wiretrace"
        subtitle="Investigate MCP integration failures with Conductor workers. Wiretrace runs every experiment under the limits you approved."
        actions={status?.paired ? <Btn onClick={() => void load()}>Refresh</Btn> : undefined}
      />
      <div style={{ padding: "0 24px 32px", display: "grid", gap: 14 }}>
        {error ? <ErrorNotice message={error} /> : null}
        {!status ? <p className="text-sm text-muted">Checking the Wiretrace connection…</p> : null}
        {status && !status.paired ? <Pairing onPaired={() => void load()} /> : null}
        {status?.paired && status.error ? <ErrorNotice title="Wiretrace is not reachable" message={`${status.error}. Start Wiretrace at ${status.api_base} and refresh.`} /> : null}
        {status?.paired && !status.error ? (
          <>
            <Card>
              <CardTitle>Investigations</CardTitle>
              {runs.length === 0 ? (
                <EmptyState title="No investigations yet" subtitle="Run an example or a probe in Wiretrace, then come back here." />
              ) : (
                <ul style={{ display: "grid", gap: 4, marginTop: 8 }}>
                  {runs.map((r) => (
                    <li key={r.id}>
                      <button type="button" onClick={() => setSelected(r.id)} className="text-sm" style={{ textAlign: "left", width: "100%", padding: "6px 4px", fontWeight: selected === r.id ? 600 : 400 }}>
                        {r.scenario_id ?? r.id.slice(0, 8)} <Badge variant={outcomeVariant(r.outcome)}>{OUTCOME[r.outcome ?? ""] ?? r.state}</Badge>
                        <span className="text-muted"> {new Date(r.created_at).toLocaleString()}</span>
                      </button>
                    </li>
                  ))}
                </ul>
              )}
            </Card>
            {selected ? <InvestigationPanel key={selected} id={selected} onLinked={() => void load()} /> : null}
            <Monitors />
          </>
        ) : null}
      </div>
    </>
  );
}
