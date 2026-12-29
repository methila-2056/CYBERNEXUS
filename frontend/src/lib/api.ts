import type {
  Alert,
  AlertNote,
  AlertPage,
  AttackPage,
  AuditLogEntry,
  DashboardSummary,
  DashboardTechniques,
  DashboardTimeline,
  DetectionRule,
  Endpoint,
  EndpointPage,
  EndpointStats,
  EventPage,
  Health,
  Incident,
  IncidentPage,
  IngestionResponse,
  LoginRequest,
  NetworkAnomaly,
  NetworkConnectionPage,
  NetworkOverview,
  RuleMatchPage,
  SecurityEvent,
  SimulateAttackRequest,
  SimulationResult,
  TokenResponse,
  UserProfile,
  WebOverview,
} from "@/types";

/** Base path for all versioned API calls (proxied to :8000 in dev). */
const API_BASE = "/api/v1";

const TOKEN_KEY = "cybernexus.access_token";

export function getAccessToken(): string | null {
  return window.localStorage.getItem(TOKEN_KEY);
}

export function setAccessToken(token: string | null): void {
  if (token) {
    window.localStorage.setItem(TOKEN_KEY, token);
  } else {
    window.localStorage.removeItem(TOKEN_KEY);
  }
}

export class ApiError extends Error {
  readonly status: number;

  constructor(message: string, status: number) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

function toQuery(params: Record<string, string | number | undefined>): string {
  const query = new URLSearchParams();
  Object.entries(params).forEach(([key, value]) => {
    if (value !== undefined && value !== "") query.set(key, String(value));
  });
  const suffix = query.toString() ? `?${query.toString()}` : "";
  return suffix;
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const token = getAccessToken();
  const headers: Record<string, string> = { Accept: "application/json" };
  if (token) headers.Authorization = `Bearer ${token}`;
  const mergedHeaders = { ...headers, ...(init?.headers as Record<string, string> | undefined) };

  let response: Response;
  try {
    response = await fetch(`${API_BASE}${path}`, { ...init, headers: mergedHeaders });
  } catch {
    // Network-level failure (backend down, proxy error).
    throw new ApiError("Unable to reach the CYBERNEXUS API", 0);
  }

  if (!response.ok) {
    let detail = response.statusText;
    try {
      const body = (await response.json()) as { detail?: string };
      if (body.detail) detail = body.detail;
    } catch {
      // Non-JSON error body; keep the status text.
    }
    throw new ApiError(detail, response.status);
  }

  if (response.status === 204) return undefined as T;
  return (await response.json()) as T;
}

function post<T>(path: string, body: unknown): Promise<T> {
  return request<T>(path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
}

export const api = {
  getHealth: () => request<Health>("/health"),

  login: (body: LoginRequest) => post<TokenResponse>("/auth/login", body),
  me: () => request<UserProfile>("/auth/me"),
  refresh: () => post<TokenResponse>("/auth/refresh", {}),

  listAuditLogs: () => request<AuditLogEntry[]>("/audit-logs"),

  events: {
    list: (params: Record<string, string | number | undefined>) => {
      const query = new URLSearchParams();
      Object.entries(params).forEach(([key, value]) => {
        if (value !== undefined && value !== "") query.set(key, String(value));
      });
      const suffix = query.toString() ? `?${query.toString()}` : "";
      return request<EventPage>(`/events${suffix}`);
    },
    get: (eventId: string) => request<SecurityEvent>(`/events/${eventId}`),
    ingest: (events: unknown) =>
      post<IngestionResponse>("/events", events),
  },

  dashboard: {
    summary: (windowHours = 24) =>
      request<DashboardSummary>(`/dashboard/summary?window_hours=${windowHours}`),
    timeline: (windowHours = 24) =>
      request<DashboardTimeline>(`/dashboard/timeline?window_hours=${windowHours}`),
    topTechniques: (limit = 8) =>
      request<DashboardTechniques>(`/dashboard/top-techniques?limit=${limit}`),
    recentEvents: (limit = 10) =>
      request<SecurityEvent[]>(`/dashboard/recent-events?limit=${limit}`),
  },

  rules: {
    list: () => request<DetectionRule[]>("/rules"),
    get: (ruleId: string) => request<DetectionRule>(`/rules/${ruleId}`),
    create: (payload: unknown) => post<DetectionRule>("/rules", payload),
    patch: (ruleId: string, payload: unknown) =>
      request<DetectionRule>(`/rules/${ruleId}`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      }),
    matches: (params: Record<string, string | number | undefined>) =>
      request<RuleMatchPage>(`/rules/matches${toQuery(params)}`),
  },

  alerts: {
    list: (params: Record<string, string | number | undefined>) =>
      request<AlertPage>(`/alerts${toQuery(params)}`),
    get: (alertId: string) => request<Alert>(`/alerts/${alertId}`),
    patch: (alertId: string, payload: unknown) =>
      request<Alert>(`/alerts/${alertId}`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      }),
    notes: (alertId: string) => request<AlertNote[]>(`/alerts/${alertId}/notes`),
    addNote: (alertId: string, note: string) =>
      post<AlertNote>(`/alerts/${alertId}/notes`, { note }),
  },

  incidents: {
    list: (params: Record<string, string | number | undefined>) =>
      request<IncidentPage>(`/incidents${toQuery(params)}`),
    get: (incidentId: string) => request<Incident>(`/incidents/${incidentId}`),
    create: (payload: unknown) => post<Incident>("/incidents", payload),
    patch: (incidentId: string, payload: unknown) =>
      request<Incident>(`/incidents/${incidentId}`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      }),
    attachAlert: (incidentId: string, alertId: string) =>
      post<Incident>(`/incidents/${incidentId}/alerts?alert_id=${alertId}`, {}),
    addNote: (incidentId: string, note: string) =>
      post<Incident>(`/incidents/${incidentId}/notes`, { note }),
  },

  endpoints: {
    list: (params: Record<string, string | number | undefined>) =>
      request<EndpointPage>(`/endpoints${toQuery(params)}`),
    stats: () => request<EndpointStats>("/endpoints/stats"),
    get: (endpointId: string) => request<Endpoint>(`/endpoints/${endpointId}`),
    patch: (endpointId: string, payload: unknown) =>
      request<Endpoint>(`/endpoints/${endpointId}`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      }),
    heartbeat: (endpointId: string, payload: unknown) =>
      post<Endpoint>(`/endpoints/${endpointId}/heartbeat`, payload),
  },

  network: {
    overview: (windowHours = 24) =>
      request<NetworkOverview>(`/network/overview?window_hours=${windowHours}`),
    anomalies: (windowHours = 24) =>
      request<NetworkAnomaly[]>(`/network/anomalies?window_hours=${windowHours}`),
    connections: (params: Record<string, string | number | undefined>) =>
      request<NetworkConnectionPage>(`/network/connections${toQuery(params)}`),
  },

  webSecurity: {
    overview: (windowHours = 24) =>
      request<WebOverview>(`/web-security/overview?window_hours=${windowHours}`),
    attacks: (params: Record<string, string | number | undefined>) =>
      request<AttackPage>(`/web-security/attacks${toQuery(params)}`),
    simulate: (payload: SimulateAttackRequest) => post<SimulationResult>("/web-security/simulate", payload),
  },
};