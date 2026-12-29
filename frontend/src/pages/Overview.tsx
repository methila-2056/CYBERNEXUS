import { useCallback, useEffect, useState } from "react";
import {
  Activity,
  ConciergeBell,
  Fingerprint,
  MonitorSmartphone,
  Radar,
  ShieldAlert,
  Siren,
  Users,
} from "lucide-react";

import {
  EventsTimelineChart,
  SeverityBarChart,
  SourceTypeChart,
  TechniquesChart,
} from "@/components/charts/EventCharts";
import { SeverityBadge, SourceTypeBadge } from "@/components/ui/EventBadges";
import { Panel } from "@/components/ui/Panel";
import { StatCard } from "@/components/ui/StatCard";
import { api } from "@/lib/api";
import type {
  DashboardSummary,
  DashboardTechniques,
  DashboardTimeline,
  SecurityEvent,
} from "@/types";

const WINDOW_HOURS = 24;

/** SOC Overview — live metrics computed from the normalized event store. */
export function Overview() {
  const [summary, setSummary] = useState<DashboardSummary | null>(null);
  const [timeline, setTimeline] = useState<DashboardTimeline | null>(null);
  const [techniques, setTechniques] = useState<DashboardTechniques | null>(null);
  const [recent, setRecent] = useState<SecurityEvent[]>([]);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    try {
      const [s, t, tech, r] = await Promise.all([
        api.dashboard.summary(WINDOW_HOURS),
        api.dashboard.timeline(WINDOW_HOURS),
        api.dashboard.topTechniques(8),
        api.dashboard.recentEvents(12),
      ]);
      setSummary(s);
      setTimeline(t);
      setTechniques(tech);
      setRecent(r);
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load dashboard.");
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  const severityTotal = (summary?.severity_counts ?? []).reduce((sum, item) => sum + item.count, 0);

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-xl font-semibold text-ink">Security Overview</h1>
          <p className="mt-1 text-sm text-muted">
            Live metrics from the normalized event store, last {WINDOW_HOURS}
            h window.
          </p>
        </div>
        <span className="flex items-center gap-2 rounded-md border border-edge bg-panel px-3 py-1.5 text-xs text-muted">
          <span className="h-2 w-2 animate-pulse rounded-full bg-success" />
          Real-time
        </span>
      </div>

      {error && (
        <div className="rounded-md border border-danger/40 bg-danger/5 px-4 py-3 text-sm text-danger">
          {error}
        </div>
      )}

      <div className="grid grid-cols-2 gap-4 md:grid-cols-4">
        <StatCard
          label="Events ingested"
          value={formatCount(summary?.events_total)}
          hint="all time"
          icon={Activity}
          tone="neutral"
        />
        <StatCard
          label="Events (24h)"
          value={formatCount(summary?.events_window)}
          hint={`${formatCount(severityTotal)} in-severity`}
          icon={Users}
          tone="low"
        />
        <StatCard
          label="High-risk events"
          value={formatCount(summary?.high_risk_events_window)}
          hint="risk score ≥ 70"
          icon={Radar}
          tone={summary && summary.high_risk_events_window > 0 ? "high" : "low"}
        />
        <StatCard
          label="Auth failures"
          value={formatCount(summary?.auth_failures_window)}
          hint="source_ip-based"
          icon={Fingerprint}
          tone={summary && summary.auth_failures_window > 0 ? "medium" : "low"}
        />
        <StatCard
          label="Source IPs (24h)"
          value={formatCount(summary?.unique_source_ips_window)}
          hint="distinct"
          icon={Fingerprint}
          tone="neutral"
        />
        <StatCard label="Active incidents" value="—" hint="Phase 6" icon={Siren} tone="critical" />
        <StatCard
          label="Open alerts"
          value="—"
          hint="Phase 6"
          icon={ConciergeBell}
          tone="medium"
        />
        <StatCard label="Endpoints online" value="—" hint="Phase 7" icon={MonitorSmartphone} tone="neutral" />
      </div>

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <Panel title="Events over time" subtitle={`last ${WINDOW_HOURS}h`}>
          {timeline ? <EventsTimelineChart points={timeline.points} /> : <ChartLoading />}
        </Panel>
        <Panel title="Severity distribution" subtitle={`${formatCount(severityTotal)} events`}>
          {summary ? <SeverityBarChart counts={summary.severity_counts} /> : <ChartLoading />}
        </Panel>
        <Panel title="Sources by family" subtitle="top families">
          {summary ? <SourceTypeChart counts={summary.source_type_counts} /> : <ChartLoading />}
        </Panel>
        <Panel title="Top detected techniques" subtitle="MITRE ATT&CK">
          {techniques ? <TechniquesChart techniques={techniques.techniques} /> : <ChartLoading />}
        </Panel>
      </div>

      <Panel title="Live event stream" subtitle="latest 12">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead>
              <tr className="border-b border-edge text-xs uppercase tracking-wider text-muted">
                <th className="px-3 py-2 font-medium">Time</th>
                <th className="px-3 py-2 font-medium">Source</th>
                <th className="px-3 py-2 font-medium">User</th>
                <th className="px-3 py-2 font-medium">IPs</th>
                <th className="px-3 py-2 font-medium">Severity</th>
                <th className="px-3 py-2 font-medium">Type</th>
              </tr>
            </thead>
            <tbody>
              {recent.map((event) => (
                <tr key={event.id} className="border-b border-edge/60">
                  <td className="whitespace-nowrap px-3 py-2 font-mono text-xs text-faint">
                    {new Date(event.timestamp).toISOString().slice(11, 19)}
                  </td>
                  <td className="px-3 py-2">
                    <SourceTypeBadge source={event.source_type} />
                  </td>
                  <td className="px-3 py-2 text-xs text-ink">{event.username ?? "—"}</td>
                  <td className="whitespace-nowrap px-3 py-2 font-mono text-xs text-muted">
                    {event.source_ip ?? "?"} → {event.destination_ip ?? "?"}
                  </td>
                  <td className="px-3 py-2">
                    <SeverityBadge severity={event.severity} />
                  </td>
                  <td className="max-w-[200px] truncate px-3 py-2 text-xs text-muted">
                    {event.event_type ?? event.category ?? "—"}
                  </td>
                </tr>
              ))}
              {recent.length === 0 && (
                <tr>
                  <td colSpan={6} className="px-3 py-8 text-center text-sm text-faint">
                    No events streamed yet — ingest demo events from Live Monitoring.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </Panel>

      <div className="flex items-start gap-3 rounded-md border border-warn/40 bg-warn/5 px-4 py-3 text-xs text-muted">
        <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0 text-warn" />
        <span>
          Detection coverage, risk scores, and MITRE mappings are shown only when
          computed from real, documented rules — no overstated coverage before the
          detection engine ships (Phase 5).
        </span>
      </div>
    </div>
  );
}

function formatCount(value: number | undefined): string {
  if (value === undefined) return "—";
  return new Intl.NumberFormat("en-US").format(value);
}

function ChartLoading() {
  return (
    <div className="flex h-[200px] items-center justify-center text-xs text-faint">
      <div className="flex items-center gap-2">
        <Activity className="h-4 w-4 animate-pulse" />
        Loading…
      </div>
    </div>
  );
}