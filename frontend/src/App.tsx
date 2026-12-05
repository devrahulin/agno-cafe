import { useEffect, useState } from "react";
import { api } from "./api/client";
import { TopNav } from "./components/TopNav";
import type { AppRole, AuthSessionResponse } from "./types/api";
import { KdsView } from "./views/KdsView";
import { LoginView } from "./views/LoginView";
import { ManagerView } from "./views/ManagerView";
import { StudentView } from "./views/StudentView";

const SESSION_STORAGE_KEY = "agno_auth_session";

function loadStoredSession(): AuthSessionResponse | null {
  try {
    const raw = window.localStorage.getItem(SESSION_STORAGE_KEY);
    if (!raw) return null;
    return JSON.parse(raw) as AuthSessionResponse;
  } catch {
    return null;
  }
}

function defaultDemoRefTime(): string {
  const now = new Date();
  const y = now.getFullYear();
  const m = String(now.getMonth() + 1).padStart(2, "0");
  const d = String(now.getDate()).padStart(2, "0");
  return `${y}-${m}-${d}T12:55:00`;
}

function shiftIsoMinutes(iso: string, deltaMinutes: number): string {
  const dt = new Date(iso);
  if (Number.isNaN(dt.getTime())) return iso;
  dt.setMinutes(dt.getMinutes() + deltaMinutes);
  const y = dt.getFullYear();
  const m = String(dt.getMonth() + 1).padStart(2, "0");
  const d = String(dt.getDate()).padStart(2, "0");
  const hh = String(dt.getHours()).padStart(2, "0");
  const mm = String(dt.getMinutes()).padStart(2, "0");
  return `${y}-${m}-${d}T${hh}:${mm}:00`;
}

export default function App() {
  const [session, setSession] = useState<AuthSessionResponse | null>(loadStoredSession);
  const [role, setRole] = useState<AppRole>(() => {
    const stored = loadStoredSession();
    return stored ? stored.default_view : "student";
  });
  const [nlpMode, setNlpMode] = useState("fast_local");
  const [referenceTime, setReferenceTime] = useState<string>(defaultDemoRefTime);

  useEffect(() => {
    void api
      .getHealth()
      .then((res) => {
        setNlpMode(res.nlp_mode);
        if (res.demo_reference_time) {
          setReferenceTime(res.demo_reference_time);
        }
      })
      .catch(() => {
        // retain local fallback values if backend is starting
      });
  }, []);

  useEffect(() => {
    if (!session?.access_token) return;
    void api.getMe(session.access_token).catch(() => {
      window.localStorage.removeItem(SESSION_STORAGE_KEY);
      setSession(null);
    });
  }, [session?.access_token]);

  const handleAuthenticated = (nextSession: AuthSessionResponse) => {
    window.localStorage.setItem(SESSION_STORAGE_KEY, JSON.stringify(nextSession));
    setSession(nextSession);
    setRole(nextSession.default_view);
    window.location.hash = nextSession.default_view;
  };

  const handleLogout = () => {
    window.localStorage.removeItem(SESSION_STORAGE_KEY);
    setSession(null);
    window.location.hash = "";
  };

  const handleRoleChange = (nextRole: AppRole) => {
    if (!session || !session.allowed_views.includes(nextRole)) return;
    setRole(nextRole);
    window.location.hash = nextRole;
  };

  if (!session) {
    return <LoginView nlpMode={nlpMode} onAuthenticated={handleAuthenticated} />;
  }

  const activeView: AppRole = session.allowed_views.includes(role)
    ? role
    : session.default_view;

  return (
    <div
      className={
        activeView === "kds"
          ? "min-h-screen bg-[#0B0F17] text-[#F8FAFC]"
          : "min-h-screen bg-[#FAF8F5] text-[#18181B]"
      }
    >
      <TopNav
        session={session}
        role={activeView}
        onRoleChange={handleRoleChange}
        onLogout={handleLogout}
        nlpMode={nlpMode}
        referenceTime={referenceTime}
        onShiftClock={(mins) => setReferenceTime((prev) => shiftIsoMinutes(prev, mins))}
        onResetClock={() => setReferenceTime(defaultDemoRefTime())}
      />
      <main>
        {activeView === "student" && (
          <StudentView
            referenceTime={referenceTime}
            student={{ id: session.user_id, name: session.display_name }}
          />
        )}
        {activeView === "kds" && (
          <KdsView referenceTime={referenceTime} outlet={session.outlet ?? "canteen"} />
        )}
        {activeView === "manager" && (
          <ManagerView referenceTime={referenceTime} outlet={session.outlet ?? "canteen"} />
        )}
      </main>
    </div>
  );
}
