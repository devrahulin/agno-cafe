import {
  BarChart3,
  ChefHat,
  Clock,
  GraduationCap,
  LogOut,
  RotateCcw,
  Sparkles,
} from "lucide-react";
import type { AppRole, AuthSessionResponse } from "../types/api";
import { formatClockLabel } from "../utils/cart";

interface TopNavProps {
  session: AuthSessionResponse;
  role: AppRole;
  onRoleChange: (role: AppRole) => void;
  onLogout: () => void;
  nlpMode: string;
  referenceTime: string;
  onShiftClock: (minutes: number) => void;
  onResetClock: () => void;
}

export function TopNav({
  session,
  role,
  onRoleChange,
  onLogout,
  nlpMode,
  referenceTime,
  onShiftClock,
  onResetClock,
}: TopNavProps) {
  const isDark = role === "kds";

  const cafeRoles: Array<{ id: AppRole; label: string; icon: typeof ChefHat }> = [
    { id: "kds", label: "Kitchen KDS", icon: ChefHat },
    { id: "manager", label: "Manager", icon: BarChart3 },
  ];

  return (
    <header
      className={`sticky top-0 z-30 h-14 border-b transition-colors ${
        isDark
          ? "border-[#273248] bg-[#0B0F17]/95 text-[#F8FAFC]"
          : "border-[#E6E0D8] bg-[#FFFFFF]/95 text-[#18181B]"
      } backdrop-blur`}
    >
      <div className="mx-auto flex h-full max-w-[1360px] items-center justify-between gap-3 px-4">
        <div className="flex items-center gap-3">
          <div className="flex items-center gap-2">
            <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-[#EA580C] text-sm font-extrabold text-white shadow-sm">
              AF
            </span>
            <div className="leading-tight">
              <div className="text-sm font-bold tracking-tight">Agno Food</div>
              <div
                className={`hidden text-[11px] sm:block ${
                  isDark ? "text-[#94A3B8]" : "text-[#52525B]"
                }`}
              >
                {session.portal === "cafe"
                  ? `${session.display_name} Operations`
                  : "Student Pre-Order Portal"}
              </div>
            </div>
          </div>

          <div
            className={`hidden items-center gap-1.5 rounded-full border px-2.5 py-1 text-xs md:flex ${
              isDark
                ? "border-[#273248] bg-[#131A26] text-[#F8FAFC]"
                : "border-[#E6E0D8] bg-[#FAF8F5] text-[#18181B]"
            }`}
            title="Simulated canteen clock for demoing lead times and QR grace expiry"
          >
            <Clock className="h-3.5 w-3.5 text-[#EA580C]" />
            <span className="font-mono-tabular font-semibold">
              {formatClockLabel(referenceTime)}
            </span>
            <span className={isDark ? "text-[#94A3B8]" : "text-[#52525B]"}>
              • Peak Break
            </span>
            <button
              type="button"
              onClick={() => onShiftClock(5)}
              className={`ml-1 rounded px-1.5 py-0.5 text-[11px] font-semibold transition ${
                isDark
                  ? "bg-[#1C2536] text-[#38BDF8] hover:bg-[#273248]"
                  : "bg-[#F3EFEA] text-[#EA580C] hover:bg-[#E6E0D8]"
              }`}
              title="Advance simulated demo clock by 5 minutes"
            >
              +5m
            </button>
            <button
              type="button"
              onClick={onResetClock}
              className={`rounded p-0.5 transition ${
                isDark ? "text-[#94A3B8] hover:text-white" : "text-[#52525B] hover:text-black"
              }`}
              title="Reset demo clock to 12:55 PM"
            >
              <RotateCcw className="h-3 w-3" />
            </button>
          </div>
        </div>

        {/* Center Portal Navigation: Cafe switches KDS/Manager; Student shows active badge */}
        {session.portal === "cafe" ? (
          <nav
            aria-label="Cafe Workspace Switcher"
            className={`flex items-center rounded-xl p-1 ${
              isDark ? "bg-[#131A26]" : "bg-[#F3EFEA]"
            }`}
          >
            {cafeRoles.map(({ id, label, icon: Icon }) => {
              const active = role === id;
              return (
                <button
                  key={id}
                  type="button"
                  onClick={() => onRoleChange(id)}
                  className={`flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-semibold transition sm:text-sm ${
                    active
                      ? "bg-[#EA580C] text-white shadow-sm"
                      : isDark
                      ? "text-[#94A3B8] hover:text-white"
                      : "text-[#52525B] hover:text-[#18181B]"
                  }`}
                >
                  <Icon className="h-3.5 w-3.5" />
                  <span>{label}</span>
                </button>
              );
            })}
          </nav>
        ) : (
          <div className="hidden items-center gap-1.5 rounded-full border border-[#E6E0D8] bg-[#FFF7ED] px-3 py-1 text-xs font-bold text-[#EA580C] sm:flex">
            <GraduationCap className="h-3.5 w-3.5" />
            <span>{session.display_name}</span>
            <span className="font-mono-tabular text-[#52525B]">({session.user_id})</span>
          </div>
        )}

        <div className="flex items-center gap-2">
          <div
            className={`hidden items-center gap-1.5 rounded-full border px-2.5 py-1 text-[11px] font-medium lg:flex ${
              isDark
                ? "border-[#273248] bg-[#131A26] text-[#94A3B8]"
                : "border-[#E6E0D8] bg-[#FAF8F5] text-[#52525B]"
            }`}
          >
            <Sparkles className="h-3 w-3 text-[#10B981]" />
            <span className="font-mono-tabular font-semibold">{nlpMode}</span>
          </div>

          <button
            type="button"
            onClick={onLogout}
            className={`flex items-center gap-1.5 rounded-xl border px-3 py-1.5 text-xs font-bold transition ${
              isDark
                ? "border-[#273248] bg-[#131A26] text-[#F8FAFC] hover:border-[#F43F5E] hover:text-[#FDA4AF]"
                : "border-[#E6E0D8] bg-white text-[#18181B] hover:border-[#EA580C] hover:text-[#EA580C]"
            }`}
          >
            <LogOut className="h-3.5 w-3.5" />
            <span>Logout</span>
          </button>
        </div>
      </div>
    </header>
  );
}
