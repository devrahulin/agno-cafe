import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  AlertTriangle,
  CheckCircle2,
  Clock,
  Copy,
  Lock,
  Mic,
  MicOff,
  Minus,
  Plus,
  QrCode,
  Search,
  ShoppingBag,
  Sparkles,
  Trash2,
} from "lucide-react";
import { QRCodeSVG } from "qrcode.react";
import { ApiClientError, api } from "../api/client";
import type {
  CartItem,
  MenuItemRead,
  OrderRead,
  ParsedOrderItem,
  ParseOrderResponse,
  TimeSlotRead,
} from "../types/api";
import {
  buildCartKey,
  formatClockLabel,
  formatModifierLabel,
  mergeCartItems,
} from "../utils/cart";

interface SpeechRecognitionAlternativeLike {
  transcript: string;
}

interface SpeechRecognitionResultLike {
  isFinal: boolean;
  0: SpeechRecognitionAlternativeLike;
}

interface SpeechRecognitionEventLike {
  results: ArrayLike<SpeechRecognitionResultLike>;
}

interface SpeechRecognitionLike {
  lang: string;
  interimResults: boolean;
  continuous: boolean;
  onresult: ((event: SpeechRecognitionEventLike) => void) | null;
  onerror: (() => void) | null;
  onend: (() => void) | null;
  start: () => void;
  stop: () => void;
}

type SpeechCtor = new () => SpeechRecognitionLike;

interface StudentViewProps {
  referenceTime: string;
  student: {
    id: string;
    name: string;
  };
}

const QUICK_PROMPTS = [
  "1 chai 2 samosa",
  "2 masala dosa crispy, 1 chai kam sugar, 1:15 slot",
  "1 paneer roll spicy aur 1 cold coffee",
];

export function StudentView({ referenceTime, student }: StudentViewProps) {
  const [menu, setMenu] = useState<MenuItemRead[]>([]);
  const [slots, setSlots] = useState<TimeSlotRead[]>([]);
  const [cart, setCart] = useState<CartItem[]>([]);
  const [selectedSlotId, setSelectedSlotId] = useState<string>("");

  const [inputText, setInputText] = useState("");
  const [autoAddHighConf, setAutoAddHighConf] = useState(true);
  const [parseLoading, setParseLoading] = useState(false);
  const [lastParse, setLastParse] = useState<ParseOrderResponse | null>(null);
  const [draftParsedItems, setDraftParsedItems] = useState<ParsedOrderItem[]>([]);
  const [unparsedTokens, setUnparsedTokens] = useState<string[]>([]);
  const [toastMsg, setToastMsg] = useState<string | null>(null);

  const [categoryFilter, setCategoryFilter] = useState<string>("All");
  const [menuSearch, setMenuSearch] = useState("");

  const [slotAlert, setSlotAlert] = useState<{
    message: string;
    nearest: TimeSlotRead[];
  } | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [checkoutLoading, setCheckoutLoading] = useState(false);

  const [activeOrder, setActiveOrder] = useState<OrderRead | null>(null);
  const [recentOrders, setRecentOrders] = useState<OrderRead[]>([]);
  const [copiedToken, setCopiedToken] = useState(false);

  const [isListening, setIsListening] = useState(false);
  const recognitionRef = useRef<SpeechRecognitionLike | null>(null);

  const speechCtor = useMemo<SpeechCtor | null>(() => {
    const win = window as unknown as {
      SpeechRecognition?: SpeechCtor;
      webkitSpeechRecognition?: SpeechCtor;
    };
    return win.SpeechRecognition || win.webkitSpeechRecognition || null;
  }, []);

  const menuById = useMemo(() => {
    const map = new Map<number, MenuItemRead>();
    for (const item of menu) map.set(item.id, item);
    return map;
  }, [menu]);

  const categories = useMemo(() => {
    const set = new Set<string>(menu.map((m) => m.category));
    return ["All", ...Array.from(set)];
  }, [menu]);

  const filteredMenu = useMemo(() => {
    const q = menuSearch.trim().toLowerCase();
    return menu.filter((item) => {
      if (categoryFilter !== "All" && item.category !== categoryFilter) return false;
      if (!q) return true;
      return (
        item.name.toLowerCase().includes(q) ||
        item.aliases.some((alias) => alias.toLowerCase().includes(q))
      );
    });
  }, [menu, categoryFilter, menuSearch]);

  const cartSummary = useMemo(() => {
    let totalPrice = 0;
    let totalComplexity = 0;
    let maxPrep = 0;
    let totalCount = 0;
    for (const item of cart) {
      totalPrice += item.unit_price_inr * item.quantity;
      totalComplexity += item.complexity_weight * item.quantity;
      maxPrep = Math.max(maxPrep, item.prep_minutes);
      totalCount += item.quantity;
    }
    return { totalPrice, totalComplexity, maxPrep, totalCount };
  }, [cart]);

  const loadMenuAndOrders = useCallback(async () => {
    try {
      const [menuRes, ordersRes] = await Promise.all([
        api.getMenu(),
        api.listOrders(student.id),
      ]);
      setMenu(menuRes);
      setRecentOrders(ordersRes);
      if (ordersRes.length > 0 && !activeOrder) {
        const live = ordersRes.find((o) =>
          ["CONFIRMED", "PREPARING", "READY"].includes(o.status)
        );
        if (live) setActiveOrder(live);
      }
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Failed to load menu");
    }
  }, [student.id, activeOrder]);

  useEffect(() => {
    void loadMenuAndOrders();
  }, [loadMenuAndOrders]);

  const loadSlots = useCallback(async () => {
    try {
      const nextSlots = await api.getSlots({
        orderComplexity: cartSummary.totalComplexity,
        maxPrepMinutes: cartSummary.maxPrep,
        referenceTime,
      });
      setSlots(nextSlots);

      setSelectedSlotId((prev) => {
        const currentStillOk = nextSlots.find((s) => s.slot_id === prev && s.is_eligible);
        if (currentStillOk) return prev;
        const firstOpen = nextSlots.find((s) => s.is_eligible);
        return firstOpen ? firstOpen.slot_id : "";
      });
    } catch {
      // handled cleanly by error state on action
    }
  }, [cartSummary.totalComplexity, cartSummary.maxPrep, referenceTime]);

  useEffect(() => {
    void loadSlots();
  }, [loadSlots]);

  // Keep student's active QR pass status live via SSE
  useEffect(() => {
    const es = new EventSource("/api/kds/stream");
    const refresh = () => {
      void api.listOrders(student.id).then((orders) => {
        setRecentOrders(orders);
        setActiveOrder((prev) => {
          if (!prev) return prev;
          return orders.find((o) => o.id === prev.id) ?? prev;
        });
      });
      void loadSlots();
    };
    es.addEventListener("order_status_updated", refresh);
    es.addEventListener("order_created", refresh);
    return () => es.close();
  }, [student.id, loadSlots]);

  const showToast = (msg: string) => {
    setToastMsg(msg);
    window.setTimeout(() => {
      setToastMsg((cur) => (cur === msg ? null : cur));
    }, 3500);
  };

  const applyRequestedSlotFromText = (hhmm: string | null) => {
    if (!hhmm) return;
    const match = slots.find((s) => s.slot_id.endsWith(`T${hhmm}`));
    if (!match) return;

    if (match.is_eligible) {
      setSelectedSlotId(match.slot_id);
      setSlotAlert(null);
    } else {
      const nearest = slots.filter((s) => s.is_eligible).slice(0, 3);
      setSlotAlert({
        message: `${match.label} is unavailable (${match.block_reason ?? "throttled"}) — choose one of the nearest open windows:`,
        nearest,
      });
    }
  };

  const runParse = async (textToParse: string) => {
    const trimmed = textToParse.trim();
    if (!trimmed) return;
    setParseLoading(true);
    setErrorMsg(null);
    setSlotAlert(null);

    try {
      const res = await api.parseOrder({
        text: trimmed,
        reference_time: referenceTime,
      });
      setLastParse(res);
      setUnparsedTokens(res.unparsed_tokens);

      const canAutoAdd =
        autoAddHighConf &&
        res.items.length > 0 &&
        res.overall_confidence >= 0.85 &&
        res.unparsed_tokens.length === 0;

      if (canAutoAdd) {
        setCart((prev) => mergeCartItems(prev, res.items, menuById));
        setDraftParsedItems([]);
        setInputText("");
        applyRequestedSlotFromText(res.requested_slot);
        const summary = res.items.map((i) => `${i.quantity}× ${i.dish_name}`).join(", ");
        showToast(`Added ${summary} to cart`);
      } else {
        setDraftParsedItems(res.items);
        applyRequestedSlotFromText(res.requested_slot);
      }
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Could not parse order text");
    } finally {
      setParseLoading(false);
    }
  };

  const toggleVoiceMic = () => {
    if (!speechCtor) return;
    if (isListening && recognitionRef.current) {
      recognitionRef.current.stop();
      setIsListening(false);
      return;
    }

    const rec = new speechCtor();
    rec.lang = "en-IN";
    rec.interimResults = true;
    rec.continuous = false;

    rec.onresult = (event) => {
      let combined = "";
      let allFinal = false;
      for (let i = 0; i < event.results.length; i++) {
        combined += event.results[i][0].transcript;
        if (event.results[i].isFinal) allFinal = true;
      }
      setInputText(combined.trim());
      if (allFinal && combined.trim()) {
        setIsListening(false);
        void runParse(combined.trim());
      }
    };
    rec.onerror = () => setIsListening(false);
    rec.onend = () => setIsListening(false);

    recognitionRef.current = rec;
    setIsListening(true);
    rec.start();
  };

  const commitDraftToCart = () => {
    if (draftParsedItems.length === 0) return;
    setCart((prev) => mergeCartItems(prev, draftParsedItems, menuById));
    const summary = draftParsedItems
      .map((i) => `${i.quantity}× ${i.dish_name}`)
      .join(", ");
    setDraftParsedItems([]);
    setUnparsedTokens([]);
    setInputText("");
    showToast(`Added ${summary} to cart`);
  };

  const addMenuDishToCart = (dish: MenuItemRead) => {
    setCart((prev) =>
      mergeCartItems(prev, [{ menu_item_id: dish.id, quantity: 1, modifiers: [] }], menuById)
    );
    showToast(`Added 1× ${dish.name}`);
  };

  const updateCartQuantity = (key: string, delta: number) => {
    setCart((prev) =>
      prev
        .map((item) =>
          item.key === key ? { ...item, quantity: item.quantity + delta } : item
        )
        .filter((item) => item.quantity > 0)
    );
  };

  const toggleCartModifier = (key: string, modifier: string) => {
    setCart((prev) => {
      const target = prev.find((i) => i.key === key);
      if (!target) return prev;
      const nextMods = target.modifiers.includes(modifier)
        ? target.modifiers.filter((m) => m !== modifier)
        : [...target.modifiers, modifier].sort();
      const withoutTarget = prev.filter((i) => i.key !== key);
      const nextKey = buildCartKey(target.menu_item_id, nextMods);
      const existingSameKey = withoutTarget.find((i) => i.key === nextKey);
      if (existingSameKey) {
        return withoutTarget.map((i) =>
          i.key === nextKey
            ? { ...i, quantity: Math.min(20, i.quantity + target.quantity) }
            : i
        );
      }
      return [...withoutTarget, { ...target, key: nextKey, modifiers: nextMods }];
    });
  };

  const handleSlotClick = async (slot: TimeSlotRead) => {
    if (cart.length === 0) {
      if (slot.is_eligible) {
        setSelectedSlotId(slot.slot_id);
        setSlotAlert(null);
      }
      return;
    }

    try {
      const check = await api.checkSlot({
        slot_id: slot.slot_id,
        items: cart.map((c) => ({ menu_item_id: c.menu_item_id, quantity: c.quantity })),
        reference_time: referenceTime,
      });
      if (check.eligible) {
        setSelectedSlotId(slot.slot_id);
        setSlotAlert(null);
      } else {
        setSlotAlert({ message: check.message, nearest: check.nearest_slots });
      }
    } catch {
      // ignore check error
    }
  };

  const handleCheckout = async () => {
    if (cart.length === 0 || !selectedSlotId) return;
    setCheckoutLoading(true);
    setErrorMsg(null);
    setSlotAlert(null);

    try {
      const created = await api.createOrder({
        student_id: student.id,
        student_name: student.name,
        raw_input_text: cart.map((c) => `${c.quantity}x ${c.dish_name}`).join(", "),
        slot_id: selectedSlotId,
        reference_time: referenceTime,
        items: cart.map((c) => ({
          menu_item_id: c.menu_item_id,
          quantity: c.quantity,
          modifiers: c.modifiers,
        })),
      });
      setActiveOrder(created);
      setCart([]);
      setRecentOrders((prev) => [created, ...prev]);
      await loadSlots();
      showToast(`Order ${created.order_code} confirmed!`);
    } catch (err) {
      if (err instanceof ApiClientError && err.status === 409) {
        setSlotAlert({
          message: err.body.message,
          nearest: err.body.details?.nearest_slots ?? [],
        });
      } else {
        setErrorMsg(err instanceof Error ? err.message : "Checkout failed");
      }
    } finally {
      setCheckoutLoading(false);
    }
  };

  const copyToken = async (token: string) => {
    try {
      await navigator.clipboard.writeText(token);
      setCopiedToken(true);
      window.setTimeout(() => setCopiedToken(false), 2000);
    } catch {
      // clipboard blocked fallback
    }
  };

  return (
    <div className="mx-auto max-w-[1100px] px-4 py-6">
      <div className="mb-5 flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-extrabold tracking-tight text-[#18181B]">
            Voice &amp; Hinglish Pre-Order
          </h1>
          <p className="text-sm text-[#52525B]">
            Speak or type naturally (e.g. &ldquo;1 chai 2 samosa&rdquo;) or tap dishes below to build your cart.
          </p>
        </div>

        <div className="flex items-center gap-2 rounded-full border border-[#E6E0D8] bg-white px-3 py-1.5 text-xs font-semibold text-[#18181B]">
          <span>Signed in as:</span>
          <span className="font-bold text-[#EA580C]">{student.name}</span>
          <span className="font-mono-tabular text-[#52525B]">({student.id})</span>
        </div>
      </div>

      {toastMsg && (
        <div className="mb-4 flex items-center gap-2 rounded-xl border border-[#10B981]/30 bg-[#10B981]/10 px-4 py-2.5 text-sm font-semibold text-[#065F46]">
          <CheckCircle2 className="h-4 w-4 text-[#10B981]" />
          <span>{toastMsg}</span>
        </div>
      )}

      {errorMsg && (
        <div className="mb-4 flex items-center gap-2 rounded-xl border border-[#EF4444]/30 bg-[#EF4444]/10 px-4 py-2.5 text-sm font-medium text-[#991B1B]">
          <AlertTriangle className="h-4 w-4 text-[#EF4444]" />
          <span>{errorMsg}</span>
        </div>
      )}

      <div className="grid gap-6 lg:grid-cols-[1.25fr_0.95fr]">
        {/* Left column: Voice/Text Composer, Confirmation Chips, Browsable Menu */}
        <div className="space-y-5">
          {/* Hero Voice & Text Composer */}
          <section className="rounded-2xl border border-[#E6E0D8] bg-white p-4 shadow-sm sm:p-5">
            <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2 text-sm font-bold text-[#18181B]">
                <Sparkles className="h-4 w-4 text-[#EA580C]" />
                <span>Code-Mixed Order Composer</span>
              </div>
              <label className="flex cursor-pointer items-center gap-2 text-xs font-medium text-[#52525B]">
                <input
                  type="checkbox"
                  checked={autoAddHighConf}
                  onChange={(e) => setAutoAddHighConf(e.target.checked)}
                  className="h-3.5 w-3.5 accent-[#EA580C]"
                />
                Auto-add high-confidence items
              </label>
            </div>

            <div className="flex gap-2">
              <textarea
                rows={2}
                value={inputText}
                onChange={(e) => setInputText(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === "Enter" && !e.shiftKey) {
                    e.preventDefault();
                    void runParse(inputText);
                  }
                }}
                placeholder='Try: "1 chai 2 samosa" or "2 masala dosa crispy, 1 chai kam sugar, 1:15 slot"'
                className="w-full resize-none rounded-xl border border-[#E6E0D8] bg-[#FAF8F5] px-3.5 py-2.5 text-sm text-[#18181B] placeholder-[#71717A] focus:border-[#EA580C] focus:bg-white focus:outline-none"
              />
              <button
                type="button"
                onClick={toggleVoiceMic}
                disabled={!speechCtor}
                title={
                  speechCtor
                    ? "Speak Hinglish/English order (en-IN)"
                    : "Browser Web Speech API unavailable — use text input"
                }
                className={`flex h-[62px] w-14 shrink-0 flex-col items-center justify-center rounded-xl border text-[11px] font-semibold transition ${
                  !speechCtor
                    ? "cursor-not-allowed border-[#E6E0D8] bg-[#F3EFEA] text-[#A1A1AA]"
                    : isListening
                    ? "animate-pulse border-[#EA580C] bg-[#EA580C] text-white shadow-md"
                    : "border-[#E6E0D8] bg-[#FAF8F5] text-[#18181B] hover:border-[#EA580C] hover:bg-[#FFF7ED]"
                }`}
              >
                {speechCtor ? <Mic className="h-5 w-5" /> : <MicOff className="h-5 w-5" />}
                <span>{isListening ? "Live" : "Mic"}</span>
              </button>
            </div>

            <div className="mt-3 flex flex-wrap items-center justify-between gap-2">
              <div className="flex flex-wrap items-center gap-1.5">
                {QUICK_PROMPTS.map((sample) => (
                  <button
                    key={sample}
                    type="button"
                    onClick={() => {
                      setInputText(sample);
                      void runParse(sample);
                    }}
                    className="rounded-full border border-[#E6E0D8] bg-[#FAF8F5] px-2.5 py-1 text-xs font-medium text-[#52525B] transition hover:border-[#EA580C] hover:text-[#EA580C]"
                  >
                    {sample}
                  </button>
                ))}
              </div>

              <div className="flex items-center gap-2">
                {lastParse && (
                  <span className="font-mono-tabular text-[11px] font-medium text-[#10B981]">
                    Parsed in {lastParse.latency_ms} ms
                  </span>
                )}
                <button
                  type="button"
                  onClick={() => void runParse(inputText)}
                  disabled={parseLoading || !inputText.trim()}
                  className="rounded-xl bg-[#EA580C] px-4 py-2 text-xs font-bold text-white transition hover:bg-[#C2410C] disabled:cursor-not-allowed disabled:opacity-50"
                >
                  {parseLoading ? "Parsing..." : "Parse & Add"}
                </button>
              </div>
            </div>

            {/* Draft Confirmation Chips (shown when confirmation needed or auto-add OFF) */}
            {(draftParsedItems.length > 0 || unparsedTokens.length > 0) && (
              <div className="mt-4 rounded-xl border border-[#F59E0B]/40 bg-[#FFFBEB] p-3">
                <div className="mb-2 flex items-center justify-between">
                  <span className="text-xs font-bold text-[#92400E]">
                    Confirm Parsed Items Before Adding to Cart
                  </span>
                  {draftParsedItems.length > 0 && (
                    <button
                      type="button"
                      onClick={commitDraftToCart}
                      className="rounded-lg bg-[#EA580C] px-3 py-1 text-xs font-bold text-white hover:bg-[#C2410C]"
                    >
                      Add {draftParsedItems.length} to Cart
                    </button>
                  )}
                </div>

                {unparsedTokens.length > 0 && (
                  <div className="mb-2 rounded-lg bg-white/80 px-2.5 py-1.5 text-xs text-[#92400E]">
                    Unrecognized phrase(s):{" "}
                    <span className="font-semibold">{unparsedTokens.join(", ")}</span> — tap a dish below if needed.
                  </div>
                )}

                <div className="flex flex-wrap gap-2">
                  {draftParsedItems.map((item, idx) => (
                    <div
                      key={`${item.menu_item_id}-${idx}`}
                      className="flex items-center gap-2 rounded-lg border border-[#E6E0D8] bg-white px-2.5 py-1.5 text-xs"
                    >
                      <span
                        className={`h-2 w-2 rounded-full ${
                          item.confidence >= 0.85 ? "bg-[#10B981]" : "bg-[#F59E0B]"
                        }`}
                      />
                      <span className="font-bold text-[#18181B]">
                        {item.quantity}× {item.dish_name}
                      </span>
                      {item.modifiers.map((mod) => (
                        <span
                          key={mod}
                          className="rounded bg-[#FFF7ED] px-1.5 py-0.5 text-[11px] font-medium text-[#EA580C]"
                        >
                          {formatModifierLabel(mod)}
                        </span>
                      ))}
                      <button
                        type="button"
                        onClick={() =>
                          setDraftParsedItems((prev) => prev.filter((_, i) => i !== idx))
                        }
                        className="text-[#71717A] hover:text-[#EF4444]"
                        title="Remove draft item"
                      >
                        ×
                      </button>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </section>

          {/* Browsable 18-Item Canteen Menu */}
          <section className="rounded-2xl border border-[#E6E0D8] bg-white p-4 shadow-sm sm:p-5">
            <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
              <h2 className="text-base font-bold text-[#18181B]">
                Campus Menu ({filteredMenu.length})
              </h2>
              <div className="relative w-full sm:w-56">
                <Search className="pointer-events-none absolute left-2.5 top-2 h-3.5 w-3.5 text-[#71717A]" />
                <input
                  type="text"
                  value={menuSearch}
                  onChange={(e) => setMenuSearch(e.target.value)}
                  placeholder="Search chai, dosa, samosa..."
                  className="w-full rounded-lg border border-[#E6E0D8] bg-[#FAF8F5] py-1.5 pl-8 pr-2.5 text-xs focus:border-[#EA580C] focus:bg-white focus:outline-none"
                />
              </div>
            </div>

            <div className="mb-3 flex flex-wrap gap-1.5">
              {categories.map((cat) => (
                <button
                  key={cat}
                  type="button"
                  onClick={() => setCategoryFilter(cat)}
                  className={`rounded-full px-3 py-1 text-xs font-semibold transition ${
                    categoryFilter === cat
                      ? "bg-[#18181B] text-white"
                      : "bg-[#F3EFEA] text-[#52525B] hover:bg-[#E6E0D8]"
                  }`}
                >
                  {cat}
                </button>
              ))}
            </div>

            <div className="grid gap-2.5 sm:grid-cols-2">
              {filteredMenu.map((dish) => (
                <div
                  key={dish.id}
                  className="flex items-center justify-between rounded-xl border border-[#E6E0D8] bg-[#FAF8F5] p-3 transition hover:border-[#EA580C]/60 hover:bg-white"
                >
                  <div className="min-w-0 pr-2">
                    <div className="truncate text-sm font-bold text-[#18181B]">
                      {dish.name}
                    </div>
                    <div className="mt-0.5 flex items-center gap-2 text-[11px] text-[#52525B]">
                      <span className="font-mono-tabular font-semibold text-[#18181B]">
                        ₹{dish.price_inr}
                      </span>
                      <span>• {dish.prep_minutes}m prep</span>
                      <span>• Wt {dish.complexity_weight}</span>
                    </div>
                  </div>
                  <button
                    type="button"
                    onClick={() => addMenuDishToCart(dish)}
                    className="flex shrink-0 items-center gap-1 rounded-lg border border-[#EA580C]/30 bg-[#FFF7ED] px-2.5 py-1.5 text-xs font-bold text-[#EA580C] transition hover:bg-[#EA580C] hover:text-white"
                  >
                    <Plus className="h-3.5 w-3.5" />
                    <span>Add</span>
                  </button>
                </div>
              ))}
            </div>
          </section>
        </div>

        {/* Right column: Active Cart, 5-Minute Slot Picker, Express QR Pass */}
        <div className="space-y-5">
          {/* Active Cart & Slot Checkout */}
          <section className="rounded-2xl border border-[#E6E0D8] bg-white p-4 shadow-sm sm:p-5">
            <div className="mb-3 flex items-center justify-between">
              <div className="flex items-center gap-2">
                <ShoppingBag className="h-4 w-4 text-[#EA580C]" />
                <h2 className="text-base font-bold text-[#18181B]">
                  Active Cart ({cartSummary.totalCount})
                </h2>
              </div>
              {cart.length > 0 && (
                <button
                  type="button"
                  onClick={() => setCart([])}
                  className="flex items-center gap-1 text-xs font-medium text-[#71717A] hover:text-[#EF4444]"
                >
                  <Trash2 className="h-3.5 w-3.5" />
                  Clear
                </button>
              )}
            </div>

            {cart.length === 0 ? (
              <div className="rounded-xl border border-dashed border-[#E6E0D8] bg-[#FAF8F5] px-4 py-6 text-center text-xs text-[#52525B]">
                Cart is empty. Speak or type an order, or tap <strong>+ Add</strong> on any dish.
              </div>
            ) : (
              <div className="space-y-2.5">
                {cart.map((item) => (
                  <div
                    key={item.key}
                    className="rounded-xl border border-[#E6E0D8] bg-[#FAF8F5] p-3"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <div>
                        <div className="text-sm font-bold text-[#18181B]">
                          {item.dish_name}
                        </div>
                        <div className="font-mono-tabular text-[11px] text-[#52525B]">
                          ₹{item.unit_price_inr * item.quantity} •{" "}
                          {item.complexity_weight * item.quantity} pts
                        </div>
                      </div>
                      <div className="flex items-center gap-1.5 rounded-lg border border-[#E6E0D8] bg-white px-1.5 py-1">
                        <button
                          type="button"
                          onClick={() => updateCartQuantity(item.key, -1)}
                          className="rounded p-0.5 text-[#52525B] hover:bg-[#F3EFEA]"
                        >
                          <Minus className="h-3.5 w-3.5" />
                        </button>
                        <span className="font-mono-tabular w-5 text-center text-xs font-bold">
                          {item.quantity}
                        </span>
                        <button
                          type="button"
                          onClick={() => updateCartQuantity(item.key, 1)}
                          className="rounded p-0.5 text-[#52525B] hover:bg-[#F3EFEA]"
                        >
                          <Plus className="h-3.5 w-3.5" />
                        </button>
                      </div>
                    </div>

                    {item.allowed_modifiers.length > 0 && (
                      <div className="mt-2 flex flex-wrap gap-1">
                        {item.allowed_modifiers.map((mod) => {
                          const active = item.modifiers.includes(mod);
                          return (
                            <button
                              key={mod}
                              type="button"
                              onClick={() => toggleCartModifier(item.key, mod)}
                              className={`rounded-md px-2 py-0.5 text-[11px] font-medium transition ${
                                active
                                  ? "bg-[#EA580C] text-white"
                                  : "border border-[#E6E0D8] bg-white text-[#52525B] hover:border-[#EA580C]"
                              }`}
                            >
                              {formatModifierLabel(mod)}
                            </button>
                          );
                        })}
                      </div>
                    )}
                  </div>
                ))}

                <div className="flex items-center justify-between rounded-xl bg-[#F3EFEA] px-3 py-2 text-xs font-semibold text-[#18181B]">
                  <span>
                    Kitchen Load: <span className="font-mono-tabular">{cartSummary.totalComplexity} pts</span>{" "}
                    (max {cartSummary.maxPrep}m prep)
                  </span>
                  <span className="font-mono-tabular text-sm font-extrabold">
                    ₹{cartSummary.totalPrice}
                  </span>
                </div>
              </div>
            )}

            {/* 5-Minute Slot Selector Grid */}
            <div className="mt-4">
              <div className="mb-2 flex items-center justify-between">
                <span className="text-xs font-bold uppercase tracking-wide text-[#52525B]">
                  5-Min Pickup Window
                </span>
                <span className="text-[11px] text-[#52525B]">25 pts max / slot</span>
              </div>

              {slotAlert && (
                <div className="mb-2.5 rounded-xl border border-[#EF4444]/30 bg-[#FEF2F2] p-3 text-xs text-[#991B1B]">
                  <div className="font-semibold">{slotAlert.message}</div>
                  {slotAlert.nearest.length > 0 && (
                    <div className="mt-2 flex flex-wrap gap-1.5">
                      {slotAlert.nearest.map((alt) => (
                        <button
                          key={alt.slot_id}
                          type="button"
                          onClick={() => {
                            setSelectedSlotId(alt.slot_id);
                            setSlotAlert(null);
                          }}
                          className="rounded-lg bg-white px-2.5 py-1 font-semibold text-[#EA580C] shadow-sm ring-1 ring-[#EA580C]/40 hover:bg-[#FFF7ED]"
                        >
                          Switch to {formatClockLabel(alt.start_time)} ({alt.remaining_points} pts free)
                        </button>
                      ))}
                    </div>
                  )}
                </div>
              )}

              <div className="grid grid-cols-3 gap-2">
                {slots.slice(0, 12).map((slot) => {
                  const selected = slot.slot_id === selectedSlotId;
                  const pct = Math.min(
                    100,
                    Math.round((slot.used_capacity_points / slot.max_capacity_points) * 100)
                  );
                  const blockedLead = slot.block_reason === "INSUFFICIENT_PREP_TIME" || slot.block_reason === "SLOT_PAST";
                  const full = slot.block_reason === "SLOT_FULL" || slot.status === "THROTTLED";

                  return (
                    <button
                      key={slot.slot_id}
                      type="button"
                      onClick={() => void handleSlotClick(slot)}
                      className={`rounded-xl border p-2 text-left transition ${
                        selected
                          ? "border-[#EA580C] bg-[#FFF7ED] ring-2 ring-[#EA580C]/30"
                          : !slot.is_eligible
                          ? full
                            ? "border-[#EF4444]/30 bg-[#FEF2F2]/70 text-[#991B1B]"
                            : "border-[#E6E0D8] bg-[#F3EFEA] text-[#71717A]"
                          : "border-[#E6E0D8] bg-white hover:border-[#10B981]"
                      }`}
                    >
                      <div className="flex items-center justify-between">
                        <span className="font-mono-tabular text-xs font-bold">
                          {formatClockLabel(slot.start_time)}
                        </span>
                        {blockedLead && <Lock className="h-3 w-3 text-[#71717A]" />}
                      </div>
                      <div className="mt-1 h-1.5 w-full overflow-hidden rounded-full bg-[#E6E0D8]">
                        <div
                          className={`h-full rounded-full ${
                            full
                              ? "bg-[#EF4444]"
                              : pct >= 80
                              ? "bg-[#F59E0B]"
                              : "bg-[#10B981]"
                          }`}
                          style={{ width: `${pct}%` }}
                        />
                      </div>
                      <div className="font-mono-tabular mt-1 text-[10px] opacity-80">
                        {slot.used_capacity_points}/{slot.max_capacity_points} pts
                      </div>
                    </button>
                  );
                })}
              </div>
            </div>

            <button
              type="button"
              disabled={cart.length === 0 || !selectedSlotId || checkoutLoading}
              onClick={() => void handleCheckout()}
              className="mt-4 w-full rounded-xl bg-[#EA580C] py-3 text-sm font-extrabold text-white shadow-sm transition hover:bg-[#C2410C] disabled:cursor-not-allowed disabled:opacity-50"
            >
              {checkoutLoading
                ? "Confirming Slot..."
                : cart.length === 0
                ? "Add Items to Checkout"
                : `Pay ₹${cartSummary.totalPrice} (Demo Checkout)`}
            </button>
          </section>

          {/* Express QR Pickup Pass */}
          {activeOrder && (
            <section className="rounded-2xl border border-[#E6E0D8] bg-white p-4 shadow-sm sm:p-5">
              <div className="mb-3 flex items-center justify-between">
                <div className="flex items-center gap-2">
                  <QrCode className="h-4 w-4 text-[#EA580C]" />
                  <h2 className="text-base font-bold text-[#18181B]">
                    Express QR Pass • {activeOrder.order_code}
                  </h2>
                </div>
                <span
                  className={`rounded-full px-2.5 py-0.5 text-[11px] font-bold ${
                    activeOrder.status === "PICKED_UP"
                      ? "bg-[#10B981]/15 text-[#065F46]"
                      : activeOrder.status === "READY"
                      ? "bg-[#10B981] text-white"
                      : activeOrder.status === "HOLD_EXPIRED"
                      ? "bg-[#EF4444]/15 text-[#991B1B]"
                      : "bg-[#FFF7ED] text-[#EA580C]"
                  }`}
                >
                  {activeOrder.status}
                </span>
              </div>

              <div className="flex flex-col items-center rounded-xl border border-[#E6E0D8] bg-[#FAF8F5] p-4">
                <div className="rounded-xl bg-white p-3 shadow-sm">
                  <QRCodeSVG value={activeOrder.qr_token} size={148} />
                </div>
                <div className="mt-3 text-center">
                  <div className="font-mono-tabular text-sm font-bold text-[#18181B]">
                    Pickup: {activeOrder.slot_label}
                  </div>
                  <div className="mt-0.5 flex items-center justify-center gap-1 text-xs text-[#52525B]">
                    <Clock className="h-3.5 w-3.5" />
                    <span>
                      Grace until{" "}
                      <span className="font-mono-tabular font-semibold">
                        {formatClockLabel(activeOrder.grace_expires_at)}
                      </span>
                    </span>
                  </div>
                </div>
                <button
                  type="button"
                  onClick={() => void copyToken(activeOrder.qr_token)}
                  className="mt-3 flex items-center gap-1.5 rounded-lg border border-[#E6E0D8] bg-white px-3 py-1.5 text-xs font-semibold text-[#18181B] hover:border-[#EA580C]"
                >
                  <Copy className="h-3.5 w-3.5" />
                  <span>{copiedToken ? "Token Copied!" : "Copy Signed QR Token"}</span>
                </button>
              </div>
            </section>
          )}

          {recentOrders.length > 0 && (
            <section className="rounded-2xl border border-[#E6E0D8] bg-white p-4 shadow-sm">
              <h3 className="mb-2 text-xs font-bold uppercase tracking-wide text-[#52525B]">
                Recent Orders ({student.name})
              </h3>
              <div className="space-y-1.5">
                {recentOrders.slice(0, 4).map((ord) => (
                  <button
                    key={ord.id}
                    type="button"
                    onClick={() => setActiveOrder(ord)}
                    className={`flex w-full items-center justify-between rounded-lg border px-3 py-2 text-left text-xs transition ${
                      activeOrder?.id === ord.id
                        ? "border-[#EA580C] bg-[#FFF7ED]"
                        : "border-[#E6E0D8] bg-[#FAF8F5] hover:bg-white"
                    }`}
                  >
                    <div>
                      <span className="font-mono-tabular font-bold">{ord.order_code}</span>{" "}
                      <span className="text-[#52525B]">• {ord.slot_label}</span>
                    </div>
                    <span className="font-semibold text-[#18181B]">{ord.status}</span>
                  </button>
                ))}
              </div>
            </section>
          )}
        </div>
      </div>
    </div>
  );
}
