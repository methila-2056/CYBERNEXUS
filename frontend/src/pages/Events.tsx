import { useCallback, useEffect, useState } from "react";
import type { ReactNode } from "react";
import { RefreshCw, Search, X } from "lucide-react";

import { SourceTypeBadge, SeverityBadge } from "@/components/ui/EventBadges";
import { Panel } from "@/components/ui/Panel";
import { useToast } from "@/components/ui/Toast";
import { api } from "@/lib/api";
import type { EventPage, SecurityEvent } from "@/types";

interface Filters {
  q: string;
  severity: string;
  source_type: string;
  username: string;
  source_ip: string;
}

const EMPTY_FILTERS: Filters = { q: "", severity: "", source_type: "", username: "", source_ip: "" };

const SAMPLE_EVENTS = [
  {
    family: "auth",
    event_id: "demo-brute-1",
    username: "svc_oracle",
    success: false,
    failure_reason: "invalid_password",
    source_ip: "203.0.113.45",
    source_name: "demo-collector",
    severity: "high",
    category: "authentication",
    raw_message: "5 failed SSH password attempts from 203.0.113.45 for svc_oracle",
  },
  {
    family: "network",
    event_id: "demo-portscan-1",
    source_ip: "10.0.0.77",
    destination_ip: "10.0.0.5",
    destination_port: 445,
    connection_count: 42,
    protocol: "tcp",
    source_name: "demo-collector",
    severity: "medium",
    raw_message: "42 connection attempts to closed port 445 within window",
  },
  {
    family: "auth",
    event_id: "demo-login-ok",
    username: "analyst",
    success: true,
    source_ip: "127.0.0.1",
    source_name: "demo-collector",
    severity: "info",
    raw_message: "Successful interactive login for analyst from 127.0.0.1",
  },
];

/** Live Monitoring: search + filter the normalized event stream. */
export function Events() {
  const { toast } = useToast();
  const [data, setData] = useState<EventPage | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [filters, setFilters] = useState<Filters>(EMPTY_FILTERS);
  const [page, setPage] = useState(1);
  const [selected, setSelected] = useState<SecurityEvent | null>(null);
  const [autoRefresh, setAutoRefresh] = useState(true);

  const load = useCallback(async (overrides?: Partial<Filters>) => {
    setLoading(true);
    try {
      const result = await api.events.list({
        ...filters,
        ...overrides,
        page,
        page_size: 50,
      });
      setData(result);
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load events.");
    } finally {
      setLoading(false);
    }
  }, [filters, page]);

  useEffect(() => {
    void load();
  }, [load]);

  useEffect(() => {
    if (!autoRefresh) return undefined;
    const timer = window.setInterval(() => void load(), 10000);
    return () => window.clearInterval(timer);
  }, [autoRefresh, load]);

  const applyFilter = (patch: Partial<Filters>) => {
    setPage(1);
    setFilters((prev) => ({ ...prev, ...patch }));
  };

  const ingestSamples = async () => {
    try {
      const result = await api.events.ingest(SAMPLE_EVENTS);
      toast(`Ingested ${result.ingested} sample events.`, "success");
      void load();
    } catch (err) {
      toast(err instanceof Error ? err.message : "Ingestion failed.", "error");
    }
  };

  const clearFilters = () => {
    setFilters(EMPTY_FILTERS);
    setPage(1);
  };

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-xl font-semibold text-ink">Live Monitoring</h1>
          <p className="mt-1 text-sm text-muted">
            Normalized security events across all sources.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <label className="flex items-center gap-2 text-xs text-muted">
            <input
              type="checkbox"
              checked={autoRefresh}
              onChange={(e) => setAutoRefresh(e.target.checked)}
              className="accent-accent"
            />
            Auto-refresh
          </label>
          <button
            type="button"
            onClick={() => void load()}
            className="rounded-md border border-edge px-3 py-1.5 text-sm text-muted hover:text-ink"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`} />
            Refresh
          </button>
          <button
            type="button"
            onClick={() => void ingestSamples()}
            className="rounded-md bg-accent px-3 py-1.5 text-sm font-semibold text-abyss hover:opacity-90"
          >
            Ingest demo events
          </button>
        </div>
      </div>

      <Panel title="Filter events" subtitle={data ? `${data.total} matching` : undefined}>
        <div className="flex flex-wrap items-end gap-3">
          <FilterInput
            label="Search"
            value={filters.q}
            onChange={(value) => applyFilter({ q: value })}
            placeholder="IP, user, host, text…"
            icon={<Search className="h-3.5 w-3.5" />}
          />
          <SelectFilter
            label="Severity"
            value={filters.severity}
            onChange={(value) => applyFilter({ severity: value })}
            options={["", "critical", "high", "medium", "low", "info"]}
          />
          <SelectFilter
            label="Source"
            value={filters.source_type}
            onChange={(value) => applyFilter({ source_type: value })}
            options={[
              "",
              "windows",
              "linux",
              "auth",
              "web",
              "api",
              "network",
              "suricata",
              "sysmon",
              "cloud",
              "container",
              "other",
            ]}
          />
          <FilterInput
            label="Username"
            value={filters.username}
            onChange={(value) => applyFilter({ username: value })}
            placeholder="any user"
          />
          <FilterInput
            label="Source IP"
            value={filters.source_ip}
            onChange={(value) => applyFilter({ source_ip: value })}
            placeholder="e.g. 10.0.0.5"
          />
          <button
            type="button"
            onClick={clearFilters}
            className="flex items-center gap-1 rounded-md border border-edge px-3 py-1.5 text-sm text-muted hover:text-ink"
          >
            <X className="h-3.5 w-3.5" />
            Clear
          </button>
        </div>
      </Panel>

      {error && (
        <div className="rounded-md border border-danger/40 bg-danger/5 px-4 py-3 text-sm text-danger">
          {error}
        </div>
      )}

      <Panel
        title="Event stream"
        subtitle={`page ${data?.page ?? 1} of ${data?.pages ?? 1}`}
      >
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead>
              <tr className="border-b border-edge text-xs uppercase tracking-wider text-muted">
                <th className="px-3 py-2 font-medium">Timestamp</th>
                <th className="px-3 py-2 font-medium">Type</th>
                <th className="px-3 py-2 font-medium">Source</th>
                <th className="px-3 py-2 font-medium">User</th>
                <th className="px-3 py-2 font-medium">Src → Dst</th>
                <th className="px-3 py-2 font-medium">Severity</th>
                <th className="px-3 py-2 font-medium">Event</th>
              </tr>
            </thead>
            <tbody>
              {(data?.items ?? []).map((event) => (
                <tr
                  key={event.id}
                  onClick={() => setSelected(event)}
                  className="cursor-pointer border-b border-edge/60 transition-colors hover:bg-panel-2"
                >
                  <td className="whitespace-nowrap px-3 py-2 font-mono text-xs text-faint">
                    {new Date(event.timestamp).toISOString().slice(0, 19)}
                  </td>
                  <td className="px-3 py-2">
                    <SourceTypeBadge source={event.source_type} />
                  </td>
                  <td className="px-3 py-2 text-xs text-muted">{event.hostname ?? "—"}</td>
                  <td className="px-3 py-2 text-xs text-ink">{event.username ?? "—"}</td>
                  <td className="whitespace-nowrap px-3 py-2 font-mono text-xs text-muted">
                    {event.source_ip ?? "?"} → {event.destination_ip ?? "?"}
                  </td>
                  <td className="px-3 py-2">
                    <SeverityBadge severity={event.severity} />
                  </td>
                  <td className="max-w-[220px] truncate px-3 py-2 text-xs text-muted">
                    {event.event_type ?? event.category ?? "—"}
                  </td>
                </tr>
              ))}
              {data && data.items.length === 0 && (
                <tr>
                  <td colSpan={7} className="px-3 py-8 text-center text-sm text-faint">
                    No events match the current filters.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>

        <div className="flex items-center justify-between border-t border-edge px-3 py-2">
          <span className="text-xs text-faint">Total: {data?.total ?? 0}</span>
          {data && data.pages > 1 && (
            <div className="flex items-center gap-2">
              <button
                type="button"
                disabled={page <= 1}
                onClick={() => setPage((p) => Math.max(1, p - 1))}
                className="rounded border border-edge px-2 py-1 text-xs text-muted disabled:opacity-40"
              >
                Prev
              </button>
              <span className="text-xs text-muted">{page} / {data.pages}</span>
              <button
                type="button"
                disabled={page >= data.pages}
                onClick={() => setPage((p) => Math.min(data.pages, p + 1))}
                className="rounded border border-edge px-2 py-1 text-xs text-muted disabled:opacity-40"
              >
                Next
              </button>
            </div>
          )}
        </div>
      </Panel>

      {selected && <EventDetail event={selected} onClose={() => setSelected(null)} />}
    </div>
  );
}

function FilterInput({
  label,
  value,
  onChange,
  placeholder,
  icon,
}: {
  label: string;
  value: string;
  onChange: (value: string) => void;
  placeholder?: string;
  icon?: ReactNode;
}) {
  return (
    <label className="flex min-w-40 flex-1 flex-col gap-1 text-xs text-muted">
      {label}
      <div className="relative">
        <input
          value={value}
          onChange={(e) => onChange(e.target.value)}
          placeholder={placeholder}
          className="w-full rounded-md border border-edge bg-panel-2 px-3 py-1.5 text-sm text-ink outline-none focus:border-accent/60"
        />
        {icon && (
          <span className="pointer-events-none absolute inset-y-0 right-2 flex items-center text-faint">
            {icon}
          </span>
        )}
      </div>
    </label>
  );
}

function SelectFilter({
  label,
  value,
  onChange,
  options,
}: {
  label: string;
  value: string;
  onChange: (value: string) => void;
  options: string[];
}) {
  return (
    <label className="flex min-w-32 flex-col gap-1 text-xs text-muted">
      {label}
      <select
        value={value}
        onChange={(e) => onChange(e.target.value)}
        className="rounded-md border border-edge bg-panel-2 px-3 py-1.5 text-sm text-ink outline-none focus:border-accent/60"
      >
        {options.map((option) => (
          <option key={option} value={option}>
            {option === "" ? "All" : option}
          </option>
        ))}
      </select>
    </label>
  );
}

function EventDetail({ event, onClose }: { event: SecurityEvent; onClose: () => void }) {
  const sections: Array<[string, Record<string, unknown>]> = [
    ["Identity", { username: event.username, hostname: event.hostname, user_agent: event.user_agent }],
    ["Network", {
      source_ip: event.source_ip,
      destination_ip: event.destination_ip,
      source_port: event.source_port,
      destination_port: event.destination_port,
      protocol: event.protocol,
      domain: event.domain,
      url: event.url,
    }],
    ["Endpoint", { process: event.process_name, pid: event.process_id, file_path: event.file_path, file_hash: event.file_hash }],
    ["Detection context", {
      category: event.category,
      mitre_tactic: event.mitre_tactic,
      mitre_technique: event.mitre_technique,
      confidence: event.confidence,
      risk_score: event.risk_score,
    }],
  ];

  return (
    <div className="fixed inset-0 z-40 flex justify-end bg-abyss/60" onClick={onClose}>
      <div
        className="h-full w-full max-w-lg overflow-y-auto border-l border-edge bg-panel p-6"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="mb-4 flex items-start justify-between">
          <div>
            <h2 className="text-lg font-semibold text-ink">Event #{event.id}</h2>
            <div className="mt-1 flex items-center gap-2">
              <SourceTypeBadge source={event.source_type} />
              <SeverityBadge severity={event.severity} />
            </div>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="rounded-md border border-edge p-1.5 text-muted hover:text-ink"
            aria-label="Close"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <dl className="space-y-4 text-sm">
          {sections.map(([title, entries]) => (
            <div key={title}>
              <dt className="mb-1 text-xs uppercase tracking-wider text-faint">{title}</dt>
              {Object.entries(entries).map(([key, value]) => (
                <div key={key} className="flex justify-between gap-4 border-b border-edge/40 py-1">
                  <span className="text-muted">{key}</span>
                  <span className="truncate font-mono text-xs text-ink">
                    {value === null || value === undefined || value === "" ? "—" : String(value)}
                  </span>
                </div>
              ))}
            </div>
          ))}
          <div>
            <dt className="mb-1 text-xs uppercase tracking-wider text-faint">Raw message</dt>
            <dd className="rounded-md bg-panel-2 p-3 font-mono text-xs leading-relaxed text-muted">
              {event.raw_message ?? "No raw message captured."}
            </dd>
          </div>
        </dl>
      </div>
    </div>
  );
}