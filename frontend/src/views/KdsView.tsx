import { useCallback, useEffect, useState } from "react";
import { CheckCircle2, QrCode, Radio, ShieldAlert, Timer } from "lucide-react";
import { api } from "../api/client";
import type { KdsBatchesResponse, OrderStatus, OutletId, QrVerifyResponse } from "../types/api";
import { formatModifierLabel } from "../utils/cart";

interface KdsViewProps {
  referenceTime: string;
  outlet: OutletId;
}

const OUTLET_NAMES: Record<OutletId, string> = {
  canteen: "Canteen",
  cafe_1: "Cafe 1",
  cafe_2: "Cafe 2",
};

export function KdsView({ referenceTime, outlet }: KdsViewProps) {
  const [snapshot, setSnapshot] = useState<KdsBatchesResponse | null>(null);
  const [sseConnected, setSseConnected] = useState(false);
  const [qrInput, setQrInput] = useState("");
  const [verifyBanner, setVerifyBanner] = useState<QrVerifyResponse | null>(null);
  const [busyOrderId, setBusyOrderId] = useState<number | null>(null);

  const fetchBatches = useCallback(async () => {
    try {
      const data = await api.getKdsBatches(outlet, referenceTime);
      setSnapshot(data);
    } catch {
      // retry via next SSE/poll
    }
  }, [outlet, referenceTime]);

  useEffect(() => {
    void fetchBatches();
  }, [fetchBatches]);

  useEffect(() => {
    const es = new EventSource("/api/kds/stream");
    es.addEventListener("connected", () => setSseConnected(true));
    es.addEventListener("order_created", () => {
      void fetchBatches();
    });
    es.addEventListener("order_status_updated", () => {
      void fetchBatches();
    });
    es.onerror = () => setSseConnected(false);
    return () => es.close();
  }, [fetchBatches]);

  const handleAdvanceStatus = async (orderId: number, currentStatus: OrderStatus) => {
    const next =
      currentStatus === "CONFIRMED"
        ? "PREPARING"
        : currentStatus === "PREPARING"
        ? "READY"
        : null;
    if (!next) return;
    setBusyOrderId(orderId);
    try {
      await api.updateOrderStatus(orderId, next);
      await fetchBatches();
    } finally {
      setBusyOrderId(null);
    }
  };

  const handleVerifyQr = async (tokenOverride?: string) => {
    const tokenToCheck = (tokenOverride ?? qrInput).trim();
    if (!tokenToCheck) return;
    const res = await api.verifyQr({
      token: tokenToCheck,
      reference_time: referenceTime,
    });
    setVerifyBanner(res);
    if (!tokenOverride) setQrInput("");
    await fetchBatches();
    window.setTimeout(() => {
      setVerifyBanner((cur) => (cur === res ? null : cur));
    }, 5000);
  };

  return (
    <div className="min-h-[calc(100vh-56px)] bg-[#0B0F17] px-4 py-5 text-[#F8FAFC]">
      <div className="mx-auto max-w-[1400px]">
        {/* Top KDS Control Strip */}
        <div className="mb-5 flex flex-wrap items-center justify-between gap-4 rounded-2xl border border-[#273248] bg-[#131A26] p-4">
          <div className="flex items-center gap-3">
            <span
              className={`flex items-center gap-1.5 rounded-full px-3 py-1 text-xs font-bold ${
                sseConnected
                  ? "bg-[#22C55E]/15 text-[#22C55E]"
                  : "bg-[#FB923C]/15 text-[#FB923C]"
              }`}
            >
              <Radio className="h-3.5 w-3.5" />
              {sseConnected ? "LIVE SSE" : "RECONNECTING"}
            </span>
            <div>
              <h1 className="text-lg font-extrabold tracking-tight">
                {OUTLET_NAMES[outlet]} — Slot-Batched Kitchen Display System
              </h1>
              <p className="text-xs text-[#94A3B8]">
                Identical dishes grouped per 5-minute pickup window for bulk preparation.
              </p>
            </div>
          </div>

          <div className="flex w-full flex-wrap items-center gap-2 sm:w-auto">
            <div className="relative flex-1 sm:w-72">
              <QrCode className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-[#94A3B8]" />
              <input
                type="text"
                value={qrInput}
                onChange={(e) => setQrInput(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === "Enter") void handleVerifyQr();
                }}
                placeholder="Paste signed QR token to verify..."
                className="font-mono-tabular w-full rounded-xl border border-[#273248] bg-[#0B0F17] py-2 pl-9 pr-3 text-xs text-[#F8FAFC] placeholder-[#64748B] focus:border-[#38BDF8] focus:outline-none"
              />
            </div>
            <button
              type="button"
              onClick={() => void handleVerifyQr()}
              disabled={!qrInput.trim()}
              className="rounded-xl bg-[#38BDF8] px-4 py-2 text-xs font-extrabold text-[#0B0F17] transition hover:bg-[#7DD3FC] disabled:opacity-40"
            >
              Verify QR
            </button>
          </div>
        </div>

        {/* Verification Feedback Banner */}
        {verifyBanner && (
          <div
            className={`mb-5 flex items-center gap-3 rounded-2xl border px-4 py-3 text-sm font-bold ${
              verifyBanner.valid
                ? "border-[#22C55E]/40 bg-[#22C55E]/15 text-[#22C55E]"
                : "border-[#F43F5E]/40 bg-[#F43F5E]/15 text-[#F43F5E]"
            }`}
          >
            {verifyBanner.valid ? (
              <CheckCircle2 className="h-5 w-5 shrink-0" />
            ) : (
              <ShieldAlert className="h-5 w-5 shrink-0" />
            )}
            <span>
              [{verifyBanner.code}] {verifyBanner.message}
            </span>
          </div>
        )}

        {/* Horizontal 5-Minute Slot Columns */}
        {!snapshot || snapshot.columns.length === 0 ? (
          <div className="rounded-2xl border border-[#273248] bg-[#131A26] p-10 text-center text-sm text-[#94A3B8]">
            No active orders in upcoming 5-minute pickup windows.
          </div>
        ) : (
          <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-4">
            {snapshot.columns.map((col) => {
              const loadPct = Math.min(
                100,
                Math.round((col.used_capacity_points / col.max_capacity_points) * 100)
              );

              return (
                <section
                  key={col.slot_id}
                  className="flex flex-col rounded-2xl border border-[#273248] bg-[#131A26] p-3.5"
                >
                  {/* Column Header */}
                  <div className="mb-3 border-b border-[#273248] pb-3">
                    <div className="flex items-center justify-between">
                      <span className="font-mono-tabular flex items-center gap-1.5 text-sm font-extrabold text-[#F8FAFC]">
                        <Timer className="h-4 w-4 text-[#FB923C]" />
                        {col.label}
                      </span>
                      <span
                        className={`font-mono-tabular rounded-md px-2 py-0.5 text-[11px] font-bold ${
                          col.status === "THROTTLED"
                            ? "bg-[#F43F5E]/20 text-[#F43F5E]"
                            : "bg-[#1C2536] text-[#38BDF8]"
                        }`}
                      >
                        {col.used_capacity_points}/{col.max_capacity_points} pts
                      </span>
                    </div>
                    <div className="mt-2 h-1.5 w-full overflow-hidden rounded-full bg-[#0B0F17]">
                      <div
                        className={`h-full rounded-full ${
                          loadPct >= 100 ? "bg-[#F43F5E]" : "bg-[#38BDF8]"
                        }`}
                        style={{ width: `${loadPct}%` }}
                      />
                    </div>
                  </div>

                  {/* Pinned Top Batch Prep Summary */}
                  {col.batches.length > 0 && (
                    <div className="mb-3 rounded-xl border border-[#38BDF8]/30 bg-[#0B0F17] p-3">
                      <div className="mb-2 text-[11px] font-bold uppercase tracking-wider text-[#38BDF8]">
                        Batch Prep Summary
                      </div>
                      <div className="space-y-2">
                        {col.batches.map((batch) => (
                          <div key={batch.menu_item_id} className="text-xs">
                            <div className="flex items-center justify-between font-bold text-[#F8FAFC]">
                              <span>{batch.dish_name}</span>
                              <span className="font-mono-tabular text-[#38BDF8]">
                                ×{batch.total_quantity}
                              </span>
                            </div>
                            <div className="mt-0.5 text-[11px] text-[#94A3B8]">
                              {Object.entries(batch.modifier_breakdown)
                                .map(([mod, qty]) => `${qty}× ${formatModifierLabel(mod)}`)
                                .join(" • ")}
                            </div>
                          </div>
                        ))}
                      </div>
                    </div>
                  )}

                  {/* Individual Order Tickets */}
                  <div className="space-y-2.5">
                    {col.orders.length === 0 ? (
                      <div className="rounded-xl border border-dashed border-[#273248] py-6 text-center text-xs text-[#64748B]">
                        Window open — awaiting orders
                      </div>
                    ) : (
                      col.orders.map((order) => (
                        <div
                          key={order.id}
                          className="rounded-xl border border-[#273248] bg-[#1C2536] p-3"
                        >
                          <div className="mb-2 flex items-center justify-between">
                            <div>
                              <span className="font-mono-tabular text-xs font-extrabold text-[#F8FAFC]">
                                {order.order_code}
                              </span>{" "}
                              <span className="text-xs text-[#94A3B8]">
                                • {order.student_name}
                              </span>
                            </div>
                            <span
                              className={`rounded-md px-2 py-0.5 text-[10px] font-extrabold ${
                                order.status === "READY"
                                  ? "bg-[#22C55E]/20 text-[#22C55E]"
                                  : order.status === "PICKED_UP"
                                  ? "bg-[#38BDF8]/15 text-[#38BDF8]"
                                  : order.status === "HOLD_EXPIRED"
                                  ? "bg-[#F43F5E]/20 text-[#F43F5E]"
                                  : order.status === "PREPARING"
                                  ? "bg-[#FB923C]/20 text-[#FB923C]"
                                  : "bg-[#273248] text-[#F8FAFC]"
                              }`}
                            >
                              {order.status}
                            </span>
                          </div>

                          <ul className="space-y-1 text-xs text-[#E2E8F0]">
                            {order.items.map((item) => (
                              <li key={item.id}>
                                <span className="font-mono-tabular font-bold">
                                  {item.quantity}×
                                </span>{" "}
                                {item.dish_name}
                                {item.modifiers.length > 0 && (
                                  <span className="ml-1.5 text-[11px] text-[#FB923C]">
                                    [{item.modifiers.map(formatModifierLabel).join(", ")}]
                                  </span>
                                )}
                              </li>
                            ))}
                          </ul>

                          <div className="mt-3 flex gap-2">
                            {(order.status === "CONFIRMED" ||
                              order.status === "PREPARING") && (
                              <button
                                type="button"
                                disabled={busyOrderId === order.id}
                                onClick={() =>
                                  void handleAdvanceStatus(order.id, order.status)
                                }
                                className="flex-1 rounded-lg bg-[#EA580C] py-1.5 text-xs font-bold text-white transition hover:bg-[#C2410C] disabled:opacity-50"
                              >
                                {order.status === "CONFIRMED"
                                  ? "Start Prep"
                                  : "Mark Ready"}
                              </button>
                            )}
                            {order.status === "READY" && (
                              <button
                                type="button"
                                onClick={() => void handleVerifyQr(order.qr_token)}
                                className="flex-1 rounded-lg bg-[#22C55E] py-1.5 text-xs font-extrabold text-[#0B0F17] transition hover:bg-[#4ADE80]"
                              >
                                Simulate QR Scan
                              </button>
                            )}
                          </div>
                        </div>
                      ))
                    )}
                  </div>
                </section>
              );
            })}
          </div>
        )}
      </div>
    </div>
  );
}
