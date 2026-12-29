import { BrowserRouter, Route, Routes } from "react-router-dom";

import { RequireAuth, PublicOnly } from "@/components/auth/RouteGuards";
import { AppLayout } from "@/components/layout/AppLayout";
import { ToastProvider } from "@/components/ui/Toast";
import { AuthProvider } from "@/lib/auth";
import { NAV_ITEMS } from "@/lib/navigation";
import { Login } from "@/pages/Login";
import { ModulePlaceholder } from "@/pages/ModulePlaceholder";
import { NotFound } from "@/pages/NotFound";
import { Overview } from "@/pages/Overview";
import { Events } from "@/pages/Events";
import { Detection } from "@/pages/Detection";
import { Alerts } from "@/pages/Alerts";
import { Incidents } from "@/pages/Incidents";
import { Endpoints } from "@/pages/Endpoints";
import { Network } from "@/pages/Network";
import { WebSecurity } from "@/pages/WebSecurity";

const BUILT_IN_PAGES = new Set([
  "/",
  "/monitoring",
  "/detection",
  "/alerts",
  "/incidents",
  "/endpoints",
  "/network",
  "/web-security",
]);

const PLACEHOLDERS = NAV_ITEMS.filter((item) => !BUILT_IN_PAGES.has(item.path));

export default function App() {
  return (
    <BrowserRouter>
      <ToastProvider>
        <AuthProvider>
          <Routes>
            <Route
              path="/login"
              element={
                <PublicOnly>
                  <Login />
                </PublicOnly>
              }
            />

            <Route
              element={
                <RequireAuth>
                  <AppLayout />
                </RequireAuth>
              }
            >
              <Route index element={<Overview />} />
              <Route path="monitoring" element={<Events />} />
              <Route path="detection" element={<Detection />} />
              <Route path="alerts" element={<Alerts />} />
              <Route path="incidents" element={<Incidents />} />
              <Route path="endpoints" element={<Endpoints />} />
              <Route path="network" element={<Network />} />
              <Route path="web-security" element={<WebSecurity />} />
              {PLACEHOLDERS.map((item) => (
                <Route
                  key={item.path}
                  path={item.path.slice(1)}
                  element={<ModulePlaceholder />}
                />
              ))}
              <Route path="*" element={<NotFound />} />
            </Route>
          </Routes>
        </AuthProvider>
      </ToastProvider>
    </BrowserRouter>
  );
}