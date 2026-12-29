import { useCallback, useEffect, useState } from "react";
import { RefreshCw } from "lucide-react";

import { SeverityBadge } from "@/components/ui/EventBadges";
import { Panel } from "@/components/ui/Panel";
import { useAuth } from "@/lib/auth";
import { api } from "@/lib/api";
import type { NetworkConnectionPage, NetworkOverview, NetworkAnomaly } from "@/types";

const PROTOCOLS = ["tcp", "udp", "icmp", "arp"];

const anomalySeverity: Record<string, string> = {
  medium: "bg-warning",
  low: "bg-faint",
  high: "bg-danger",
};

const inputClass =
  "w-full rounded-md border border-edge bg-panel-2 px-3 py-1.5 text-sm text-ink outline-none focus:border-accent/60";

/** Network: flow monitoring, top talkers, and derived anomalies (Phase 8). */
export function Network() {
  const { state } = useAuth();
  const canRead = state.status === "authenticated" && state.user.permissions.includes("network:read");
  const [overview, setOverview] = useState<NetworkOverview | null>(null);
  const [anomalies, setAnomalies] = useState<NetworkAnomaly[]>([]);
  const [loaded, setLoaded] = useState(false);

  const load = useCallback(async () => {
    try {
      const [overviewData, anomaliesData] = await Promise.all([api.network.overview(), api.network.anomalies()]);
      setOverview(overviewData);
      setAnomalies(anomaliesData);
    } catch {
      setOverview(null);
      setAnomalies([]);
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
          <h1 className="text-xl font-semibold text-ink">Network</h1>
          <p className="mt-1 text-sm text-muted">
            Flow monitoring, top talkers, and derived anomalies over the last 24h.
          </p>
        </div>
        {canRead && (
          <button type="button" onClick={() => void load()}
            className="flex items-center gap-1.5 rounded-md border border-edge px-3 py-1.5 text-sm text-muted hover:text-ink hover:bg-panel-2">
            <RefreshCw className="h-3.5 w-3.5" />
            Refresh
          </button>
        )}
      </div>

      {!loaded && <div className="text-sm text-faint">Loading network telemetry…</div>}
      {loaded && overview === null && (
        <div className="rounded-md border border-danger/40 bg-danger/5 px-4 py-3 text-sm text-danger">
          Unable to load network overview — check that events are being ingested.
        </div>
      )}

      {overview && (
        <>
          <div className="grid grid-cols-2 gap-3 md:grid-cols-6">
            <StatCard label="Flows (24h)" value={overview.flows_total.toLocaleString()} />
            <StatCard label="All-time flows" value={overview.flows_all_time.toLocaleString()} />
            <StatCard label="Bytes" value={formatBytes(overview.bytes_total)} />
            <StatCard label="Packets" value={overview.packets_total.toLocaleString()} />
            <StatCard label="Sources" value={overview.distinct_sources} />
            <StatCard label="Destinations" value={overview.distinct_destinations} />
          </div>

          <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
            <Panel title="Top talkers" subtitle="source → destination by flow count">
              <TalkerTable talkers={overview.top_connections} />
            </Panel>

            <Panel title="Protocols" subtitle="flow distribution by protocol">
              <BarBreakdown rows={overview.protocols.map((row) => ({ label: row.protocol, count: row.count }))} />
            </Panel>

            <Panel title="Top sources" subtitle="busiest source IPs">
              <BarBreakdown rows={overview.top_sources.map((row) => ({ label: row.source_ip ?? "?", count: row.count }))} />
            </Panel>
          </div>
        </>
      )}

      <Panel title="Anomalies" subtitle={anomalies.length > 0 ? `${anomalies.length} detections` : "no anomalies in window"}>
        {anomalies.length === 0 ? (
          <div className="text-sm text-faint">No network anomalies in the current window.</div>
        ) : (
          <ul className="divide-y divide-edge/60">
            {anomalies.map((anomaly, index) => (
              <li key={`${anomaly.kind}-${index}`} className="flex items-start gap-3 py-3">
                <span className={`mt-1 h-2.5 w-2.5 shrink-0 rounded-full ${anomalySeverity[anomaly.severity] ?? "bg-faint"}`} />
                <div className="min-w-0 flex-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="text-sm font-medium text-ink">{anomaly.title}</span>
                    <SeverityBadge severity={anomaly.severity} />
                    {anomaly.technique && (
                      <span className="rounded border border-edge bg-panel-2 px-1.5 py-0.5 font-mono text-[10px] text-muted">
                        {anomaly.technique}
                      </span>
                    )}
                  </div>
                  <p className="mt-1 text-xs text-muted">{anomaly.description}</p>
                </div>
              </li>
            ))}
          </ul>
        )}
      </Panel>

      <ConnectionsPanel />
    </div>
  );
}

function formatBytes(value: number): string {
  if (value >= 1e9) return `${(value / 1e9).toFixed(1)} GB`;
  if (value >= 1e6) return `${(value / 1e6).toFixed(1)} MB`;
  if (value >= 1e3) return `${(value / 1e3).toFixed(0)} KB`;
  return `${value} B`;
}

function StatCard({ label, value }: { label: string; value: string | number }) {
  return (
    <div className="rounded-md border border-edge bg-panel-1 p-3">
      <div className="text-[10px] font-semibold uppercase tracking-wide text-faint">{label}</div>
      <div className="mt-1 text-xl font-semibold text-ink">{value}</div>
    </div>
  );
}

function TalkerTable({ talkers }: { talkers: NetworkOverview["top_connections"] }) {
  if (talkers.length === 0) return <div className="text-sm text-faint">No observed flows yet.</div>;
  return (
    <ul className="divide-y divide-edge/60">
      {talkers.map((talker, index) => (
        <li key={index} className="flex items-center justify-between gap-2 py-1.5">
          <div className="min-w-0">
            <div className="truncate font-mono text-xs text-ink">{talker.source_ip} → {talker.destination_ip}</div>
            <div className="text-[10px] uppercase tracking-wide text-faint">{talker.protocol}</div>
          </div>
          <div className="text-sm font-semibold text-ink">{talker.count}</div>
        </li>
      ))}
    </ul>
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

function ConnectionsPanel() {
  const [data, setData] = useState<NetworkConnectionPage | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [protocol, setProtocol] = useState("");
  const [sourceIp, setSourceIp] = useState("");
  const [destinationIp, setDestinationIp] = useState("");
  const [onlyAnomalous, setOnlyAnomalous] = useState(false);

  const load = useCallback(async () => {
    try {
      setData(
        await api.network.connections({
          protocol,
          source_ip: sourceIp,
          destination_ip: destinationIp,
          only_anomalous: onlyAnomalous ? 1 : 0,
          page: 1,
          page_size: 50,
        })
      );
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load connections.");
    }
  }, [protocol, sourceIp, destinationIp, onlyAnomalous]);

  useEffect(() => {
    void load();
  }, [load]);

  return (
    <Panel title="Connections" subtitle={data ? `${data.total} flows` : undefined}>
      {error && (
        <div className="mb-3 rounded-md border border-danger/40 bg-danger/5 px-4 py-3 text-sm text-danger">{error}</div>
      )}

      <div className="mb-3 flex flex-wrap items-center gap-3">
        <label className="flex items-center gap-2 text-xs text-muted">
          Protocol
          <select value={protocol} onChange={(e) => setProtocol(e.target.value)}
            className="rounded-md border border-edge bg-panel-2 px-2 py-1 text-sm text-ink outline-none">
            <option value="">All</option>
            {PROTOCOLS.map((option) => <option key={option} value={option}>{option}</option>)}
          </select>
        </label>
        <label className="flex items-center gap-2 text-xs text-muted">
          Source IP
          <input value={sourceIp} onChange={(e) => setSourceIp(e.target.value)} placeholder="10.0.0.0"
            className={`${inputClass} w-40`} />
        </label>
        <label className="flex items-center gap-2 text-xs text-muted">
          Dest IP
          <input value={destinationIp} onChange={(e) => setDestinationIp(e.target.value)} placeholder="203.0.113.0"
            className={`${inputClass} w-40`} />
        </label>
        <label className="flex items-center gap-1.5 text-xs text-muted">
          <input type="checkbox" checked={onlyAnomalous} onChange={(e) => setOnlyAnomalous(e.target.checked)}
            className="accent-accent" />
          Only anomalous (≥5 connections)
        </label>
      </div>

      <div className="overflow-x-auto">
        <table className="w-full text-left text-sm">
          <thead>
            <tr className="border-b border-edge text-xs uppercase tracking-wider text-muted">
              <th className="px-3 py-2 font-medium">When</th>
              <th className="px-3 py-2 font-medium">Source</th>
              <th className="px-3 py-2 font-medium">Destination</th>
              <th className="px-3 py-2 font-medium">Proto</th>
              <th className="px-3 py-2 font-medium">Bytes</th>
              <th className="px-3 py-2 font-medium">Packets</th>
              <th className="px-3 py-2 font-medium"># Conn</th>
              <th className="px-3 py-2 font-medium">DNS query</th>
              <th className="px-3 py-2 font-medium">Risk</th>
            </tr>
          </thead>
          <tbody>
            {(data?.items ?? []).map((flow) => (
              <tr key={flow.id} className="border-b border-edge/60">
                <td className="px-3 py-2 whitespace-nowrap font-mono text-xs text-faint">
                  {new Date(flow.timestamp).toISOString().slice(0, 19)}
                </td>
                <td className="px-3 py-2 font-mono text-xs text-muted">
                  {flow.source_ip ?? "—"}
                  {flow.source_port ? <span className="text-faint">:{flow.source_port}</span> : null}
                </td>
                <td className="px-3 py-2 font-mono text-xs text-muted">
                  {flow.destination_ip ?? "—"}
                  {flow.destination_port ? <span className="text-faint">:{flow.destination_port}</span> : null}
                </td>
                <td className="px-3 py-2 font-mono text-xs text-muted">{flow.protocol ?? "—"}</td>
                <td className="px-3 py-2 text-xs text-muted">{(flow.bytes_in ?? 0) + (flow.bytes_out ?? 0)}</td>
                <td className="px-3 py-2 text-xs text-muted">{flow.packets ?? 0}</td>
                <td className="px-3 py-2 text-xs text-ink">{flow.connection_count ?? 0}</td>
                <td className="px-3 py-2 max-w-52 truncate font-mono text-xs text-muted" title={flow.dns_query ?? undefined}>
                  {flow.dns_query ?? "—"}
                </td>
                <td className="px-3 py-2">
                  {flow.risk_score >= 1 ? (
                    <span className="flex flex-col">
                      <SeverityBadge severity={flow.severity ?? "info"} />
                      <span className="font-mono text-[10px] text-faint">risk {flow.risk_score}</span>
                    </span>
                  ) : (
                    <span className="text-xs text-faint">—</span>
                  )}
                </td>
              </tr>
            ))}
            {data && data.items.length === 0 && (
              <tr>
                <td colSpan={9} className="px-3 py-8 text-center text-sm text-faint">
                  No flows match — ingest network events to see connection data.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </Panel>
  );
}