import { Activity } from "lucide-react";

const SEVERITY_TONES: Record<string, string> = {
  critical: "bg-sev-critical/15 text-sev-critical border-sev-critical/40",
  high: "bg-sev-high/15 text-sev-high border-sev-high/40",
  medium: "bg-sev-medium/15 text-sev-medium border-sev-medium/40",
  low: "bg-sev-low/15 text-sev-low border-sev-low/40",
  info: "bg-panel-2 text-faint border-edge",
};

export function SeverityBadge({ severity }: { severity: string }) {
  const tone = SEVERITY_TONES[severity] ?? SEVERITY_TONES.info;
  return (
    <span
      className={`inline-flex items-center rounded px-1.5 py-0.5 text-[10px] font-semibold uppercase tracking-wide border ${tone}`}
    >
      {severity}
    </span>
  );
}

export function SourceTypeBadge({ source }: { source: string }) {
  return (
    <span className="inline-flex items-center gap-1 rounded border border-edge bg-panel-2 px-1.5 py-0.5 text-[10px] font-medium text-muted">
      <Activity className="h-2.5 w-2.5" />
      {source}
    </span>
  );
}