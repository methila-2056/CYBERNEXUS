import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  Cell,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import type {
  SeverityCount,
  SourceTypeCount,
  TechniqueCount,
  TimelinePoint,
} from "@/types";

const SEVERITY_COLORS: Record<string, string> = {
  critical: "#ef4444",
  high: "#fb923c",
  medium: "#facc15",
  low: "#4ade80",
  info: "#64748b",
};

const SERIES_COLORS = ["#22d3ee", "#a78bfa", "#fb7185", "#fbbf24", "#34d399", "#60a5fa"];

const TOOLTIP_STYLE = {
  background: "#0f172a",
  border: "1px solid #1e293b",
  borderRadius: 8,
  fontSize: 12,
} as const;

function hourLabel(value: string): string {
  const date = new Date(value);
  return `${String(date.getHours()).padStart(2, "0")}:00`;
}

export function EventsTimelineChart({ points }: { points: TimelinePoint[] }) {
  const data = points.map((point) => ({ ...point, label: hourLabel(point.bucket) }));
  return (
    <ResponsiveContainer width="100%" height={200}>
      <AreaChart data={data} margin={{ top: 8, right: 8, left: -20, bottom: 0 }}>
        <defs>
          <linearGradient id="eventFill" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor="#22d3ee" stopOpacity={0.5} />
            <stop offset="100%" stopColor="#22d3ee" stopOpacity={0} />
          </linearGradient>
        </defs>
        <XAxis dataKey="label" tick={{ fill: "#64748b", fontSize: 11 }} axisLine={false} tickLine={false} />
        <YAxis tick={{ fill: "#64748b", fontSize: 11 }} axisLine={false} tickLine={false} allowDecimals={false} />
        <Tooltip contentStyle={TOOLTIP_STYLE} labelStyle={{ color: "#94a3b8" }} />
        <Area type="monotone" dataKey="count" stroke="#22d3ee" strokeWidth={2} fill="url(#eventFill)" />
      </AreaChart>
    </ResponsiveContainer>
  );
}

export function SeverityBarChart({ counts }: { counts: SeverityCount[] }) {
  const data = counts.filter((item) => item.count > 0 || item.severity !== "info");
  return (
    <ResponsiveContainer width="100%" height={200}>
      <BarChart data={data} margin={{ top: 8, right: 8, left: -20, bottom: 0 }}>
        <XAxis dataKey="severity" tick={{ fill: "#64748b", fontSize: 11 }} axisLine={false} tickLine={false} />
        <YAxis tick={{ fill: "#64748b", fontSize: 11 }} axisLine={false} tickLine={false} allowDecimals={false} />
        <Tooltip contentStyle={TOOLTIP_STYLE} labelStyle={{ color: "#94a3b8" }} cursor={{ fill: "#1e293b66" }} />
        <Bar dataKey="count" radius={[4, 4, 0, 0]}>
          {data.map((item) => (
            <Cell key={item.severity} fill={SEVERITY_COLORS[item.severity] ?? "#64748b"} />
          ))}
        </Bar>
      </BarChart>
    </ResponsiveContainer>
  );
}

export function SourceTypeChart({ counts }: { counts: SourceTypeCount[] }) {
  const data = counts.slice(0, 6);
  if (data.length === 0) {
    return <ChartEmpty />;
  }
  return (
    <ResponsiveContainer width="100%" height={200}>
      <PieChart>
        <Tooltip contentStyle={TOOLTIP_STYLE} />
        <Pie
          data={data}
          dataKey="count"
          nameKey="source_type"
          innerRadius={45}
          outerRadius={75}
          paddingAngle={2}
        >
          {data.map((item, index) => (
            <Cell key={item.source_type} fill={SERIES_COLORS[index % SERIES_COLORS.length]} />
          ))}
        </Pie>
      </PieChart>
    </ResponsiveContainer>
  );
}

export function TechniquesChart({ techniques }: { techniques: TechniqueCount[] }) {
  const data = techniques.map((item) => ({
    ...item,
    label: item.technique ?? "unmapped",
  }));
  if (data.length === 0) {
    return <ChartEmpty />;
  }
  return (
    <ResponsiveContainer width="100%" height={200}>
      <BarChart
        data={data}
        layout="vertical"
        margin={{ top: 8, right: 16, left: 28, bottom: 0 }}
      >
        <XAxis type="number" tick={{ fill: "#64748b", fontSize: 11 }} axisLine={false} tickLine={false} allowDecimals={false} />
        <YAxis
          type="category"
          dataKey="label"
          width={72}
          tick={{ fill: "#64748b", fontSize: 11 }}
          axisLine={false}
          tickLine={false}
        />
        <Tooltip contentStyle={TOOLTIP_STYLE} labelStyle={{ color: "#94a3b8" }} cursor={{ fill: "#1e293b66" }} />
        <Bar dataKey="count" fill="#a78bfa" radius={[0, 4, 4, 0]} />
      </BarChart>
    </ResponsiveContainer>
  );
}

function ChartEmpty() {
  return (
    <div className="flex h-[200px] items-center justify-center rounded-md border border-dashed border-edge-strong text-xs text-faint">
      No data in the current window yet.
    </div>
  );
}
