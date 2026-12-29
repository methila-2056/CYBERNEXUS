import { useCallback, useEffect, useState } from "react";
import { Activity, Plus, RefreshCw } from "lucide-react";

import { SeverityBadge } from "@/components/ui/EventBadges";
import { Panel } from "@/components/ui/Panel";
import { useToast } from "@/components/ui/Toast";
import { api } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import type { Endpoint, EndpointPage, EndpointStats } from "@/types";

const AGENT_STATUSES = ["online", "offline", "unknown"];
const RISK_LEVELS = ["low", "medium", "high", "critical"];

const STATUS_DOT: Record<string, string> = {
  online: "bg-success",
  offline: "bg-danger",
  unknown: "bg-faint",
};

const inputClass =
  "w-full rounded-md border border-edge bg-panel-2 px-3 py-1.5 text-sm text-ink outline-none focus:border-accent/60";

/** Endpoints: simulated agent inventory and posture (Phase 7). */
export function Endpoints() {
  const { state } = useAuth();
  const canWrite = state.status === "authenticated" && state.user.permissions.includes("endpoints:write");
  const [stats, setStats] = useState<EndpointStats | null>(null);

  const loadStats = useCallback(async () => {
    try {
      setStats(await api.endpoints.stats());
    } catch {
      setStats(null);
    }
  }, []);

  useEffect(() => {
    void loadStats();
  }, [loadStats]);

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-semibold text-ink">Endpoints</h1>
        <p className="mt-1 text-sm text-muted">
          Simulated agent inventory — heartbeat, posture, and risk per host.
        </p>
      </div>

      <div className="grid grid-cols-2 gap-3 md:grid-cols-5">
        <StatCard label="Total" value={stats?.total ?? "—"} />
        <StatCard label="Online" value={stats?.online ?? "—"} dot="bg-success" />
        <StatCard label="Offline" value={stats?.offline ?? "—"} dot="bg-danger" />
        <StatCard label="Unknown" value={stats?.unknown ?? "—"} dot="bg-faint" />
        <div className="rounded-md border border-edge bg-panel-1 p-3">
          <div className="text-[10px] font-semibold uppercase tracking-wide text-faint">By risk</div>
          <div className="mt-1 flex flex-wrap gap-1.5">
            {RISK_LEVELS.map((level) => (
              <span key={level} className="rounded border border-edge bg-panel-2 px-1.5 py-0.5 font-mono text-[10px] text-muted">
                {level} {stats?.by_risk?.[level] ?? 0}
              </span>
            ))}
          </div>
        </div>
      </div>

      <EndpointsTable canWrite={canWrite} onChanged={loadStats} />
    </div>
  );
}

function StatCard({ label, value, dot }: { label: string; value: string | number; dot?: string }) {
  return (
    <div className="rounded-md border border-edge bg-panel-1 p-3">
      <div className="flex items-center gap-1.5 text-[10px] font-semibold uppercase tracking-wide text-faint">
        {dot && <span className={`h-2 w-2 rounded-full ${dot}`} />}
        {label}
      </div>
      <div className="mt-1 text-xl font-semibold text-ink">{value}</div>
    </div>
  );
}

function EndpointsTable({ canWrite, onChanged }: { canWrite: boolean; onChanged: () => void }) {
  const { toast } = useToast();
  const [data, setData] = useState<EndpointPage | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [statusFilter, setStatusFilter] = useState("");
  const [riskFilter, setRiskFilter] = useState("");
  const [search, setSearch] = useState("");
  const [simulating, setSimulating] = useState(false);

  const load = useCallback(async () => {
    try {
      setData(await api.endpoints.list({ status: statusFilter, risk: riskFilter, search, page: 1, page_size: 50 }));
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load endpoints.");
    }
  }, [statusFilter, riskFilter, search]);

  useEffect(() => {
    void load();
  }, [load]);

  const patch = async (endpoint: Endpoint, payload: Record<string, string>) => {
    try {
      await api.endpoints.patch(endpoint.endpoint_id, payload);
      onChanged();
      void load();
    } catch (err) {
      toast(err instanceof Error ? err.message : "Update failed.", "error");
    }
  };

  const heartbeat = async (endpoint: Endpoint) => {
    if (!canWrite) return;
    try {
      await api.endpoints.heartbeat(endpoint.endpoint_id, {
        hostname: endpoint.hostname,
        os: endpoint.os ?? undefined,
        os_version: endpoint.os_version ?? undefined,
        ip_address: endpoint.ip_address ?? undefined,
        mac_address: endpoint.mac_address ?? undefined,
        logged_in_user: endpoint.logged_in_user ?? undefined,
        process_count: endpoint.process_count ?? undefined,
        security_status: endpoint.security_status ?? undefined,
      });
      toast(`${endpoint.hostname} heartbeat OK`, "success");
      onChanged();
      void load();
    } catch (err) {
      toast(err instanceof Error ? err.message : "Heartbeat failed.", "error");
    }
  };

  return (
    <>
      {error && (
        <div className="rounded-md border border-danger/40 bg-danger/5 px-4 py-3 text-sm text-danger">{error}</div>
      )}

      <Panel title="Endpoint inventory" subtitle={data ? `${data.total} hosts` : undefined}>
        <div className="mb-3 flex flex-wrap items-center justify-between gap-3">
          <div className="flex flex-wrap gap-3">
            <label className="flex items-center gap-2 text-xs text-muted">
              Status
              <select value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)}
                className="rounded-md border border-edge bg-panel-2 px-2 py-1 text-sm text-ink outline-none">
                <option value="">All</option>
                {AGENT_STATUSES.map((option) => <option key={option} value={option}>{option}</option>)}
              </select>
            </label>
            <label className="flex items-center gap-2 text-xs text-muted">
              Risk
              <select value={riskFilter} onChange={(e) => setRiskFilter(e.target.value)}
                className="rounded-md border border-edge bg-panel-2 px-2 py-1 text-sm text-ink outline-none">
                <option value="">All</option>
                {RISK_LEVELS.map((option) => <option key={option} value={option}>{option}</option>)}
              </select>
            </label>
            <label className="flex items-center gap-2 text-xs text-muted">
              Search
              <input value={search} onChange={(e) => setSearch(e.target.value)}
                placeholder="hostname / IP"
                className="rounded-md border border-edge bg-panel-2 px-2 py-1 text-sm text-ink outline-none" />
            </label>
          </div>
          {canWrite && (
            <button type="button" onClick={() => setSimulating((value) => !value)}
              className="flex items-center gap-1.5 rounded-md bg-accent px-3 py-1.5 text-sm font-semibold text-abyss hover:opacity-90">
              <Plus className="h-3.5 w-3.5" />
              Simulate agent
            </button>
          )}
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead>
              <tr className="border-b border-edge text-xs uppercase tracking-wider text-muted">
                <th className="px-3 py-2 font-medium">Endpoint</th>
                <th className="px-3 py-2 font-medium">OS</th>
                <th className="px-3 py-2 font-medium">IP</th>
                <th className="px-3 py-2 font-medium">User</th>
                <th className="px-3 py-2 font-medium">Status</th>
                <th className="px-3 py-2 font-medium">Risk</th>
                <th className="px-3 py-2 font-medium">Last seen</th>
                <th className="px-3 py-2 font-medium" />
              </tr>
            </thead>
            <tbody>
              {(data?.items ?? []).map((endpoint) => (
                <tr key={endpoint.id} className="border-b border-edge/60">
                  <td className="px-3 py-2">
                    <div className="font-mono text-xs text-accent">{endpoint.endpoint_id}</div>
                    <div className="text-sm font-medium text-ink">{endpoint.hostname}</div>
                  </td>
                  <td className="px-3 py-2">
                    <div className="text-xs text-muted">{endpoint.os ?? "—"}</div>
                    {endpoint.os_version && <div className="text-[10px] text-faint">{endpoint.os_version}</div>}
                  </td>
                  <td className="px-3 py-2 font-mono text-xs text-muted">{endpoint.ip_address ?? "—"}</td>
                  <td className="px-3 py-2 text-xs text-muted">{endpoint.logged_in_user ?? "—"}</td>
                  <td className="px-3 py-2">
                    {canWrite ? (
                      <select value={endpoint.agent_status}
                        onChange={(e) => void patch(endpoint, { agent_status: e.target.value })}
                        className="rounded border border-edge bg-panel-2 px-1.5 py-1 text-xs text-ink outline-none">
                        {AGENT_STATUSES.map((option) => <option key={option} value={option}>{option}</option>)}
                      </select>
                    ) : (
                      <span className="flex items-center gap-1.5 text-xs text-ink">
                        <span className={`h-2 w-2 rounded-full ${STATUS_DOT[endpoint.agent_status] ?? "bg-faint"}`} />
                        {endpoint.agent_status}
                      </span>
                    )}
                  </td>
                  <td className="px-3 py-2">
                    {canWrite ? (
                      <select value={endpoint.risk_level}
                        onChange={(e) => void patch(endpoint, { risk_level: e.target.value })}
                        className="rounded border border-edge bg-panel-2 px-1.5 py-1 text-xs text-ink outline-none">
                        {RISK_LEVELS.map((option) => <option key={option} value={option}>{option}</option>)}
                      </select>
                    ) : (
                      <SeverityBadge severity={endpoint.risk_level} />
                    )}
                  </td>
                  <td className="px-3 py-2 whitespace-nowrap font-mono text-xs text-faint">
                    {endpoint.last_seen ? new Date(endpoint.last_seen).toISOString().slice(0, 19) : "—"}
                  </td>
                  <td className="px-3 py-2">
                    {canWrite && (
                      <button type="button" onClick={() => void heartbeat(endpoint)}
                        title="Send simulated heartbeat"
                        className="rounded border border-edge p-1.5 text-muted hover:text-ink hover:bg-panel-2">
                        <RefreshCw className="h-3.5 w-3.5" />
                      </button>
                    )}
                  </td>
                </tr>
              ))}
              {data && data.items.length === 0 && (
                <tr>
                  <td colSpan={8} className="px-3 py-8 text-center text-sm text-faint">
                    No endpoints yet — simulate an agent to register the first host.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </Panel>

      {simulating && canWrite && <SimulateAgent onDone={() => { setSimulating(false); onChanged(); void load(); }} />}
    </>
  );
}

function SimulateAgent({ onDone }: { onDone: () => void }) {
  const { toast } = useToast();
  const [endpointId, setEndpointId] = useState("EP-CLIENT-001");
  const [hostname, setHostname] = useState("client-001");
  const [os, setOs] = useState("Windows 11");
  const [osVersion, setOsVersion] = useState("10.0.22631");
  const [ip, setIp] = useState("192.168.10.50");
  const [user, setUser] = useState("svc_backup");
  const [processes, setProcesses] = useState(180);
  const [saving, setSaving] = useState(false);

  const submit = async () => {
    setSaving(true);
    try {
      await api.endpoints.heartbeat(endpointId.trim(), {
        hostname: hostname.trim(),
        os,
        os_version: osVersion,
        ip_address: ip,
        mac_address: "AA:BB:CC:11:22:33",
        logged_in_user: user,
        process_count: processes,
        security_status: { firewall: "enabled", av: "active", disk_encrypted: true },
      });
      toast(`Agent ${endpointId.trim()} registered.`, "success");
      onDone();
    } catch (err) {
      toast(err instanceof Error ? err.message : "Heartbeat failed.", "error");
    } finally {
      setSaving(false);
    }
  };

  return (
    <Panel title="Simulate agent" subtitle="registers or refreshes an endpoint via heartbeat">
      <div className="grid grid-cols-2 gap-4 md:grid-cols-4">
        <label className="flex flex-col gap-1 text-xs text-muted">
          Endpoint ID
          <input value={endpointId} onChange={(e) => setEndpointId(e.target.value)} className={inputClass} />
        </label>
        <label className="flex flex-col gap-1 text-xs text-muted">
          Hostname
          <input value={hostname} onChange={(e) => setHostname(e.target.value)} className={inputClass} />
        </label>
        <label className="flex flex-col gap-1 text-xs text-muted">
          OS
          <input value={os} onChange={(e) => setOs(e.target.value)} className={inputClass} />
        </label>
        <label className="flex flex-col gap-1 text-xs text-muted">
          OS version
          <input value={osVersion} onChange={(e) => setOsVersion(e.target.value)} className={inputClass} />
        </label>
        <label className="flex flex-col gap-1 text-xs text-muted">
          IP address
          <input value={ip} onChange={(e) => setIp(e.target.value)} className={inputClass} />
        </label>
        <label className="flex flex-col gap-1 text-xs text-muted">
          Logged-in user
          <input value={user} onChange={(e) => setUser(e.target.value)} className={inputClass} />
        </label>
        <label className="flex flex-col gap-1 text-xs text-muted">
          Process count
          <input type="number" min={0} value={processes} onChange={(e) => setProcesses(Number(e.target.value))}
            className={inputClass} />
        </label>
        <div className="flex items-end gap-0 justify-end">
          <button type="button" onClick={() => void submit()} disabled={saving || !endpointId.trim() || !hostname.trim()}
            className="flex items-center gap-1.5 rounded-md bg-accent px-3 py-1.5 text-sm font-semibold text-abyss hover:opacity-90 disabled:opacity-40">
            <Activity className="h-3.5 w-3.5" />
            {saving ? "Beating…" : "Send heartbeat"}
          </button>
        </div>
      </div>
      <div className="mt-3 flex justify-end">
        <button type="button" onClick={onDone}
          className="rounded-md border border-edge px-3 py-1.5 text-sm text-muted hover:text-ink">Cancel</button>
      </div>
    </Panel>
  );
}