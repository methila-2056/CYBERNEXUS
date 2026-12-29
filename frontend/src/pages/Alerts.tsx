import { useCallback, useEffect, useState } from "react";
import { ArrowUpRight, Check, MessageSquarePlus } from "lucide-react";

import { SeverityBadge } from "@/components/ui/EventBadges";
import { Panel } from "@/components/ui/Panel";
import { useToast } from "@/components/ui/Toast";
import { api } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import type { Alert, AlertNote, AlertPage } from "@/types";

export const ALERT_STATUSES = ["new", "acknowledged", "investigating", "resolved", "false_positive"];

const SEVERITIES = ["critical", "high", "medium", "low", "info"];

const STATUS_TONES: Record<string, string> = {
  new: "bg-accent/15 text-accent border-accent/40",
  acknowledged: "bg-panel-2 text-muted border-edge",
  investigating: "bg-sev-high/15 text-sev-high border-sev-high/40",
  resolved: "bg-sev-medium/15 text-sev-medium border-sev-medium/40",
  false_positive: "bg-panel-2 text-faint border-edge",
};

function StatusBadge({ status }: { status: string }) {
  const tone = STATUS_TONES[status] ?? STATUS_TONES.acknowledged;
  return (
    <span className={`inline-flex items-center rounded border px-1.5 py-0.5 text-[10px] font-semibold uppercase tracking-wide ${tone}`}>
      {status}
    </span>
  );
}

/** Alerts: automatic escalations from detection rules (Phase 6). */
export function Alerts() {
  const { state } = useAuth();
  const canWrite = state.status === "authenticated" && state.user.permissions.includes("alerts:write");

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-semibold text-ink">Alerts</h1>
        <p className="mt-1 text-sm text-muted">
          Rule matches are promoted to alerts; triage, assign, and escalate to incidents.
        </p>
      </div>
      <AlertsTable canWrite={canWrite} />
    </div>
  );
}

function AlertsTable({ canWrite }: { canWrite: boolean }) {
  const { toast } = useToast();
  const [data, setData] = useState<AlertPage | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [statusFilter, setStatusFilter] = useState("");
  const [severityFilter, setSeverityFilter] = useState("");
  const [selected, setSelected] = useState<Alert | null>(null);

  const load = useCallback(async () => {
    try {
      setData(await api.alerts.list({ status: statusFilter, severity: severityFilter, page: 1, page_size: 50 }));
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load alerts.");
    }
  }, [statusFilter, severityFilter]);

  useEffect(() => {
    void load();
  }, [load]);

  const setStatus = async (alert: Alert, status: string) => {
    try {
      await api.alerts.patch(alert.alert_id, { status });
      toast(`Alert ${alert.alert_id} → ${status}`, "success");
      void load();
    } catch (err) {
      toast(err instanceof Error ? err.message : "Status update failed.", "error");
    }
  };

  return (
    <>
      {error && (
        <div className="rounded-md border border-danger/40 bg-danger/5 px-4 py-3 text-sm text-danger">{error}</div>
      )}

      <Panel
        title="Alert queue"
        subtitle={data ? `${data.total} alerts · sorted by risk score` : undefined}
      >
        <div className="mb-3 flex flex-wrap gap-3">
          <label className="flex items-center gap-2 text-xs text-muted">
            Status
            <select value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)}
              className="rounded-md border border-edge bg-panel-2 px-2 py-1 text-sm text-ink outline-none">
              <option value="">All</option>
              {ALERT_STATUSES.map((option) => (
                <option key={option} value={option}>{option}</option>
              ))}
            </select>
          </label>
          <label className="flex items-center gap-2 text-xs text-muted">
            Severity
            <select value={severityFilter} onChange={(e) => setSeverityFilter(e.target.value)}
              className="rounded-md border border-edge bg-panel-2 px-2 py-1 text-sm text-ink outline-none">
              <option value="">All</option>
              {SEVERITIES.map((option) => (
                <option key={option} value={option}>{option}</option>
              ))}
            </select>
          </label>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead>
              <tr className="border-b border-edge text-xs uppercase tracking-wider text-muted">
                <th className="px-3 py-2 font-medium">Alert</th>
                <th className="px-3 py-2 font-medium">Asset</th>
                <th className="px-3 py-2 font-medium">Score</th>
                <th className="px-3 py-2 font-medium">Severity</th>
                <th className="px-3 py-2 font-medium">Source</th>
                <th className="px-3 py-2 font-medium">Assignee</th>
                <th className="px-3 py-2 font-medium">Status</th>
                <th className="px-3 py-2 font-medium">Created</th>
              </tr>
            </thead>
            <tbody>
              {(data?.items ?? []).map((alert) => (
                <tr key={alert.id} className="border-b border-edge/60">
                  <td className="px-3 py-2">
                    <button type="button" onClick={() => setSelected(alert)}
                      className="group flex items-center gap-1 font-mono text-xs text-accent hover:underline">
                      {alert.alert_id}
                      <ArrowUpRight className="h-3 w-3 opacity-0 transition-opacity group-hover:opacity-60" />
                    </button>
                    <div className="max-w-[300px] truncate text-xs text-muted">{alert.title}</div>
                    {alert.rule_code && (
                      <div className="font-mono text-[10px] text-faint">{alert.rule_code}</div>
                    )}
                  </td>
                  <td className="px-3 py-2 font-mono text-xs text-muted">{alert.affected_asset ?? "—"}</td>
                  <td className="px-3 py-2 font-mono text-xs font-semibold text-ink">{alert.risk_score}</td>
                  <td className="px-3 py-2">
                    <SeverityBadge severity={alert.severity} />
                  </td>
                  <td className="px-3 py-2 text-xs text-faint">{alert.source ?? "—"}</td>
                  <td className="px-3 py-2 text-xs text-muted">{alert.assignee_name ?? "—"}</td>
                  <td className="px-3 py-2">
                    {canWrite ? (
                      <select value={alert.status} onChange={(e) => setStatus(alert, e.target.value)}
                        className="rounded border border-edge bg-panel-2 px-1.5 py-1 text-xs text-ink outline-none">
                        {ALERT_STATUSES.map((option) => (
                          <option key={option} value={option}>{option}</option>
                        ))}
                      </select>
                    ) : (
                      <StatusBadge status={alert.status} />
                    )}
                  </td>
                  <td className="px-3 py-2 whitespace-nowrap font-mono text-xs text-faint">
                    {new Date(alert.created_at).toISOString().slice(0, 19)}
                  </td>
                </tr>
              ))}
              {data && data.items.length === 0 && (
                <tr>
                  <td colSpan={8} className="px-3 py-8 text-center text-sm text-faint">
                    No alerts — trigger a rule from Live Monitoring to escalate one.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </Panel>

      {selected && <AlertDetail alertId={selected.alert_id} canWrite={canWrite}
        onClose={() => { setSelected(null); void load(); }} />}
    </>
  );
}

function AlertDetail({ alertId, canWrite, onClose }: { alertId: string; canWrite: boolean; onClose: () => void }) {
  const { toast } = useToast();
  const [alert, setAlert] = useState<Alert | null>(null);
  const [notes, setNotes] = useState<AlertNote[]>([]);
  const [note, setNote] = useState("");
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    try {
      const [detail, notesData] = await Promise.all([api.alerts.get(alertId), api.alerts.notes(alertId)]);
      setAlert(detail);
      setNotes(notesData);
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load alert.");
    }
  }, [alertId]);

  useEffect(() => {
    void load();
  }, [load]);

  const addNote = async () => {
    if (!note.trim()) return;
    try {
      await api.alerts.addNote(alertId, note.trim());
      setNote("");
      void load();
    } catch (err) {
      toast(err instanceof Error ? err.message : "Failed to save note.", "error");
    }
  };

  const escalate = async () => {
    if (!alert) return;
    try {
      const incident = await api.incidents.create({
        title: `Escalated: ${alert.title}`,
        category: "incident",
        severity: alert.severity,
        related_alert_ids: [alert.id],
        affected_assets: alert.affected_asset ? [alert.affected_asset] : [],
      });
      toast(`Incident ${incident.incident_id} created; alert resolved.`, "success");
      onClose();
    } catch (err) {
      toast(err instanceof Error ? err.message : "Escalation failed.", "error");
    }
  };

  if (!alert) {
    return (
      <Panel title="Alert detail">
        {error ? <div className="text-sm text-danger">{error}</div> : <div className="text-sm text-faint">Loading…</div>}
      </Panel>
    );
  }

  return (
    <Panel
      title={`${alert.alert_id} · ${alert.title}`}
      subtitle={`${alert.rule_code ?? "manual"} · risk ${alert.risk_score} · confidence ${Math.round(alert.confidence * 100)}%`}
    >
      <div className="grid gap-4 md:grid-cols-3">
        <div className="space-y-3 text-sm md:col-span-2">
          <DetailRow label="Description" value={alert.description ?? "—"} />
          <DetailRow label="Affected asset" value={alert.affected_asset ?? "—"} />
          <DetailRow label="Source" value={alert.source ?? "—"} />
          <DetailRow label="Severity" value={alert.severity} />
          <DetailRow label="Assignee" value={alert.assignee_name ?? "Unassigned"} />
          <DetailRow label="Event IDs" value={(alert.event_ids ?? []).join(", ") || "—"} />
          <DetailRow
            label="Timeline"
            value={`created ${new Date(alert.created_at).toISOString().slice(0, 19)}${alert.resolved_at ? ` · resolved ${new Date(alert.resolved_at).toISOString().slice(0, 19)}` : ""}`}
          />
        </div>

        <div className="rounded-md border border-edge bg-panel-1 p-3">
          <h4 className="text-xs font-semibold uppercase tracking-wide text-muted">Investigation notes</h4>
          <div className="mt-2 max-h-40 space-y-2 overflow-y-auto pr-1">
            {notes.length === 0 && <p className="text-xs text-faint">No notes yet.</p>}
            {notes.map((entry) => (
              <div key={entry.id} className="rounded border border-edge/60 bg-panel-2 p-2">
                <div className="text-[10px] text-faint">
                  {entry.author_name ?? "system"} · {new Date(entry.created_at).toISOString().slice(0, 19)}
                </div>
                <p className="text-xs text-ink">{entry.note}</p>
              </div>
            ))}
          </div>
          {canWrite && (
            <div className="mt-2 flex gap-2">
              <input value={note} onChange={(e) => setNote(e.target.value)} placeholder="Add a note…"
                onKeyDown={(e) => { if (e.key === "Enter") void addNote(); }}
                className="w-full rounded-md border border-edge bg-panel-2 px-2 py-1.5 text-sm text-ink outline-none focus:border-accent/60" />
              <button type="button" onClick={() => void addNote()} disabled={!note.trim()}
                className="flex items-center gap-1 rounded-md border border-edge px-2 py-1.5 text-xs text-ink hover:bg-panel-2 disabled:opacity-40">
                <MessageSquarePlus className="h-3.5 w-3.5" />
              </button>
            </div>
          )}
        </div>
      </div>

      <div className="mt-4 flex justify-end gap-2">
        {canWrite && (
          <button type="button" onClick={() => void escalate()}
            className="flex items-center gap-1.5 rounded-md bg-danger px-3 py-1.5 text-sm font-semibold text-white hover:opacity-90">
            <ArrowUpRight className="h-3.5 w-3.5" />
            Escalate to incident
          </button>
        )}
        <button type="button" onClick={onClose}
          className="flex items-center gap-1.5 rounded-md border border-edge px-3 py-1.5 text-sm text-muted hover:text-ink">
          <Check className="h-3.5 w-3.5" />
          Close
        </button>
      </div>
    </Panel>
  );
}

function DetailRow({ label, value }: { label: string; value: string }) {
  return (
    <div>
      <div className="text-[10px] font-semibold uppercase tracking-wide text-faint">{label}</div>
      <div className="mt-0.5 break-words text-sm text-ink">{value}</div>
    </div>
  );
}