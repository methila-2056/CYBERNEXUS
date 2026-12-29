export interface Health {
  status: "ok" | "degraded";
  database: "ok" | "error";
  app: string;
  version: string;
}

export interface TokenResponse {
  access_token: string;
  token_type: string;
  expires_in_minutes: number;
}

export interface LoginRequest {
  identifier: string;
  password: string;
}

export interface UserProfile {
  id: number;
  username: string;
  email: string;
  full_name: string | null;
  role_id: number;
  role_name: string;
  is_active: boolean;
  is_locked: boolean;
  last_login_at: string | null;
  created_at: string;
  permissions: string[];
}

export interface AuditLogEntry {
  id: number;
  user_id: number | null;
  action: string;
  resource_type: string | null;
  resource_id: string | null;
  details: Record<string, unknown> | null;
  ip_address: string | null;
  user_agent: string | null;
  created_at: string;
}

export type BackendState =
  | { kind: "checking" }
  | { kind: "online"; health: Health }
  | { kind: "degraded"; health: Health }
  | { kind: "offline" };

export type AuthState =
  | { status: "loading" }
  | { status: "authenticated"; user: UserProfile }
  | { status: "anonymous" };

export interface SecurityEvent {
  id: number;
  event_id: string | null;
  timestamp: string;
  source_type: string;
  source_name: string | null;
  hostname: string | null;
  username: string | null;
  source_ip: string | null;
  destination_ip: string | null;
  source_port: number | null;
  destination_port: number | null;
  protocol: string | null;
  event_type: string | null;
  category: string | null;
  severity: string;
  raw_message: string | null;
  normalized_data: Record<string, unknown> | null;
  process_name: string | null;
  process_id: number | null;
  file_path: string | null;
  file_hash: string | null;
  domain: string | null;
  url: string | null;
  user_agent: string | null;
  mitre_tactic: string | null;
  mitre_technique: string | null;
  confidence: number;
  risk_score: number;
  ingested_at: string;
}

export interface EventPage {
  items: SecurityEvent[];
  total: number;
  page: number;
  page_size: number;
  pages: number;
}

export interface IngestionResponse {
  ingested: number;
  duplicated: number;
  event_ids: string[];
}

export interface SeverityCount {
  severity: string;
  count: number;
}

export interface SourceTypeCount {
  source_type: string;
  count: number;
}

export interface TimelinePoint {
  bucket: string;
  count: number;
}

export interface TechniqueCount {
  technique: string | null;
  tactic: string | null;
  count: number;
}

export interface DashboardSummary {
  generated_at: string;
  window_hours: number;
  events_total: number;
  events_window: number;
  auth_failures_window: number;
  unique_source_ips_window: number;
  high_risk_events_window: number;
  severity_counts: SeverityCount[];
  source_type_counts: SourceTypeCount[];
}

export interface DashboardTimeline {
  window_hours: number;
  points: TimelinePoint[];
}

export interface DashboardTechniques {
  techniques: TechniqueCount[];
}

export interface RuleCondition {
  field: string;
  operator: string;
  value: string | number | boolean | null | unknown[] | undefined;
}

export interface RuleLogic {
  conditions: RuleCondition[];
  group_by: string;
  threshold: number;
  time_window_seconds: number;
  aggregate: string;
  distinct_field: string | null;
}

export interface DetectionRule {
  id: number;
  rule_id: string;
  name: string;
  description: string | null;
  category: string | null;
  severity: string;
  logic: RuleLogic;
  doc: Record<string, unknown> | null;
  version: number;
  author: string | null;
  source: string | null;
  builtin: boolean;
  enabled: boolean;
  mitre_tactic: string | null;
  mitre_technique: string | null;
  mitre_technique_name: string | null;
  updated_at: string;
}

export interface RuleMatch {
  id: number;
  rule_id: number;
  rule_name: string | null;
  rule_code: string | null;
  security_event_id: number;
  match_key: string;
  match_value: string | null;
  count: number;
  window_seconds: number;
  severity: string;
  mitre_technique: string | null;
  first_seen: string;
  last_seen: string;
  created_at: string;
}

export interface RuleMatchPage {
  items: RuleMatch[];
  total: number;
  page: number;
  page_size: number;
  pages: number;
}

export interface AlertNote {
  id: number;
  user_id: number | null;
  author_name: string | null;
  note: string;
  created_at: string;
}

export interface Alert {
  id: number;
  alert_id: string;
  title: string;
  description: string | null;
  severity: string;
  confidence: number;
  risk_score: number;
  event_ids: number[] | null;
  rule_id: number | null;
  rule_code: string | null;
  rule_name: string | null;
  source: string | null;
  affected_asset: string | null;
  status: string;
  assignee_id: number | null;
  assignee_name: string | null;
  created_at: string;
  updated_at: string;
  resolved_at: string | null;
  note_count: number | null;
}

export interface AlertPage {
  items: Alert[];
  total: number;
  page: number;
  page_size: number;
  pages: number;
}

export interface Incident {
  id: number;
  incident_id: string;
  title: string;
  category: string | null;
  severity: string;
  status: string;
  owner_id: number | null;
  owner_name: string | null;
  resolution: string | null;
  affected_assets: string[] | null;
  related_alert_ids: number[] | null;
  related_event_ids: number[] | null;
  iocs: string[] | null;
  mitre_techniques: string[] | null;
  notes: { author: string; note: string; at: string }[] | null;
  response_actions: unknown[] | null;
  created_at: string;
  updated_at: string;
  resolved_at: string | null;
  alert_count: number | null;
  event_count: number | null;
}

export interface IncidentPage {
  items: Incident[];
  total: number;
  page: number;
  page_size: number;
  pages: number;
}

export interface Endpoint {
  id: number;
  endpoint_id: string;
  hostname: string;
  os: string | null;
  os_version: string | null;
  ip_address: string | null;
  mac_address: string | null;
  agent_status: string;
  last_seen: string | null;
  risk_level: string;
  logged_in_user: string | null;
  process_count: number | null;
  security_status: Record<string, unknown> | null;
  created_at: string;
  updated_at: string;
}

export interface EndpointPage {
  items: Endpoint[];
  total: number;
  page: number;
  page_size: number;
  pages: number;
}

export interface EndpointStats {
  total: number;
  online: number;
  offline: number;
  unknown: number;
  by_risk: Record<string, number>;
}

export interface ProtocolCount {
  protocol: string;
  count: number;
}

export interface StatusCount {
  status: string;
  count: number;
}

export interface TopTalker {
  source_ip: string | null;
  destination_ip: string | null;
  protocol: string | null;
  count: number;
}

export interface TopSource {
  source_ip: string | null;
  count: number;
}

export interface NetworkOverview {
  generated_at: string;
  window_hours: number;
  flows_total: number;
  flows_all_time: number;
  bytes_total: number;
  packets_total: number;
  distinct_destinations: number;
  distinct_sources: number;
  protocols: ProtocolCount[];
  statuses: StatusCount[];
  top_connections: TopTalker[];
  top_sources: TopSource[];
}

export interface NetworkAnomaly {
  kind: string;
  severity: string;
  technique: string | null;
  tactic: string | null;
  title: string;
  description: string;
  entities: Record<string, string | null>;
  count: number;
}

export interface NetworkConnection {
  id: number;
  event_id: number | null;
  timestamp: string;
  source_ip: string | null;
  destination_ip: string | null;
  source_port: number | null;
  destination_port: number | null;
  protocol: string | null;
  bytes_in: number | null;
  bytes_out: number | null;
  packets: number | null;
  connection_count: number | null;
  dns_query: string | null;
  dns_response: string | null;
  status: string | null;
  severity: string | null;
  risk_score: number;
  mitre_technique: string | null;
  hostname: string | null;
}

export interface NetworkConnectionPage {
  items: NetworkConnection[];
  total: number;
  page: number;
  page_size: number;
  pages: number;
}

export interface SeverityCountItem {
  severity: string;
  count: number;
}

export interface TechniqueCountItem {
  technique: string;
  count: number;
}

export interface EventTypeCountItem {
  event_type: string;
  count: number;
}

export interface DetectionCount {
  rule_id: string;
  rule_name: string;
  count: number;
}

export interface WebOverview {
  generated_at: string;
  window_hours: number;
  attacks_total: number;
  attacks_all_time: number;
  severity_counts: SeverityCountItem[];
  technique_counts: TechniqueCountItem[];
  event_type_counts: EventTypeCountItem[];
  detections: DetectionCount[];
}

export interface AttackPage {
  items: SecurityEvent[];
  total: number;
  page: number;
  page_size: number;
  pages: number;
}

export interface SimulateAttackRequest {
  technique: string;
  target_url?: string;
  source_ip?: string;
}

export interface SimulationResult {
  technique: string;
  ingested: number;
  duplicated: number;
  events: SecurityEvent[];
}