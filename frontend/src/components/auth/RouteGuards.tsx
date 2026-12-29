import type { ReactNode } from "react";
import { Navigate, useLocation } from "react-router-dom";

import { useAuth } from "@/lib/auth";

/** Guards console routes: redirects anonymous users to /login. */
export function RequireAuth({ children }: { children: ReactNode }) {
  const { state } = useAuth();
  const location = useLocation();

  if (state.status === "loading") {
    return (
      <div className="flex h-full items-center justify-center text-sm text-muted">
        Verifying session…
      </div>
    );
  }

  if (state.status === "anonymous") {
    return <Navigate to="/login" state={{ from: location.pathname }} replace />;
  }

  return <>{children}</>;
}

/** Keeps the login screen away from users who are already signed in. */
export function PublicOnly({ children }: { children: ReactNode }) {
  const { state } = useAuth();
  if (state.status === "authenticated") {
    return <Navigate to="/" replace />;
  }
  if (state.status === "loading") {
    return (
      <div className="flex h-screen items-center justify-center text-sm text-muted">
        Verifying session…
      </div>
    );
  }
  return <>{children}</>;
}