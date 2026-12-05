import { useCallback, useEffect, useState } from "react";
import {
  Activity,
  AlertTriangle,
  CalendarClock,
  CheckCircle2,
  FileText,
  Gauge,
  MessageSquareWarning,
  Sparkles,
  TrendingDown,
} from "lucide-react";
import { api } from "../api/client";
import type {
  AbsaSummaryResponse,
  CampusNoticeRead,
  ForecastResponse,
  MenuItemRead,
  OutletId,
  QueueSimResponse,
  ReviewRead,
  TimeSlotRead,
} from "../types/api";

interface ManagerViewProps {
  referenceTime: string;
  outlet: OutletId;
}

const OUTLET_NAMES: Record<OutletId, string> = {
  canteen: "Canteen",
  cafe_1: "Cafe 1",
  cafe_2: "Cafe 2",
};

const NOTICE_PRESETS: Array<{ label: string; title: string; text: string }> = [
  {
    label: "Exam Week",
    title: "Mid-Semester Exams",
    text: "Mid-sem exams 14-18 Nov for CSE, ECE, and UG batches; afternoon lectures suspended.",
  },
  {
    label: "Rain Half-Day",
    title: "Heavy Rain Half-Day",
    text: "Due to heavy rain alert on 20 Nov, afternoon classes suspended; half day dispersal for all departments.",
  },
  {
    label: "Tech Fest",
    title: "Annual Tech Fest",
    text: "Annual Tech Fest & Cultural Symposium 24-26 Nov; all UG and PG departments participating.",
  },
];

export function ManagerView({ referenceTime, outlet }: ManagerViewProps) {
  const [menu, setMenu] = useState<MenuItemRead[]>([]);
  const [slots, setSlots] = useState<TimeSlotRead[]>([]);
  const [absa, setAbsa] = useState<AbsaSummaryResponse | null>(null);
  const [forecast, setForecast] = useState<ForecastResponse | null>(null);
  const [notices, setNotices] = useState<CampusNoticeRead[]>([]);
  const [queueSim, setQueueSim] = useState<QueueSimResponse | null>(null);

  const [reviewDishId, setReviewDishId] = useState<number>(0);
  const [reviewText, setReviewText] = useState("dosa thanda tha aur sambhar watery, par delivery fast");
  const [reviewResult, setReviewResult] = useState<ReviewRead | null>(null);
  const [reviewLoading, setReviewLoading] = useState(false);

  const [noticeTitle, setNoticeTitle] = useState("Campus Circular");
  const [noticeText, setNoticeText] = useState(NOTICE_PRESETS[0].text);
  const [noticeLoading, setNoticeLoading] = useState(false);

  const [surgeStudents, setSurgeStudents] = useState(120);
  const [slotCap, setSlotCap] = useState(25);

  const loadDashboard = useCallback(async () => {
    const [m, s, a, f, n] = await Promise.all([
      api.getMenu(outlet),
      api.getSlots({ outlet, orderComplexity: 0, maxPrepMinutes: 0, referenceTime }),
      api.getAbsaAnalytics(outlet),
      api.getForecast(outlet),
      api.listNotices(),
    ]);
    setMenu(m);
    setSlots(s);
    setAbsa(a);
    setForecast(f);
    setNotices(n);
    if (m.length > 0) {
      setReviewDishId((prev) => (m.some((item) => item.id === prev) ? prev : m[0].id));
    }
  }, [outlet, referenceTime]);

  useEffect(() => {
    void loadDashboard();
  }, [loadDashboard]);

  useEffect(() => {
    void api
      .simulateQueue({ surge_students: surgeStudents, slot_capacity_points: slotCap })
      .then(setQueueSim);
  }, [surgeStudents, slotCap]);

  const handleTestReview = async () => {
    if (!reviewDishId || !reviewText.trim()) return;
    setReviewLoading(true);
    try {
      const res = await api.submitReview({
        menu_item_id: reviewDishId,
        raw_text: reviewText.trim(),
      });
      setReviewResult(res);
      await loadDashboard();
    } finally {
      setReviewLoading(false);
    }
  };

  const handleParseNotice = async () => {
    if (!noticeText.trim()) return;
    setNoticeLoading(true);
    try {
      await api.parseNotice({
        title: noticeTitle.trim() || "Campus Circular",
        raw_text: noticeText.trim(),
        save: true,
      });
      await loadDashboard();
    } finally {
      setNoticeLoading(false);
    }
  };

  const throttledCount = slots.filter((s) => s.status === "THROTTLED").length;
  const alertCount = absa?.alerts.length ?? 0;

  return (
    <div className="mx-auto max-w-[1260px] px-4 py-6">
      <div className="mb-5 flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-extrabold tracking-tight text-[#18181B]">
            {OUTLET_NAMES[outlet]} — Manager Analytics, Notice &amp; Forecast Console
          </h1>
          <p className="text-sm text-[#52525B]">
            Closed-loop ABSA quality alerts, campus circular footfall extraction, NLP forecast ablation, and queue simulation.
          </p>
        </div>
        <span className="rounded-full border border-[#E6E0D8] bg-white px-3 py-1 text-xs font-semibold text-[#52525B]">
          {menu.length} active dishes • {throttledCount} throttled slots
        </span>
      </div>

      {/* KPI Summary Strip */}
      <div className="mb-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <div className="rounded-2xl border border-[#E6E0D8] bg-white p-4 shadow-sm">
          <div className="flex items-center justify-between text-xs font-semibold text-[#52525B]">
            <span>Predicted Daily Prep</span>
            <Activity className="h-4 w-4 text-[#EA580C]" />
          </div>
          <div className="font-mono-tabular mt-2 text-2xl font-extrabold text-[#18181B]">
            {forecast ? `${forecast.total_predicted_units} units` : "--"}
          </div>
          <div className="mt-1 text-xs text-[#52525B]">
            Notice factor:{" "}
            <span className="font-mono-tabular font-bold text-[#EA580C]">
              {forecast ? `${forecast.active_notice_multiplier}×` : "1.0×"}
            </span>
          </div>
        </div>

        <div className="rounded-2xl border border-[#E6E0D8] bg-white p-4 shadow-sm">
          <div className="flex items-center justify-between text-xs font-semibold text-[#52525B]">
            <span>Est. Waste Reduction</span>
            <TrendingDown className="h-4 w-4 text-[#10B981]" />
          </div>
          <div className="font-mono-tabular mt-2 text-2xl font-extrabold text-[#065F46]">
            {forecast ? `${forecast.waste_reduction_pct}%` : "--"}
          </div>
          <div className="mt-1 text-xs text-[#52525B]">
            NLP-adjusted vs. static rolling mean
          </div>
        </div>

        <div className="rounded-2xl border border-[#E6E0D8] bg-white p-4 shadow-sm">
          <div className="flex items-center justify-between text-xs font-semibold text-[#52525B]">
            <span>Active Quality Alerts</span>
            <MessageSquareWarning className="h-4 w-4 text-[#F59E0B]" />
          </div>
          <div className="font-mono-tabular mt-2 text-2xl font-extrabold text-[#18181B]">
            {alertCount}
          </div>
          <div className="mt-1 text-xs text-[#52525B]">
            {alertCount > 0 ? "Temperature / quality spikes flagged" : "All dishes healthy"}
          </div>
        </div>

        <div className="rounded-2xl border border-[#E6E0D8] bg-white p-4 shadow-sm">
          <div className="flex items-center justify-between text-xs font-semibold text-[#52525B]">
            <span>Avg Wait Reduction</span>
            <CalendarClock className="h-4 w-4 text-[#EA580C]" />
          </div>
          <div className="font-mono-tabular mt-2 text-2xl font-extrabold text-[#EA580C]">
            {queueSim ? `${queueSim.wait_reduction_pct}%` : "--"}
          </div>
          <div className="mt-1 text-xs text-[#52525B]">
            {queueSim
              ? `${queueSim.avg_wait_fifo_min}m FIFO → ${queueSim.avg_wait_agno_min}m Agno`
              : "Simulating..."}
          </div>
        </div>
      </div>

      {/* Main 2x2 Executive Grid */}
      <div className="grid gap-6 lg:grid-cols-2">
        {/* 1. ABSA Dish Quality Monitor */}
        <section className="rounded-2xl border border-[#E6E0D8] bg-white p-5 shadow-sm">
          <div className="mb-3 flex items-center justify-between">
            <h2 className="flex items-center gap-2 text-base font-bold text-[#18181B]">
              <MessageSquareWarning className="h-4 w-4 text-[#EA580C]" />
              5-Aspect ABSA Dish Quality Monitor
            </h2>
            <span className="text-xs text-[#52525B]">Hinglish + English</span>
          </div>

          {absa && absa.alerts.length > 0 && (
            <div className="mb-4 space-y-2">
              {absa.alerts.map((al) => (
                <div
                  key={al.menu_item_id}
                  className="flex items-start gap-2 rounded-xl border border-[#EF4444]/30 bg-[#FEF2F2] p-3 text-xs text-[#991B1B]"
                >
                  <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-[#EF4444]" />
                  <div>
                    <div className="font-bold">Kitchen Quality Alert</div>
                    <div>{al.message}</div>
                  </div>
                </div>
              ))}
            </div>
          )}

          {/* Live Review Tester */}
          <div className="rounded-xl border border-[#E6E0D8] bg-[#FAF8F5] p-3">
            <div className="mb-2 text-xs font-bold uppercase tracking-wide text-[#52525B]">
              Live Review Tester
            </div>
            <div className="flex flex-wrap gap-2">
              <select
                value={reviewDishId}
                onChange={(e) => setReviewDishId(Number(e.target.value))}
                className="rounded-lg border border-[#E6E0D8] bg-white px-2.5 py-1.5 text-xs font-semibold text-[#18181B]"
              >
                {menu.map((item) => (
                  <option key={item.id} value={item.id}>
                    {item.name}
                  </option>
                ))}
              </select>
              <input
                type="text"
                value={reviewText}
                onChange={(e) => setReviewText(e.target.value)}
                placeholder="Type Hinglish review..."
                className="min-w-[200px] flex-1 rounded-lg border border-[#E6E0D8] bg-white px-2.5 py-1.5 text-xs text-[#18181B]"
              />
              <button
                type="button"
                disabled={reviewLoading}
                onClick={() => void handleTestReview()}
                className="rounded-lg bg-[#EA580C] px-3 py-1.5 text-xs font-bold text-white hover:bg-[#C2410C] disabled:opacity-50"
              >
                {reviewLoading ? "Analyzing..." : "Analyze"}
              </button>
            </div>

            {reviewResult && (
              <div className="mt-2.5 flex flex-wrap gap-1.5">
                {reviewResult.aspects.map((asp) => (
                  <span
                    key={asp.aspect}
                    className={`rounded-full px-2.5 py-0.5 text-[11px] font-bold ${
                      asp.polarity === "positive"
                        ? "bg-[#10B981]/15 text-[#065F46]"
                        : asp.polarity === "negative"
                        ? "bg-[#EF4444]/15 text-[#991B1B]"
                        : "bg-[#E6E0D8] text-[#52525B]"
                    }`}
                  >
                    {asp.aspect.replace("_", " ")}: {asp.polarity}
                  </span>
                ))}
              </div>
            )}
          </div>

          {absa && absa.recent_reviews.length > 0 && (
            <div className="mt-4 space-y-2">
              {absa.recent_reviews.slice(0, 3).map((rev) => (
                <div
                  key={rev.id}
                  className="rounded-lg border border-[#E6E0D8] bg-white px-3 py-2 text-xs"
                >
                  <div className="flex items-center justify-between font-semibold text-[#18181B]">
                    <span>{rev.dish_name}</span>
                    <span className="text-[11px] text-[#52525B]">
                      {rev.aspects.length} aspects
                    </span>
                  </div>
                  <div className="mt-0.5 text-[#52525B]">&ldquo;{rev.raw_text}&rdquo;</div>
                </div>
              ))}
            </div>
          )}
        </section>

        {/* 2. Campus Notice Extractor & Demand Impact */}
        <section className="rounded-2xl border border-[#E6E0D8] bg-white p-5 shadow-sm">
          <div className="mb-3 flex items-center justify-between">
            <h2 className="flex items-center gap-2 text-base font-bold text-[#18181B]">
              <FileText className="h-4 w-4 text-[#EA580C]" />
              Campus Notice Extractor
            </h2>
            <span className="text-xs text-[#52525B]">Temporal + Footfall NLP</span>
          </div>

          <div className="mb-2.5 flex flex-wrap gap-1.5">
            {NOTICE_PRESETS.map((preset) => (
              <button
                key={preset.label}
                type="button"
                onClick={() => {
                  setNoticeTitle(preset.title);
                  setNoticeText(preset.text);
                }}
                className="rounded-full border border-[#E6E0D8] bg-[#FAF8F5] px-2.5 py-1 text-xs font-semibold text-[#18181B] hover:border-[#EA580C] hover:text-[#EA580C]"
              >
                {preset.label}
              </button>
            ))}
          </div>

          <textarea
            rows={2}
            value={noticeText}
            onChange={(e) => setNoticeText(e.target.value)}
            className="w-full rounded-xl border border-[#E6E0D8] bg-[#FAF8F5] p-2.5 text-xs text-[#18181B] focus:border-[#EA580C] focus:bg-white focus:outline-none"
          />

          <div className="mt-2.5 flex items-center justify-between gap-2">
            <span className="text-xs text-[#52525B]">
              Updates active forecast multiplier immediately
            </span>
            <button
              type="button"
              disabled={noticeLoading}
              onClick={() => void handleParseNotice()}
              className="flex items-center gap-1.5 rounded-xl bg-[#EA580C] px-3.5 py-2 text-xs font-bold text-white hover:bg-[#C2410C] disabled:opacity-50"
            >
              <Sparkles className="h-3.5 w-3.5" />
              {noticeLoading ? "Extracting..." : "Extract & Apply Notice"}
            </button>
          </div>

          <div className="mt-4 space-y-2">
            {notices.slice(0, 3).map((n, idx) => (
              <div
                key={n.id ?? idx}
                className="rounded-xl border border-[#E6E0D8] bg-[#FAF8F5] p-3 text-xs"
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="font-bold text-[#18181B]">{n.title}</span>
                  <div className="flex items-center gap-1.5">
                    <span className="rounded-full bg-[#FFF7ED] px-2 py-0.5 font-bold text-[#EA580C]">
                      {n.event_type}
                    </span>
                    <span className="font-mono-tabular rounded-full bg-[#10B981]/15 px-2 py-0.5 font-bold text-[#065F46]">
                      {n.footfall_multiplier}× footfall
                    </span>
                  </div>
                </div>
                <div className="mt-1 text-[#52525B]">
                  Dates: <span className="font-mono-tabular">{n.start_date}</span> →{" "}
                  <span className="font-mono-tabular">{n.end_date}</span> • Depts:{" "}
                  {n.affected_departments.join(", ")}
                </div>
              </div>
            ))}
          </div>
        </section>

        {/* 3. Demand Forecast Ablation (Baseline vs. With NLP) */}
        <section className="rounded-2xl border border-[#E6E0D8] bg-white p-5 shadow-sm">
          <div className="mb-3 flex items-center justify-between">
            <h2 className="flex items-center gap-2 text-base font-bold text-[#18181B]">
              <TrendingDown className="h-4 w-4 text-[#10B981]" />
              Demand Forecast Ablation (60-Day Holdout)
            </h2>
            <span className="text-xs font-semibold text-[#065F46]">
              {forecast?.active_notice_title}
            </span>
          </div>

          {forecast && (
            <>
              <div className="mb-4 grid grid-cols-2 gap-3">
                <div className="rounded-xl border border-[#E6E0D8] bg-[#FAF8F5] p-3">
                  <div className="text-[11px] font-bold uppercase text-[#52525B]">
                    Baseline (No NLP)
                  </div>
                  <div className="font-mono-tabular mt-1 text-lg font-extrabold text-[#18181B]">
                    MAE {forecast.baseline_mae} • RMSE {forecast.baseline_rmse}
                  </div>
                </div>
                <div className="rounded-xl border border-[#10B981]/30 bg-[#10B981]/10 p-3">
                  <div className="flex items-center gap-1 text-[11px] font-bold uppercase text-[#065F46]">
                    <CheckCircle2 className="h-3.5 w-3.5" />
                    Agno (ABSA + Notice)
                  </div>
                  <div className="font-mono-tabular mt-1 text-lg font-extrabold text-[#065F46]">
                    MAE {forecast.nlp_mae} • RMSE {forecast.nlp_rmse}
                  </div>
                </div>
              </div>

              <div className="max-h-56 overflow-y-auto rounded-xl border border-[#E6E0D8]">
                <table className="w-full text-left text-xs">
                  <thead className="bg-[#FAF8F5] text-[11px] uppercase text-[#52525B]">
                    <tr>
                      <th className="px-3 py-2">Dish</th>
                      <th className="px-3 py-2">Base</th>
                      <th className="px-3 py-2">Agno Prep</th>
                      <th className="px-3 py-2">ABSA</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[#E6E0D8]">
                    {forecast.dishes.slice(0, 8).map((row) => (
                      <tr key={row.menu_item_id}>
                        <td className="px-3 py-2 font-semibold text-[#18181B]">
                          {row.dish_name}
                        </td>
                        <td className="font-mono-tabular px-3 py-2 text-[#52525B]">
                          {row.baseline_units}
                        </td>
                        <td className="font-mono-tabular px-3 py-2 font-bold text-[#EA580C]">
                          {row.recommended_units}{" "}
                          <span className="text-[10px] font-normal text-[#52525B]">
                            ({row.delta_units >= 0 ? `+${row.delta_units}` : row.delta_units})
                          </span>
                        </td>
                        <td className="font-mono-tabular px-3 py-2 text-[#18181B]">
                          {row.avg_absa_quality}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </>
          )}
        </section>

        {/* 4. Interactive Queue Simulator (FIFO vs. Agno 5-Min Slots) */}
        <section className="rounded-2xl border border-[#E6E0D8] bg-white p-5 shadow-sm">
          <div className="mb-3 flex items-center justify-between">
            <h2 className="flex items-center gap-2 text-base font-bold text-[#18181B]">
              <Gauge className="h-4 w-4 text-[#EA580C]" />
              Break-Surge Queue Simulator
            </h2>
            <span className="text-xs text-[#52525B]">FIFO vs. Agno 5-Min Slots</span>
          </div>

          <div className="mb-4 grid gap-3 sm:grid-cols-2">
            <label className="rounded-xl border border-[#E6E0D8] bg-[#FAF8F5] p-3 text-xs">
              <div className="flex justify-between font-semibold text-[#18181B]">
                <span>Break Arrival Surge</span>
                <span className="font-mono-tabular text-[#EA580C]">
                  {surgeStudents} students
                </span>
              </div>
              <input
                type="range"
                min={40}
                max={300}
                step={10}
                value={surgeStudents}
                onChange={(e) => setSurgeStudents(Number(e.target.value))}
                className="mt-2 w-full accent-[#EA580C]"
              />
            </label>

            <label className="rounded-xl border border-[#E6E0D8] bg-[#FAF8F5] p-3 text-xs">
              <div className="flex justify-between font-semibold text-[#18181B]">
                <span>Slot Capacity Cap</span>
                <span className="font-mono-tabular text-[#EA580C]">{slotCap} pts</span>
              </div>
              <input
                type="range"
                min={15}
                max={45}
                step={5}
                value={slotCap}
                onChange={(e) => setSlotCap(Number(e.target.value))}
                className="mt-2 w-full accent-[#EA580C]"
              />
            </label>
          </div>

          {queueSim && (
            <>
              <div className="mb-4 grid grid-cols-3 gap-2 text-center text-xs">
                <div className="rounded-xl border border-[#EF4444]/30 bg-[#FEF2F2] p-2.5">
                  <div className="text-[11px] font-semibold text-[#991B1B]">FIFO Peak Queue</div>
                  <div className="font-mono-tabular mt-1 text-lg font-extrabold text-[#991B1B]">
                    {queueSim.peak_queue_fifo}
                  </div>
                </div>
                <div className="rounded-xl border border-[#10B981]/30 bg-[#10B981]/10 p-2.5">
                  <div className="text-[11px] font-semibold text-[#065F46]">Agno Peak Queue</div>
                  <div className="font-mono-tabular mt-1 text-lg font-extrabold text-[#065F46]">
                    {queueSim.peak_queue_agno}
                  </div>
                </div>
                <div className="rounded-xl border border-[#EA580C]/30 bg-[#FFF7ED] p-2.5">
                  <div className="text-[11px] font-semibold text-[#EA580C]">Wait Reduction</div>
                  <div className="font-mono-tabular mt-1 text-lg font-extrabold text-[#EA580C]">
                    {queueSim.wait_reduction_pct}%
                  </div>
                </div>
              </div>

              <div className="space-y-1.5">
                {queueSim.timeline.map((pt) => {
                  const maxQ = Math.max(1, queueSim.peak_queue_fifo);
                  const fifoW = Math.round((pt.fifo_queue / maxQ) * 100);
                  const agnoW = Math.round((pt.agno_queue / maxQ) * 100);
                  return (
                    <div key={pt.slot} className="grid grid-cols-[44px_1fr] items-center gap-2 text-[11px]">
                      <span className="font-mono-tabular font-semibold text-[#52525B]">
                        {pt.slot}
                      </span>
                      <div className="space-y-1">
                        <div className="flex items-center gap-2">
                          <div
                            className="h-2 rounded-full bg-[#EF4444]/80"
                            style={{ width: `${Math.max(4, fifoW)}%` }}
                          />
                          <span className="font-mono-tabular text-[10px] text-[#991B1B]">
                            FIFO {pt.fifo_queue} ({pt.fifo_wait_min}m)
                          </span>
                        </div>
                        <div className="flex items-center gap-2">
                          <div
                            className="h-2 rounded-full bg-[#10B981]"
                            style={{ width: `${Math.max(4, agnoW)}%` }}
                          />
                          <span className="font-mono-tabular text-[10px] text-[#065F46]">
                            Agno {pt.agno_queue} ({pt.agno_wait_min}m)
                          </span>
                        </div>
                      </div>
                    </div>
                  );
                })}
              </div>
            </>
          )}
        </section>
      </div>
    </div>
  );
}
