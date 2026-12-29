import { useCallback, useEffect, useState } from "react";
import { ArrowUpRight, Check, Layers, MessageSquarePlus, Plus } from "lucide-react";

import { SeverityBadge } from "@/components/ui/EventBadges";
import { Panel } from "@/components/ui/Panel";
import { useToast } from "@/components/ui/Toast";
import { api } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import type { AlertPage, Incident, IncidentPage } from "@/types";

export const INCIDENT_STATUSES = [
  "open",
  "triage",
  "investigating",
  "contained",
  "eradication",
  "recovery",
  "resolved",
  "closed",
];

const SEVERITIES = ["critical", "high", "medium", "low", "info"];

const STATUS_TONES: Record<string, string> = {
  open: "bg-accent/15 text-accent border-accent/40",
  triage: "bg-sev-high/15 text-sev-high border-sev-high/40",
  investigating: "bg-sev-high/15 text-sev-high border-sev-high/40",
  contained: "bg-sev-medium/15 text-sev-medium border-sev-medium/40",
  eradication: "bg-sev-medium/15 text-sev-medium border-sev-medium/40",
  recovery: "bg-sev-medium/15 text-sev-medium border-sev-medium/40",
  resolved: "bg-sev-low/15 text-sev-low border-sev-low/40",
  closed: "bg-panel-2 text-faint border-edge",
};

const inputClass =
  "w-full rounded-md border border-edge bg-panel-2 px-3 py-1.5 text-sm text-ink outline-none focus:border-accent/60";

/** Incidents: escalated alert campaigns and their lifecycle (Phase 6). */
export function Incidents() {
  const { state } = useAuth();
  const canWrite = state.status === "authenticated" && state.user.permissions.includes("incidents:write");

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-semibold text-ink">Incidents</h1>
        <p className="mt-1 text-sm text-muted">
          Group related alerts into incidents and drive them through the response lifecycle.
        </p>
      </div>
      <IncidentsTable canWrite={canWrite} />
    </div>
  );
}

function IncidentsTable({ canWrite }: { canWrite: boolean }) {
  const { toast } = useToast();
  const [data, setData] = useState<IncidentPage | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [statusFilter, setStatusFilter] = useState("");
  const [creating, setCreating] = useState(false);
  const [selected, setSelected] = useState<Incident | null>(null);

  const load = useCallback(async () => {
    try {
      setData(await api.incidents.list({ status: statusFilter, page: 1, page_size: 50 }));
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load incidents.");
    }
  }, [statusFilter]);

  useEffect(() => {
    void load();
  }, [load]);

  const setStatus = async (incident: Incident, status: string) => {
    try {
      const updated = await api.incidents.patch(incident.incident_id, { status });
      toast(`Incident ${updated.incident_id} → ${status}`, "success");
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

      <Panel title="Incident registry" subtitle={data ? `${data.total} incidents` : undefined}>
        <div className="mb-3 flex flex-wrap items-center justify-between gap-3">
          <label className="flex items-center gap-2 text-xs text-muted">
            Status
            <select value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)}
              className="rounded-md border border-edge bg-panel-2 px-2 py-1 text-sm text-ink outline-none">
              <option value="">All</option>
              {INCIDENT_STATUSES.map((option) => (
                <option key={option} value={option}>{option}</option>
              ))}
            </select>
          </label>
          {canWrite && (
            <button type="button" onClick={() => setCreating(true)}
              className="flex items-center gap-1.5 rounded-md bg-accent px-3 py-1.5 text-sm font-semibold text-abyss hover:opacity-90">
              <Plus className="h-3.5 w-3.5" />
              New incident
            </button>
          )}
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead>
              <tr className="border-b border-edge text-xs uppercase tracking-wider text-muted">
                <th className="px-3 py-2 font-medium">ID</th>
                <th className="px-3 py-2 font-medium">Title</th>
                <th className="px-3 py-2 font-medium">Category</th>
                <th className="px-3 py-2 font-medium">Severity</th>
                <th className="px-3 py-2 font-medium">Alerts</th>
                <th className="px-3 py-2 font-medium">Mitre</th>
                <th className="px-3 py-2 font-medium">Owner</th>
                <th className="px-3 py-2 font-medium">Status</th>
                <th className="px-3 py-2 font-medium">Created</th>
              </tr>
            </thead>
            <tbody>
              {(data?.items ?? []).map((incident) => (
                <tr key={incident.id} className="border-b border-edge/60">
                  <td className="px-3 py-2">
                    <button type="button" onClick={() => setSelected(incident)}
                      className="group flex items-center gap-1 font-mono text-xs text-accent hover:underline">
                      {incident.incident_id}
                      <ArrowUpRight className="h-3 w-3 opacity-0 transition-opacity group-hover:opacity-60" />
                    </button>
                  </td>
                  <td className="px-3 py-2 max-w-[300px] truncate text-ink">{incident.title}</td>
                  <td className="px-3 py-2 text-xs text-muted">{incident.category ?? "—"}</td>
                  <td className="px-3 py-2">
                    <SeverityBadge severity={incident.severity} />
                  </td>
                  <td className="px-3 py-2 font-mono text-xs text-muted">{incident.alert_count ?? 0}</td>
                  <td className="px-3 py-2 font-mono text-xs text-faint">
                    {(incident.mitre_techniques ?? []).join(", ") || "—"}
                  </td>
                  <td className="px-3 py-2 text-xs text-muted">{incident.owner_name ?? "—"}</td>
                  <td className="px-3 py-2">
                    {canWrite ? (
                      <select value={incident.status} onChange={(e) => setStatus(incident, e.target.value)}
                        className="rounded border border-edge bg-panel-2 px-1.5 py-1 text-xs text-ink outline-none">
                        {INCIDENT_STATUSES.map((option) => (
                          <option key={option} value={option}>{option}</option>
                        ))}
                      </select>
                    ) : (
                      <span className={`inline-flex items-center rounded border px-1.5 py-0.5 text-[10px] font-semibold uppercase tracking-wide ${STATUS_TONES[incident.status] ?? STATUS_TONES.open}`}>
                        {incident.status}
                      </span>
                    )}
                  </td>
                  <td className="px-3 py-2 whitespace-nowrap font-mono text-xs text-faint">
                    {new Date(incident.created_at).toISOString().slice(0, 19)}
                  </td>
                </tr>
              ))}
              {data && data.items.length === 0 && (
                <tr>
                  <td colSpan={9} className="px-3 py-8 text-center text-sm text-faint">
                    No incidents yet — escalate an alert to begin one.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </Panel>

      {creating && canWrite && <CreateIncident onCreated={() => { void load(); setCreating(false); }} />}
      {selected && <IncidentDetail incidentId={selected.incident_id} canWrite={canWrite}
        onClose={() => { setSelected(null); void load(); }} />}
    </>
  );
}

function CreateIncident({ onCreated }: { onCreated: () => void }) {
  const { toast } = useToast();
  const [title, setTitle] = useState("");
  const [category, setCategory] = useState("");
  const [severity, setSeverity] = useState("medium");
  const [status, setStatus] = useState("open");
  const [alerts, setAlerts] = useState<AlertPage["items"]>([]);
  const [selectedAlerts, setSelectedAlerts] = useState<number[]>([]);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    const load = async () => {
      try {
        const page = await api.alerts.list({ status: "new", page_size: 50 });
        setAlerts(page.items);
      } catch {
        setAlerts([]);
      }
    };
    void load();
  }, []);

  const toggleAlert = (id: number) => {
    setSelectedAlerts((prev) => (prev.includes(id) ? prev.filter((value) => value !== id) : [...prev, id]));
  };

  const submit = async () => {
    setSaving(true);
    try {
      await api.incidents.create({
        title,
        category: category || "incident",
        severity,
        status,
        related_alert_ids: selectedAlerts,
      });
      toast("Incident created.", "success");
      onCreated();
    } catch (err) {
      toast(err instanceof Error ? err.message : "Failed to create incident.", "error");
    } finally {
      setSaving(false);
    }
  };

  return (
    <Panel title="New incident" subtitle="select open alerts to fold into this incident">
      <div className="grid gap-4 md:grid-cols-4">
        <label className="flex flex-col gap-1 text-xs text-muted md:col-span-2">
          Title
          <input value={title} onChange={(e) => setTitle(e.target.value)} placeholder="e.g. Credential stuffing campaign"
            className={inputClass} />
        </label>
        <label className="flex flex-col gap-1 text-xs text-muted">
          Category
          <input value={category} onChange={(e) => setCategory(e.target.value)} placeholder="intrusion"
            className={inputClass} />
        </label>
        <div className="grid grid-cols-2 gap-3">
          <label className="flex flex-col gap-1 text-xs text-muted">
            Severity
            <select value={severity} onChange={(e) => setSeverity(e.target.value)} className={inputClass}>
              {SEVERITIES.map((option) => (
                <option key={option} value={option}>{option}</option>
              ))}
            </select>
          </label>
          <label className="flex flex-col gap-1 text-xs text-muted">
            Status
            <select value={status} onChange={(e) => setStatus(e.target.value)} className={inputClass}>
              {INCIDENT_STATUSES.map((option) => (
                <option key={option} value={option}>{option}</option>
              ))}
            </select>
          </label>
        </div>
      </div>

      {alerts.length > 0 && (
        <div className="mt-3 rounded-md border border-edge bg-panel-1 p-3">
          <h4 className="text-xs font-semibold uppercase tracking-wide text-muted">
            Attach open alerts ({selectedAlerts.length} selected)
          </h4>
          <div className="mt-2 max-h-40 space-y-1 overflow-y-auto">
            {alerts.map((alert) => (
              <label key={alert.id} className="flex cursor-pointer items-center gap-2 rounded border border-edge/60 bg-panel-2 px-2 py-1.5 text-xs">
                <input type="checkbox" checked={selectedAlerts.includes(alert.id)} onChange={() => toggleAlert(alert.id)} />
                <span className="font-mono text-accent">{alert.alert_id}</span>
                <span className="truncate text-muted">{alert.title}</span>
                <span className="ml-auto font-mono text-[10px] text-faint">risk {alert.risk_score}</span>
              </label>
            ))}
          </div>
        </div>
      )}

      <div className="mt-4 flex justify-end gap-2">
        <button type="button" onClick={onCreated}
          className="rounded-md border border-edge px-3 py-1.5 text-sm text-muted hover:text-ink">Cancel</button>
        <button type="button" onClick={() => void submit()} disabled={saving || !title}
          className="rounded-md bg-accent px-3 py-1.5 text-sm font-semibold text-abyss hover:opacity-90 disabled:opacity-40">
          {saving ? "Creating…" : "Create incident"}
        </button>
      </div>
    </Panel>
  );
}

function IncidentDetail({ incidentId, canWrite, onClose }: { incidentId: string; canWrite: boolean; onClose: () => void }) {
  const { toast } = useToast();
  const [incident, setIncident] = useState<Incident | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [resolution, setResolution] = useState("");
  const [note, setNote] = useState("");
  const [openAlerts, setOpenAlerts] = useState<AlertPage["items"]>([]);

  const load = useCallback(async () => {
    try {
      const detail = await api.incidents.get(incidentId);
      setIncident(detail);
      setResolution(detail.resolution ?? "");
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load incident.");
    }
  }, [incidentId]);

  useEffect(() => {
    void load();
  }, [load]);

  useEffect(() => {
    if (!canWrite) return;
    const loadAlerts = async () => {
      try {
        const page = await api.alerts.list({ status: "new", page_size: 50 });
        setOpenAlerts(page.items);
      } catch {
        setOpenAlerts([]);
      }
    };
    void loadAlerts();
  }, [canWrite, incidentId]);

  const saveStatus = async (status: string) => {
    try {
      // Trailing resolution is attached when the incident is resolved/closed.
      const payload: Record<string, string> = { status };
      if ((status === "resolved" || status === "closed") && resolution.trim()) {
        payload.resolution = resolution.trim();
      }
      const updated = await api.incidents.patch(incidentId, payload);
      setIncident(updated);
      toast(`Incident → ${updated.status}`, "success");
    } catch (err) {
      toast(err instanceof Error ? err.message : "Status update failed.", "error");
    }
  };

  const saveResolution = async () => {
    try {
      const updated = await api.incidents.patch(incidentId, { resolution: resolution.trim() });
      setIncident(updated);
      toast("Resolution saved.", "success");
    } catch (err) {
      toast(err instanceof Error ? err.message : "Failed to save resolution.", "error");
    }
  };

  const addNote = async () => {
    if (!note.trim()) return;
    try {
      const updated = await api.incidents.addNote(incidentId, note.trim());
      setIncident(updated);
      setNote("");
    } catch (err) {
      toast(err instanceof Error ? err.message : "Failed to save note.", "error");
    }
  };

  const attachAlert = async (alertId: string) => {
    try {
      const updated = await api.incidents.attachAlert(incidentId, alertId);
      setIncident(updated);
      setOpenAlerts((prev) => prev.filter((a) => a.alert_id !== alertId));
      toast("Alert attached.", "success");
    } catch (err) {
      toast(err instanceof Error ? err.message : "Failed to attach alert.", "error");
    }
  };

  if (!incident) {
    return (
      <Panel title="Incident detail">
        {error ? <div className="text-sm text-danger">{error}</div> : <div className="text-sm text-faint">Loading…</div>}
      </Panel>
    );
  }

  const unresolvedCount = openAlerts.length;

  return (
    <Panel
      title={`${incident.incident_id} · ${incident.title}`}
      subtitle={`${incident.category ?? "uncategorised"} · status ${incident.status} · ${incident.alert_count ?? 0} alerts · ${incident.event_count ?? 0} events`}
    >
      <div className="grid gap-4 md:grid-cols-3">
        <div className="space-y-3 text-sm md:col-span-2">
          <div>
            <div className="text-[10px] font-semibold uppercase tracking-wide text-faint">MITRE techniques</div>
            <div className="mt-0.5 flex flex-wrap gap-1.5">
              {(incident.mitre_techniques ?? []).length === 0 && <span className="text-faint">—</span>}
              {(incident.mitre_techniques ?? []).map((technique) => (
                <span key={technique} className="rounded border border-edge bg-panel-2 px-1.5 py-0.5 font-mono text-[10px] text-muted">
                  {technique}
                </span>
              ))}
            </div>
          </div>
          <div>
            <div className="text-[10px] font-semibold uppercase tracking-wide text-faint">Related alert IDs</div>
            <div className="mt-0.5 font-mono text-xs text-ink">
              {(incident.related_alert_ids ?? []).length === 0 ? "—" : (incident.related_alert_ids ?? []).map((id) => `#${id}`).join(", ")}
            </div>
          </div>
          <div>
            <div className="text-[10px] font-semibold uppercase tracking-wide text-faint">Related event IDs</div>
            <div className="mt-0.5 max-h-20 overflow-y-auto font-mono text-xs text-ink">
              {(incident.related_event_ids ?? []).length === 0 ? "—" : (incident.related_event_ids ?? []).map((id) => `#${id}`).join(", ")}
            </div>
          </div>
          <div>
            <div className="text-[10px] font-semibold uppercase tracking-wide text-faint">Affected assets</div>
            <div className="mt-0.5 flex flex-wrap gap-1.5">
              {(incident.affected_assets ?? []).length === 0 && <span className="text-faint">—</span>}
              {(incident.affected_assets ?? []).map((asset) => (
                <span key={asset} className="rounded border border-edge bg-panel-2 px-1.5 py-0.5 font-mono text-[10px] text-muted">{asset}</span>
              ))}
            </div>
          </div>
          <div>
            <div className="text-[10px] font-semibold uppercase tracking-wide text-faint">Timeline</div>
            <div className="mt-0.5 text-xs text-muted">
              created {new Date(incident.created_at).toISOString().slice(0, 19)}
              {incident.resolved_at ? ` · resolved ${new Date(incident.resolved_at).toISOString().slice(0, 19)}` : ""}
            </div>
          </div>

          {canWrite && (
            <div className="space-y-2 rounded-md border border-edge bg-panel-1 p-3">
              <div className="flex gap-2">
                <select value={incident.status} onChange={(e) => void saveStatus(e.target.value)}
                  className="rounded-md border border-edge bg-panel-2 px-2 py-1.5 text-sm text-ink outline-none">
                  {INCIDENT_STATUSES.map((option) => <option key={option} value={option}>{option}</option>)}
                </select>
                {incident.status !== "resolved" && incident.status !== "closed" && (
                  <button type="button" onClick={() => void saveStatus("resolved")}
                    className="rounded-md border border-edge px-3 py-1.5 text-xs text-ink hover:bg-panel-2">
                    Mark resolved
                  </button>
                )}
              </div>
              <div className="flex items-center gap-2">
                <input value={resolution} onChange={(e) => setResolution(e.target.value)}
                  placeholder="Resolution notes…" className={inputClass} />
                <button type="button" onClick={() => void saveResolution()} disabled={!resolution.trim()}
                  className="rounded-md bg-accent px-3 py-1.5 text-xs font-semibold text-abyss hover:opacity-90 disabled:opacity-40">
                  Save
                </button>
              </div>
            </div>
          )}

          {canWrite && unresolvedCount > 0 && (
            <div className="rounded-md border border-edge bg-panel-1 p-3">
              <h4 className="flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wide text-muted">
                <Layers className="h-3.5 w-3.5" />
                Attach an open alert
              </h4>
              <div className="mt-2 max-h-36 space-y-1 overflow-y-auto">
                {openAlerts.map((alert) => (
                  <div key={alert.id} className="flex items-center gap-2 rounded border border-edge/60 bg-panel-2 px-2 py-1.5 text-xs">
                    <span className="truncate font-mono text-accent">{alert.alert_id}</span>
                    <span className="truncate text-muted">{alert.title}</span>
                    <button type="button" onClick={() => void attachAlert(alert.alert_id)}
                      className="ml-auto shrink-0 text-accent hover:underline">attach</button>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>

        <div className="rounded-md border border-edge bg-panel-1 p-3">
          <h4 className="text-xs font-semibold uppercase tracking-wide text-muted">Timeline notes</h4>
          <div className="mt-2 max-h-48 space-y-2 overflow-y-auto pr-1">
            {!incident.notes?.length && <p className="text-xs text-faint">No notes yet.</p>}
            {(incident.notes ?? []).map((entry, index) => (
              <div key={`${entry.at}-${index}`} className="rounded border border-edge/60 bg-panel-2 p-2">
                <div className="text-[10px] text-faint">{entry.author} · {entry.at.replace("T", " ").slice(0, 19)}</div>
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

      <div className="mt-4 flex justify-end">
        <button type="button" onClick={onClose}
          className="flex items-center gap-1.5 rounded-md border border-edge px-3 py-1.5 text-sm text-muted hover:text-ink">
          <Check className="h-3.5 w-3.5" />
          Close
        </button>
      </div>
    </Panel>
  );
}