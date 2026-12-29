import { useCallback, useEffect, useState } from "react";
import { Crosshair, FlaskConical, RefreshCw } from "lucide-react";

import { SeverityBadge } from "@/components/ui/EventBadges";
import { Panel } from "@/components/ui/Panel";
import { useToast } from "@/components/ui/Toast";
import { useAuth } from "@/lib/auth";
import { api } from "@/lib/api";
import type { AttackPage, WebOverview } from "@/types";

const TECHNIQUES = [
  { value: "sqli", label: "SQL injection", description: "Tainted search/product parameters (`' or 1=1`)" },
  { value: "xss", label: "Reflected XSS", description: "Raw `<script>` payload reflected unescaped" },
  { value: "path_traversal", label: "Path traversal", description: "Encoded `..%2f` file-disclosure probes" },
  { value: "web_probe", label: "Endpoint probing", description: "Sweep of admin / backup / dotfiles paths" },
];

const inputClass =
  "w-full rounded-md border border-edge bg-panel-2 px-3 py-1.5 text-sm text-ink outline-none focus:border-accent/60";

/** Web security lab: simulate OWASP-style attacks and watch detections fire (Phase 9). */
export function WebSecurity() {
  const { state } = useAuth();
  const canWrite = state.status === "authenticated" && state.user.permissions.includes("events:write");
  const [overview, setOverview] = useState<WebOverview | null>(null);
  const [loaded, setLoaded] = useState(false);

  const load = useCallback(async () => {
    try {
      setOverview(await api.webSecurity.overview());
    } catch {
      setOverview(null);
    } finally {
      setLoaded(true);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  return (
    <div className="space-y-6">
      <div className="flex items-start justify-between">
        <div>
          <h1 className="text-xl font-semibold text-ink">Web Security</h1>
          <p className="mt-1 text-sm text-muted">
            OWASP-style attack lab — simulate a technique and watch the detection engine fire.
          </p>
        </div>
        {canWrite && (
          <button type="button" onClick={() => void load()}
            className="flex items-center gap-1.5 rounded-md border border-edge px-3 py-1.5 text-sm text-muted hover:text-ink hover:bg-panel-2">
            <RefreshCw className="h-3.5 w-3.5" />
            Refresh
          </button>
        )}
      </div>

      {!loaded && <div className="text-sm text-faint">Loading web telemetry…</div>}
      {loaded && overview === null && (
        <div className="rounded-md border border-danger/40 bg-danger/5 px-4 py-3 text-sm text-danger">
          Unable to load web security overview — check that the backend is running and events are ingested.
        </div>
      )}

      {overview && (
        <>
          <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
            <StatCard label="Attacks (24h)" value={overview.attacks_total.toLocaleString()} />
            <StatCard label="All-time attacks" value={overview.attacks_all_time.toLocaleString()} />
            <StatCard label="Detections fired" value={overview.detections.reduce((sum, item) => sum + item.count, 0)} />
            <StatCard label="High / critical (24h)" value={overview.severity_counts
              .filter((item) => item.severity === "high" || item.severity === "critical")
              .reduce((sum, item) => sum + item.count, 0)} />
          </div>

          <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
            <Panel title="Techniques (MITRE)" subtitle="attack events by technique">
              <BarBreakdown rows={overview.technique_counts.map((row) => ({ label: row.technique, count: row.count }))} />
            </Panel>
            <Panel title="Event types" subtitle="request vs probe mix">
              <BarBreakdown rows={overview.event_type_counts.map((row) => ({ label: row.event_type, count: row.count }))} />
            </Panel>
            <Panel title="Detections" subtitle="web rules that fired in the window">
              {overview.detections.length === 0 ? (
                <div className="text-sm text-faint">No web rule matches yet — run a lab scenario.</div>
              ) : (
                <ul className="divide-y divide-edge/60">
                  {overview.detections.map((detection) => (
                    <li key={detection.rule_id} className="flex items-center justify-between gap-2 py-1.5">
                      <div className="min-w-0">
                        <div className="font-mono text-xs text-accent">{detection.rule_id}</div>
                        <div className="truncate text-xs text-ink" title={detection.rule_name}>{detection.rule_name}</div>
                      </div>
                      <span className="rounded border border-edge bg-panel-2 px-1.5 py-0.5 text-xs font-semibold text-ink">
                        {detection.count}
                      </span>
                    </li>
                  ))}
                </ul>
              )}
            </Panel>
          </div>
        </>
      )}

      {canWrite && <SimulatePanel onDone={load} />}

      <AttackTable />
    </div>
  );
}

function StatCard({ label, value }: { label: string; value: string | number }) {
  return (
    <div className="rounded-md border border-edge bg-panel-1 p-3">
      <div className="text-[10px] font-semibold uppercase tracking-wide text-faint">{label}</div>
      <div className="mt-1 text-xl font-semibold text-ink">{value}</div>
    </div>
  );
}

function BarBreakdown({ rows }: { rows: { label: string; count: number }[] }) {
  const max = Math.max(...rows.map((row) => row.count), 1);
  if (rows.length === 0) return <div className="text-sm text-faint">No data yet.</div>;
  return (
    <ul className="space-y-1.5">
      {rows.map((row, index) => (
        <li key={index} className="flex items-center gap-2">
          <span className="w-16 truncate font-mono text-xs text-muted" title={row.label}>{row.label}</span>
          <div className="h-2 flex-1 overflow-hidden rounded bg-panel-2">
            <div className="h-full rounded bg-accent/60" style={{ width: `${(row.count / max) * 100}%` }} />
          </div>
          <span className="w-10 text-right text-xs font-semibold text-ink">{row.count}</span>
        </li>
      ))}
    </ul>
  );
}

function SimulatePanel({ onDone }: { onDone: () => void }) {
  const { toast } = useToast();
  const [technique, setTechnique] = useState("sqli");
  const [targetUrl, setTargetUrl] = useState("http://lab.hacks.local/app");
  const [sourceIp, setSourceIp] = useState("198.51.100.23");
  const [running, setRunning] = useState(false);

  const submit = async () => {
    setRunning(true);
    try {
      const result = await api.webSecurity.simulate({
        technique,
        target_url: targetUrl.trim(),
        source_ip: sourceIp.trim(),
      });
      toast(`${result.ingested} attack events ingested for ${technique}.`, "success");
      onDone();
    } catch (err) {
      toast(err instanceof Error ? err.message : "Simulation failed.", "error");
    } finally {
      setRunning(false);
    }
  };

  const activeTechnique = TECHNIQUES.find((entry) => entry.value === technique);

  return (
    <Panel title="Simulate an attack" subtitle="generates a warm-up request plus attack traffic through the normal pipeline">
      <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
        <label className="flex flex-col gap-1 text-xs text-muted">
          Technique
          <select value={technique} onChange={(e) => setTechnique(e.target.value)}
            className="rounded-md border border-edge bg-panel-2 px-2 py-1.5 text-sm text-ink outline-none">
            {TECHNIQUES.map((entry) => <option key={entry.value} value={entry.value}>{entry.label}</option>)}
          </select>
        </label>
        <label className="flex flex-col gap-1 text-xs text-muted">
          Target URL
          <input value={targetUrl} onChange={(e) => setTargetUrl(e.target.value)} className={inputClass} />
        </label>
        <label className="flex flex-col gap-1 text-xs text-muted">
          Source IP (attacker)
          <input value={sourceIp} onChange={(e) => setSourceIp(e.target.value)} className={inputClass} />
        </label>
      </div>
      <div className="mt-3 flex items-center justify-between gap-3">
        <p className="text-xs text-muted">{activeTechnique?.description}</p>
        <button type="button" onClick={() => void submit()} disabled={running}
          className="flex items-center gap-1.5 rounded-md bg-accent px-3 py-1.5 text-sm font-semibold text-abyss hover:opacity-90 disabled:opacity-40">
          <FlaskConical className="h-3.5 w-3.5" />
          {running ? "Attacking…" : "Run scenario"}
        </button>
      </div>
    </Panel>
  );
}

function AttackTable() {
  const [data, setData] = useState<AttackPage | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [severity, setSeverity] = useState("");
  const [technique, setTechnique] = useState("");
  const [q, setQ] = useState("");

  const load = useCallback(async () => {
    try {
      setData(await api.webSecurity.attacks({ severity, technique, q, page: 1, page_size: 50 }));
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load attacks.");
    }
  }, [severity, technique, q]);

  useEffect(() => {
    void load();
  }, [load]);

  return (
    <Panel title="Attack traffic" subtitle={data ? `${data.total} web events` : undefined}>
      {error && (
        <div className="mb-3 rounded-md border border-danger/40 bg-danger/5 px-4 py-3 text-sm text-danger">{error}</div>
      )}

      <div className="mb-3 flex flex-wrap items-center gap-3">
        <label className="flex items-center gap-2 text-xs text-muted">
          Severity
          <select value={severity} onChange={(e) => setSeverity(e.target.value)}
            className="rounded-md border border-edge bg-panel-2 px-2 py-1 text-sm text-ink outline-none">
            <option value="">All</option>
            {["info", "low", "medium", "high", "critical"].map((option) => <option key={option} value={option}>{option}</option>)}
          </select>
        </label>
        <label className="flex items-center gap-2 text-xs text-muted">
          Technique
          <input value={technique} onChange={(e) => setTechnique(e.target.value)} placeholder="T1190"
            className={`${inputClass} w-32`} />
        </label>
        <label className="flex items-center gap-2 text-xs text-muted">
          Search
          <input value={q} onChange={(e) => setQ(e.target.value)} placeholder="url / message / IP"
            className={`${inputClass} w-56`} />
        </label>
      </div>

      <div className="overflow-x-auto">
        <table className="w-full text-left text-sm">
          <thead>
            <tr className="border-b border-edge text-xs uppercase tracking-wider text-muted">
              <th className="px-3 py-2 font-medium">When</th>
              <th className="px-3 py-2 font-medium">Source</th>
              <th className="px-3 py-2 font-medium">Method / Event</th>
              <th className="px-3 py-2 font-medium">URL</th>
              <th className="px-3 py-2 font-medium">Severity</th>
              <th className="px-3 py-2 font-medium">Technique</th>
            </tr>
          </thead>
          <tbody>
            {(data?.items ?? []).map((event) => (
              <tr key={event.id} className="border-b border-edge/60">
                <td className="px-3 py-2 whitespace-nowrap font-mono text-xs text-faint">
                  {new Date(event.timestamp).toISOString().slice(0, 19)}
                </td>
                <td className="px-3 py-2 font-mono text-xs text-muted">{event.source_ip ?? "—"}</td>
                <td className="px-3 py-2 font-mono text-xs text-muted">{event.event_type ?? "web_request"}</td>
                <td className="px-3 py-2 max-w-80 truncate font-mono text-xs text-muted" title={event.url ?? undefined}>
                  {event.url ?? "—"}
                </td>
                <td className="px-3 py-2"><SeverityBadge severity={event.severity} /></td>
                <td className="px-3 py-2">
                  {event.mitre_technique ? (
                    <span className="inline-flex items-center gap-1 rounded border border-edge bg-panel-2 px-1.5 py-0.5 font-mono text-[10px] text-muted">
                      <Crosshair className="h-2.5 w-2.5" />
                      {event.mitre_technique}
                    </span>
                  ) : (
                    <span className="text-xs text-faint">—</span>
                  )}
                </td>
              </tr>
            ))}
            {data && data.items.length === 0 && (
              <tr>
                <td colSpan={6} className="px-3 py-8 text-center text-sm text-faint">
                  No web events yet — run a lab scenario to generate attack traffic.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </Panel>
  );
}