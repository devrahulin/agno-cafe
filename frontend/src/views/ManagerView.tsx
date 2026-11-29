import { useEffect, useState } from "react";
import { Activity, AlertCircle, CalendarClock, TrendingDown } from "lucide-react";
import { api } from "../api/client";
import type { MenuItemRead, TimeSlotRead } from "../types/api";

interface ManagerViewProps {
  referenceTime: string;
}

export function ManagerView({ referenceTime }: ManagerViewProps) {
  const [menuCount, setMenuCount] = useState(0);
  const [slots, setSlots] = useState<TimeSlotRead[]>([]);

  useEffect(() => {
    void Promise.all([
      api.getMenu(),
      api.getSlots({ orderComplexity: 0, maxPrepMinutes: 0, referenceTime }),
    ]).then(([m, s]: [MenuItemRead[], TimeSlotRead[]]) => {
      setMenuCount(m.length);
      setSlots(s);
    });
  }, [referenceTime]);

  const throttledCount = slots.filter((s) => s.status === "THROTTLED").length;
  const totalUsedPoints = slots.reduce((acc, s) => acc + s.used_capacity_points, 0);

  return (
    <div className="mx-auto max-w-[1240px] px-4 py-6">
      <div className="mb-5">
        <h1 className="text-xl font-extrabold tracking-tight text-[#18181B]">
          Manager Analytics, Notice &amp; Forecast Console
        </h1>
        <p className="text-sm text-[#52525B]">
          Phase 1 operational overview live; ABSA Quality Alerts, Campus Notice Extraction, Forecast Ablation, and Queue Simulator activate in Phase 3.
        </p>
      </div>

      <div className="mb-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <div className="rounded-2xl border border-[#E6E0D8] bg-white p-4 shadow-sm">
          <div className="flex items-center justify-between text-xs font-semibold text-[#52525B]">
            <span>Active Menu Catalog</span>
            <Activity className="h-4 w-4 text-[#EA580C]" />
          </div>
          <div className="font-mono-tabular mt-2 text-2xl font-extrabold text-[#18181B]">
            {menuCount} dishes
          </div>
          <div className="mt-1 text-xs text-[#10B981]">Hinglish aliases active</div>
        </div>

        <div className="rounded-2xl border border-[#E6E0D8] bg-white p-4 shadow-sm">
          <div className="flex items-center justify-between text-xs font-semibold text-[#52525B]">
            <span>Live Window Load</span>
            <CalendarClock className="h-4 w-4 text-[#EA580C]" />
          </div>
          <div className="font-mono-tabular mt-2 text-2xl font-extrabold text-[#18181B]">
            {totalUsedPoints} pts
          </div>
          <div className="mt-1 text-xs text-[#52525B]">
            {throttledCount} throttled 5-min slots
          </div>
        </div>

        <div className="rounded-2xl border border-dashed border-[#E6E0D8] bg-[#FAF8F5] p-4">
          <div className="flex items-center justify-between text-xs font-semibold text-[#52525B]">
            <span>ABSA Quality Alerts</span>
            <AlertCircle className="h-4 w-4 text-[#F59E0B]" />
          </div>
          <div className="mt-2 text-sm font-bold text-[#18181B]">Scheduled: Phase 3</div>
          <div className="mt-1 text-xs text-[#52525B]">
            5-aspect dish polarity alerts
          </div>
        </div>

        <div className="rounded-2xl border border-dashed border-[#E6E0D8] bg-[#FAF8F5] p-4">
          <div className="flex items-center justify-between text-xs font-semibold text-[#52525B]">
            <span>Forecast &amp; Queue Sim</span>
            <TrendingDown className="h-4 w-4 text-[#10B981]" />
          </div>
          <div className="mt-2 text-sm font-bold text-[#18181B]">Scheduled: Phase 3</div>
          <div className="mt-1 text-xs text-[#52525B]">
            60-day seeder + FIFO comparison
          </div>
        </div>
      </div>

      <div className="rounded-2xl border border-[#E6E0D8] bg-white p-6 shadow-sm">
        <h2 className="text-base font-bold text-[#18181B]">
          Phase 1 Status: Core Ordering &amp; Load-Balancing Loop Live
        </h2>
        <p className="mt-2 text-sm text-[#52525B]">
          You can test end-to-end pre-orders in the <strong>Student</strong> tab, watch real-time 5-minute batching and QR verification in <strong>Kitchen KDS</strong>, and advance the simulated break clock in the top header.
        </p>
      </div>
    </div>
  );
}
