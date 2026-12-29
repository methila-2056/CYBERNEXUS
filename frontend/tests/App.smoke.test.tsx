import { render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import App from "@/App";

const PROFILE = {
  id: 2,
  username: "analyst",
  email: "analyst@cybernexus.dev",
  full_name: "SOC Analyst",
  role_id: 2,
  role_name: "soc_analyst",
  is_active: true,
  is_locked: false,
  last_login_at: null,
  created_at: new Date().toISOString(),
  permissions: ["auth:read", "dashboard:read", "events:read", "alerts:read"],
};

function mockAuthenticatedFetch() {
  return vi.fn((input: RequestInfo | URL) => {
    const url = String(input);
    if (url.endsWith("/auth/me")) {
      return Promise.resolve({
        ok: true,
        status: 200,
        json: () => Promise.resolve(PROFILE),
      } as Response);
    }
    return Promise.reject(new Error("backend absent"));
  });
}

describe("CYBERNEXUS app shell", () => {
  beforeEach(() => {
    window.localStorage.setItem("cybernexus.access_token", "unit-test-token");
    vi.stubGlobal("fetch", mockAuthenticatedFetch());
  });

  afterEach(() => {
    vi.unstubAllGlobals();
    window.localStorage.clear();
  });

  it("renders the sidebar branding and headline navigation links", async () => {
    render(<App />);

    expect(await screen.findByText("CYBERNEXUS")).toBeInTheDocument();
    expect(screen.getByText("Security Command Center")).toBeInTheDocument();

    expect(screen.getByRole("link", { name: /overview/i })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /alerts/i })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /incidents/i })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /threat hunting/i })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: /settings/i })).toBeInTheDocument();
  });

  it("renders the overview dashboard on the index route", async () => {
    render(<App />);

    expect(await screen.findByRole("heading", { name: "Security Overview" })).toBeInTheDocument();
    expect(screen.getByText("Live event stream")).toBeInTheDocument();
    expect(screen.getByText("Events ingested")).toBeInTheDocument();
  });

  it("renders the signed-in user in the status bar", async () => {
    render(<App />);

    expect(await screen.findByText("analyst")).toBeInTheDocument();
    expect(screen.getByText("soc_analyst")).toBeInTheDocument();
  });

  it("renders a module placeholder for a scaffolded route", async () => {
    window.history.pushState({}, "", "/threat-hunting");
    render(<App />);

    expect(await screen.findByRole("heading", { name: "Threat Hunting" })).toBeInTheDocument();
    expect(screen.getByText(/lands in Phase 14/i)).toBeInTheDocument();
  });

  it("redirects anonymous users to the login screen", async () => {
    window.localStorage.clear();
    vi.stubGlobal(
      "fetch",
      vi.fn(() => Promise.reject(new Error("no token, no profile"))),
    );

    render(<App />);

    await waitFor(() => {
      expect(
        screen.getByRole("button", { name: /sign in/i }),
      ).toBeInTheDocument();
    });
  });
});