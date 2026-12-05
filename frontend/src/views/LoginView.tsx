import { useState } from "react";
import {
  AlertTriangle,
  ChefHat,
  GraduationCap,
  KeyRound,
  LogIn,
  Sparkles,
  UserPlus,
} from "lucide-react";
import { api } from "../api/client";
import type { AuthSessionResponse, PortalType } from "../types/api";

interface LoginViewProps {
  nlpMode: string;
  onAuthenticated: (session: AuthSessionResponse) => void;
}

export function LoginView({ nlpMode, onAuthenticated }: LoginViewProps) {
  const [portal, setPortal] = useState<PortalType>("student");
  const [studentMode, setStudentMode] = useState<"login" | "register">("login");

  const [username, setUsername] = useState("");
  const [displayName, setDisplayName] = useState("");
  const [password, setPassword] = useState("");
  const [loading, setLoading] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const switchPortal = (next: PortalType) => {
    setPortal(next);
    setStudentMode("login");
    setUsername("");
    setDisplayName("");
    setPassword("");
    setErrorMsg(null);
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setErrorMsg(null);
    setLoading(true);
    try {
      const session =
        portal === "student" && studentMode === "register"
          ? await api.registerStudent({
            username: username.trim(),
            display_name: displayName.trim(),
            password,
          })
          : await api.login({
            portal,
            username: username.trim(),
            password,
          });
      onAuthenticated(session);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Authentication failed");
    } finally {
      setLoading(false);
    }
  };

  const isCafe = portal === "cafe";

  return (
    <div className="flex min-h-screen flex-col items-center justify-center bg-[#FAF8F5] px-4 py-10 text-[#18181B]">
      <div className="w-full max-w-[460px]">
        {/* Brand Header */}
        <div className="mb-6 text-center">
          <div className="mx-auto mb-3 flex h-12 w-12 items-center justify-center rounded-2xl bg-[#EA580C] text-lg font-extrabold text-white shadow-sm">
            AF
          </div>
          <h1 className="text-2xl font-extrabold tracking-tight text-[#18181B]">
            Agno Food
          </h1>
          <p className="mt-1 text-sm text-[#52525B]">
            Smart Campus Canteen • Voice Pre-Order, Batched KDS &amp; Waste Analytics
          </p>
          <div className="mt-2 inline-flex items-center gap-1.5 rounded-full border border-[#E6E0D8] bg-white px-3 py-1 text-[11px] font-medium text-[#52525B]">
            <Sparkles className="h-3 w-3 text-[#10B981]" />
            <span>NLP Engine:</span>
            <span className="font-mono-tabular font-semibold text-[#18181B]">
              {nlpMode}
            </span>
          </div>
        </div>

        {/* Main Portal Card */}
        <div
          className={`rounded-2xl border p-6 shadow-sm transition-colors ${isCafe
            ? "border-[#273248] bg-[#0B0F17] text-[#F8FAFC]"
            : "border-[#E6E0D8] bg-white text-[#18181B]"
            }`}
        >
          {/* Portal Switch Tabs: Student vs Cafe */}
          <div
            className={`mb-5 grid grid-cols-2 gap-1.5 rounded-xl p-1 ${isCafe ? "bg-[#131A26]" : "bg-[#F3EFEA]"
              }`}
          >
            <button
              type="button"
              onClick={() => switchPortal("student")}
              className={`flex items-center justify-center gap-2 rounded-lg py-2.5 text-xs font-bold transition sm:text-sm ${!isCafe
                ? "bg-[#EA580C] text-white shadow-sm"
                : "text-[#94A3B8] hover:text-white"
                }`}
            >
              <GraduationCap className="h-4 w-4" />
              <span>Student Login</span>
            </button>
            <button
              type="button"
              onClick={() => switchPortal("cafe")}
              className={`flex items-center justify-center gap-2 rounded-lg py-2.5 text-xs font-bold transition sm:text-sm ${isCafe
                ? "bg-[#38BDF8] text-[#0B0F17] shadow-sm"
                : "text-[#52525B] hover:text-[#18181B]"
                }`}
            >
              <ChefHat className="h-4 w-4" />
              <span>Cafe Login</span>
            </button>
          </div>

          {!isCafe && (
            <div className="mb-4 flex items-center justify-between border-b border-[#E6E0D8] pb-3">
              <span className="text-xs font-semibold text-[#52525B]">
                {studentMode === "login"
                  ? "Sign in with your Campus Roll ID"
                  : "Create a new Student account"}
              </span>
              <button
                type="button"
                onClick={() => {
                  setStudentMode((m) => (m === "login" ? "register" : "login"));
                  setErrorMsg(null);
                }}
                className="flex items-center gap-1 text-xs font-bold text-[#EA580C] hover:underline"
              >
                {studentMode === "login" ? (
                  <>
                    <UserPlus className="h-3.5 w-3.5" />
                    <span>New Student</span>
                  </>
                ) : (
                  <>
                    <LogIn className="h-3.5 w-3.5" />
                    <span>Existing Student</span>
                  </>
                )}
              </button>
            </div>
          )}

          {isCafe && (
            <div className="mb-4 border-b border-[#273248] pb-3 text-xs text-[#94A3B8]">
              Canteen Staff &amp; Manager access for live Kitchen Display (KDS), QR handover, and Analytics.
            </div>
          )}

          {errorMsg && (
            <div
              className={`mb-4 flex items-center gap-2 rounded-xl border px-3.5 py-2.5 text-xs font-semibold ${isCafe
                ? "border-[#F43F5E]/40 bg-[#F43F5E]/15 text-[#FDA4AF]"
                : "border-[#EF4444]/30 bg-[#FEF2F2] text-[#991B1B]"
                }`}
            >
              <AlertTriangle className="h-4 w-4 shrink-0" />
              <span>{errorMsg}</span>
            </div>
          )}

          <form onSubmit={(e) => void handleSubmit(e)} className="space-y-3.5">
            <div>
              <label
                htmlFor="login-username"
                className={`mb-1 block text-xs font-bold ${isCafe ? "text-[#CBD5E1]" : "text-[#18181B]"
                  }`}
              >
                {isCafe ? "Cafe Staff / Manager ID" : "Student Roll / Campus ID"}
              </label>
              <input
                id="login-username"
                type="text"
                required
                value={username}
                onChange={(e) => setUsername(e.target.value)}
                placeholder={isCafe ? "Enter cafe ID" : "Enter student roll ID"}
                className={`font-mono-tabular w-full rounded-xl border px-3.5 py-2.5 text-sm focus:outline-none ${isCafe
                  ? "border-[#273248] bg-[#131A26] text-white placeholder-[#64748B] focus:border-[#38BDF8]"
                  : "border-[#E6E0D8] bg-[#FAF8F5] text-[#18181B] placeholder-[#71717A] focus:border-[#EA580C] focus:bg-white"
                  }`}
              />
            </div>

            {!isCafe && studentMode === "register" && (
              <div>
                <label
                  htmlFor="register-name"
                  className="mb-1 block text-xs font-bold text-[#18181B]"
                >
                  Full Name
                </label>
                <input
                  id="register-name"
                  type="text"
                  required
                  value={displayName}
                  onChange={(e) => setDisplayName(e.target.value)}
                  placeholder="e.g. Rohan Verma"
                  className="w-full rounded-xl border border-[#E6E0D8] bg-[#FAF8F5] px-3.5 py-2.5 text-sm text-[#18181B] placeholder-[#71717A] focus:border-[#EA580C] focus:bg-white focus:outline-none"
                />
              </div>
            )}

            <div>
              <label
                htmlFor="login-password"
                className={`mb-1 block text-xs font-bold ${isCafe ? "text-[#CBD5E1]" : "text-[#18181B]"
                  }`}
              >
                {isCafe ? "Staff PIN" : "PIN / Password"}
              </label>
              <div className="relative">
                <KeyRound
                  className={`pointer-events-none absolute left-3 top-3 h-4 w-4 ${isCafe ? "text-[#64748B]" : "text-[#71717A]"
                    }`}
                />
                <input
                  id="login-password"
                  type="password"
                  required
                  minLength={4}
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="Enter password"
                  className={`font-mono-tabular w-full rounded-xl border py-2.5 pl-9 pr-3.5 text-sm focus:outline-none ${isCafe
                    ? "border-[#273248] bg-[#131A26] text-white placeholder-[#64748B] focus:border-[#38BDF8]"
                    : "border-[#E6E0D8] bg-[#FAF8F5] text-[#18181B] placeholder-[#71717A] focus:border-[#EA580C] focus:bg-white"
                    }`}
                />
              </div>
            </div>

            <button
              type="submit"
              disabled={loading}
              className={`w-full rounded-xl py-3 text-sm font-extrabold transition disabled:opacity-50 ${isCafe
                ? "bg-[#38BDF8] text-[#0B0F17] hover:bg-[#7DD3FC]"
                : "bg-[#EA580C] text-white hover:bg-[#C2410C]"
                }`}
            >
              {loading
                ? "Signing in..."
                : isCafe
                  ? "Enter Cafe Workspace"
                  : studentMode === "register"
                    ? "Create Student Account & Enter"
                    : "Sign In to Student Portal"}
            </button>
          </form>
        </div>
      </div>
    </div>
  );
}
