import { useCallback, useEffect, useState } from "react";
import type { ReactNode } from "react";
import { BellRing, Plus, ShieldAlert } from "lucide-react";

import { SeverityBadge } from "@/components/ui/EventBadges";
import { Panel } from "@/components/ui/Panel";
import { useToast } from "@/components/ui/Toast";
import { api } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import type { DetectionRule, RuleMatchPage } from "@/types";

const GROUP_BY_OPTIONS = [
  "source_ip",
  "destination_ip",
  "username",
  "hostname",
  "domain",
  "file_hash",
  "source_name",
];

const SEVERITIES = ["critical", "high", "medium", "low", "info"];

type Tab = "rules" | "matches";

/** Detection: rule catalogue + generated rule matches (Phase 5). */
export function Detection() {
  const [tab, setTab] = useState<Tab>("rules");

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-xl font-semibold text-ink">Detection</h1>
          <p className="mt-1 text-sm text-muted">
            Declarative rules evaluated against every ingested event.
          </p>
        </div>
        <TabSwitcher tab={tab} onChange={setTab} />
      </div>

      {tab === "rules" ? <RulesPanel /> : <MatchesPanel />}
    </div>
  );
}

function TabSwitcher({ tab, onChange }: { tab: Tab; onChange: (tab: Tab) => void }) {
  const base = "flex items-center gap-2 rounded-md border px-3 py-1.5 text-sm";
  return (
    <div className="flex gap-2">
      <button
        type="button"
        onClick={() => onChange("rules")}
        className={`${base} ${
          tab === "rules"
            ? "border-accent/50 bg-accent/10 text-ink"
            : "border-edge text-muted hover:text-ink"
        }`}
      >
        <ShieldAlert className="h-3.5 w-3.5" />
        Rules
      </button>
      <button
        type="button"
        onClick={() => onChange("matches")}
        className={`${base} ${
          tab === "matches"
            ? "border-accent/50 bg-accent/10 text-ink"
            : "border-edge text-muted hover:text-ink"
        }`}
      >
        <BellRing className="h-3.5 w-3.5" />
        Matches
      </button>
    </div>
  );
}

function RulesPanel() {
  const { toast } = useToast();
  const { state } = useAuth();
  const [rules, setRules] = useState<DetectionRule[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [creating, setCreating] = useState(false);
  const canWrite = state.status === "authenticated" && state.user.permissions.includes("rules:write");

  const load = useCallback(async () => {
    try {
      setRules(await api.rules.list());
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load rules.");
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  const toggle = async (rule: DetectionRule) => {
    try {
      await api.rules.patch(rule.rule_id, { enabled: !rule.enabled });
      void load();
    } catch (err) {
      toast(err instanceof Error ? err.message : "Toggle failed.", "error");
    }
  };

  return (
    <>
      {error && (
        <div className="rounded-md border border-danger/40 bg-danger/5 px-4 py-3 text-sm text-danger">
          {error}
        </div>
      )}

      <Panel
        title="Rule catalogue"
        subtitle={`${rules.length} rules · ${rules.filter((r) => r.enabled).length} enabled`}
      >
        <div className="mb-4 flex justify-end">
          {canWrite && (
            <button
              type="button"
              onClick={() => setCreating((value) => !value)}
              className="flex items-center gap-1.5 rounded-md bg-accent px-3 py-1.5 text-sm font-semibold text-abyss hover:opacity-90"
            >
              <Plus className="h-3.5 w-3.5" />
              New rule
            </button>
          )}
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead>
              <tr className="border-b border-edge text-xs uppercase tracking-wider text-muted">
                <th className="px-3 py-2 font-medium">ID</th>
                <th className="px-3 py-2 font-medium">Name</th>
                <th className="px-3 py-2 font-medium">Mitre</th>
                <th className="px-3 py-2 font-medium">Group</th>
                <th className="px-3 py-2 font-medium">Thresh</th>
                <th className="px-3 py-2 font-medium">Severity</th>
                <th className="px-3 py-2 font-medium">Source</th>
                <th className="px-3 py-2 font-medium">Enabled</th>
              </tr>
            </thead>
            <tbody>
              {rules.map((rule) => (
                <tr key={rule.id} className="border-b border-edge/60">
                  <td className="px-3 py-2 font-mono text-xs text-accent">{rule.rule_id}</td>
                  <td className="px-3 py-2 text-ink">
                    <div className="font-medium">{rule.name}</div>
                    {rule.description && (
                      <div className="max-w-[320px] truncate text-xs text-faint">
                        {rule.description}
                      </div>
                    )}
                  </td>
                  <td className="px-3 py-2 font-mono text-xs text-muted">
                    {rule.mitre_technique ?? "—"}
                  </td>
                  <td className="px-3 py-2 font-mono text-xs text-muted">{rule.logic.group_by}</td>
                  <td className="px-3 py-2 font-mono text-xs text-muted">≥ {rule.logic.threshold}</td>
                  <td className="px-3 py-2">
                    <SeverityBadge severity={rule.severity} />
                  </td>
                  <td className="px-3 py-2 text-xs text-faint">
                    {rule.builtin ? "builtin" : rule.source ?? "custom"}
                  </td>
                  <td className="px-3 py-2">
                    <button
                      type="button"
                      onClick={() => void toggle(rule)}
                      className={`relative h-5 w-9 rounded-full transition-colors ${
                        rule.enabled ? "bg-success/70" : "bg-panel-2 border border-edge"
                      }`}
                      aria-label={`${rule.enabled ? "Disable" : "Enable"} ${rule.rule_id}`}
                    >
                      <span
                        className={`absolute top-0.5 h-4 w-4 rounded-full bg-white transition-all ${
                          rule.enabled ? "left-[18px]" : "left-0.5"
                        }`}
                      />
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Panel>

      {creating && canWrite && <CreateRuleForm onCreated={() => { void load(); setCreating(false); }} />}
    </>
  );
}

function CreateRuleForm({ onCreated }: { onCreated: () => void }) {
  const { toast } = useToast();
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [severity, setSeverity] = useState("medium");
  const [groupBy, setGroupBy] = useState("source_ip");
  const [threshold, setThreshold] = useState(5);
  const [windowSeconds, setWindowSeconds] = useState(300);
  const [aggregate, setAggregate] = useState("count");
  const [distinctField, setDistinctField] = useState("");
  const [field, setField] = useState("event_type");
  const [operator, setOperator] = useState("eq");
  const [value, setValue] = useState("authentication");
  const [technique, setTechnique] = useState("");
  const [saving, setSaving] = useState(false);

  const submit = async () => {
    setSaving(true);
    try {
      await api.rules.create({
        name,
        description: description || null,
        severity,
        logic: {
          conditions: [{ field, operator, value: coerceValue(value) }],
          group_by: groupBy,
          threshold: Number(threshold),
          time_window_seconds: Number(windowSeconds),
          aggregate,
          distinct_field: aggregate === "count_distinct" ? distinctField || null : null,
        },
        mitre_technique: technique || null,
      });
      toast("Rule created.", "success");
      onCreated();
    } catch (err) {
      toast(err instanceof Error ? err.message : "Failed to create rule.", "error");
    } finally {
      setSaving(false);
    }
  };

  return (
    <Panel title="New rule" subtitle="custom rules use the Cxxxx namespace">
      <div className="grid grid-cols-2 gap-4 md:grid-cols-4">
        <Field label="Name">
          <input value={name} onChange={(e) => setName(e.target.value)} placeholder="e.g. Web scanner"
            className={inputClass} />
        </Field>
        <Field label="Severity">
          <select value={severity} onChange={(e) => setSeverity(e.target.value)} className={inputClass}>
            {SEVERITIES.map((option) => (
              <option key={option} value={option}>{option}</option>
            ))}
          </select>
        </Field>
        <Field label="Field">
          <input value={field} onChange={(e) => setField(e.target.value)} placeholder="e.g. event_type"
            className={inputClass} />
        </Field>
        <Field label="Operator">
          <select value={operator} onChange={(e) => setOperator(e.target.value)} className={inputClass}>
            {["eq", "neq", "like", "in", "gt", "gte"].map((option) => (
              <option key={option} value={option}>{option}</option>
            ))}
          </select>
        </Field>
        <Field label="Value">
          <input value={value} onChange={(e) => setValue(e.target.value)} placeholder="authentication"
            className={inputClass} />
        </Field>
        <Field label="Group by">
          <select value={groupBy} onChange={(e) => setGroupBy(e.target.value)} className={inputClass}>
            {GROUP_BY_OPTIONS.map((option) => (
              <option key={option} value={option}>{option}</option>
            ))}
          </select>
        </Field>
        <Field label="Threshold ≥">
          <input type="number" min={1} value={threshold} onChange={(e) => setThreshold(Number(e.target.value))}
            className={inputClass} />
        </Field>
        <Field label="Window (seconds)">
          <input type="number" min={1} value={windowSeconds} onChange={(e) => setWindowSeconds(Number(e.target.value))}
            className={inputClass} />
        </Field>
        <Field label="Aggregate">
          <select value={aggregate} onChange={(e) => setAggregate(e.target.value)} className={inputClass}>
            <option value="count">count</option>
            <option value="count_distinct">count_distinct</option>
          </select>
        </Field>
        <Field label="Distinct field">
          <input value={distinctField} onChange={(e) => setDistinctField(e.target.value)}
            placeholder={aggregate === "count_distinct" ? "e.g. username" : "n/a"}
            disabled={aggregate !== "count_distinct"} className={inputClass} />
        </Field>
        <Field label="MITRE technique">
          <input value={technique} onChange={(e) => setTechnique(e.target.value)} placeholder="e.g. T1110"
            className={inputClass} />
        </Field>
      </div>
      <Field label="Description">
        <textarea value={description} onChange={(e) => setDescription(e.target.value)}
          className={`${inputClass} min-h-20`} placeholder="Why this rule exists" />
      </Field>

      <div className="mt-4 flex justify-end gap-2">
        <button type="button" onClick={onCreated}
          className="rounded-md border border-edge px-3 py-1.5 text-sm text-muted hover:text-ink">
          Cancel
        </button>
        <button type="button" onClick={() => void submit()} disabled={saving || !name}
          className="rounded-md bg-accent px-3 py-1.5 text-sm font-semibold text-abyss hover:opacity-90 disabled:opacity-40">
          {saving ? "Creating…" : "Create rule"}
        </button>
      </div>
    </Panel>
  );
}

const inputClass =
  "w-full rounded-md border border-edge bg-panel-2 px-3 py-1.5 text-sm text-ink outline-none focus:border-accent/60";

function Field({ label, children }: { label: string; children: ReactNode }) {
  return (
    <label className="flex flex-col gap-1 text-xs text-muted">
      {label}
      {children}
    </label>
  );
}

function coerceValue(value: string): string | number | boolean {
  const lowered = value.trim().toLowerCase();
  if (lowered === "true") return true;
  if (lowered === "false") return false;
  const numeric = Number(value);
  if (value.trim() !== "" && Number.isFinite(numeric)) return numeric;
  return value;
}

function MatchesPanel() {
  const [data, setData] = useState<RuleMatchPage | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [severity, setSeverity] = useState("");

  const load = useCallback(async () => {
    try {
      setData(await api.rules.matches({ severity, page: 1, page_size: 50 }));
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load matches.");
    }
  }, [severity]);

  useEffect(() => {
    void load();
  }, [load]);

  return (
    <Panel title="Rule matches" subtitle={data ? `${data.total} detections` : undefined}>
      <div className="mb-3 flex flex-wrap gap-2">
        <label className="flex items-center gap-2 text-xs text-muted">
          Severity
          <select value={severity} onChange={(e) => setSeverity(e.target.value)}
            className="rounded-md border border-edge bg-panel-2 px-2 py-1 text-sm text-ink outline-none">
            <option value="">All</option>
            {SEVERITIES.map((option) => (
              <option key={option} value={option}>{option}</option>
            ))}
          </select>
        </label>
      </div>

      {error && (
        <div className="rounded-md border border-danger/40 bg-danger/5 px-4 py-3 text-sm text-danger">{error}</div>
      )}

      <div className="overflow-x-auto">
        <table className="w-full text-left text-sm">
          <thead>
            <tr className="border-b border-edge text-xs uppercase tracking-wider text-muted">
              <th className="px-3 py-2 font-medium">Rule</th>
              <th className="px-3 py-2 font-medium">Match</th>
              <th className="px-3 py-2 font-medium">Count</th>
              <th className="px-3 py-2 font-medium">Window</th>
              <th className="px-3 py-2 font-medium">Severity</th>
              <th className="px-3 py-2 font-medium">Mitre</th>
              <th className="px-3 py-2 font-medium">Last seen</th>
            </tr>
          </thead>
          <tbody>
            {(data?.items ?? []).map((match) => (
              <tr key={match.id} className="border-b border-edge/60">
                <td className="px-3 py-2">
                  <span className="font-mono text-xs text-accent">{match.rule_code}</span>
                  <div className="text-xs text-muted">{match.rule_name}</div>
                </td>
                <td className="px-3 py-2 font-mono text-xs text-ink">{match.match_value}</td>
                <td className="px-3 py-2 font-mono text-xs text-ink">≥ {match.count}</td>
                <td className="px-3 py-2 font-mono text-xs text-faint">{match.window_seconds}s</td>
                <td className="px-3 py-2">
                  <SeverityBadge severity={match.severity} />
                </td>
                <td className="px-3 py-2 font-mono text-xs text-muted">{match.mitre_technique ?? "—"}</td>
                <td className="px-3 py-2 whitespace-nowrap font-mono text-xs text-faint">
                  {new Date(match.last_seen).toISOString().slice(0, 19)}
                </td>
              </tr>
            ))}
            {data && data.items.length === 0 && (
              <tr>
                <td colSpan={7} className="px-3 py-8 text-center text-sm text-faint">
                  No detections yet — ingest events or trigger a rule from Live Monitoring.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </Panel>
  );
}