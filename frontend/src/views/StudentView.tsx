import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  AlertTriangle,
  CheckCircle2,
  Clock,
  Copy,
  MapPin,
  Mic,
  MicOff,
  Minus,
  Plus,
  QrCode,
  Search,
  ShoppingBag,
  Sparkles,
  Store,
  Trash2,
} from "lucide-react";
import { QRCodeSVG } from "qrcode.react";
import { ApiClientError, api } from "../api/client";
import type {
  CartItem,
  MenuItemRead,
  OrderRead,
  OutletId,
  ParsedOrderItem,
  ParseOrderResponse,
  SlotCheckResponse,
  TimeSlotRead,
} from "../types/api";
import {
  addMinutesHHMM,
  buildCartKey,
  defaultPickupWindow,
  extractHHMMFromIso,
  formatClockLabel,
  formatHHMM12h,
  formatModifierLabel,
  getOutletShortLabel,
  getPickupPlaceLabel,
  mergeCartItems,
  parseHHMMToMinutes,
  validateCustomPickupRange,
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

const QUICK_PROMPTS_BY_OUTLET: Record<OutletId, string[]> = {
  canteen: [
    "1 chai 2 samosa",
    "2 masala dosa crispy, 1 tea kam sugar, 1:15 slot",
    "1 kori rotti spicy aur 2 golibaje",
  ],
  cafe_1: [
    "1 chicken roll 1 maggi",
    "2 veg puffs, 1 coffee kam sugar, 1:15 slot",
    "1 chicken burger aur 1 milkshake",
  ],
  cafe_2: [
    "1 paneer makhani rumali rotti 2 punjabi samosa",
    "1 chicken tikka roll spicy, 1 veg puff, 1:15 slot",
    "1 shawarma extra mayo aur 1 egg roll",
  ],
};

const OUTLET_OPTIONS: Array<{ id: OutletId; label: string }> = [
  { id: "canteen", label: "Canteen" },
  { id: "cafe_1", label: "Cafe 1" },
  { id: "cafe_2", label: "Cafe 2" },
];

export function StudentView({ referenceTime, student }: StudentViewProps) {
  const [selectedOutlet, setSelectedOutlet] = useState<OutletId>("canteen");
  const [allMenu, setAllMenu] = useState<MenuItemRead[]>([]);
  const [cartsByOutlet, setCartsByOutlet] = useState<Record<OutletId, CartItem[]>>({
    canteen: [],
    cafe_1: [],
    cafe_2: [],
  });
  const [pickupFrom, setPickupFrom] = useState<string>(
    () => defaultPickupWindow(referenceTime).from
  );
  const [pickupTo, setPickupTo] = useState<string>(
    () => defaultPickupWindow(referenceTime).to
  );
  const [rangeCheck, setRangeCheck] = useState<SlotCheckResponse | null>(null);
  const [rangeChecking, setRangeChecking] = useState(false);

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
  const qrPassRef = useRef<HTMLElement | null>(null);
  const [mealReviewText, setMealReviewText] = useState("");
  const [mealReviewResult, setMealReviewResult] = useState<
    import("../types/api").ReviewRead | null
  >(null);
  const [mealReviewLoading, setMealReviewLoading] = useState(false);

  const [isListening, setIsListening] = useState(false);
  const recognitionRef = useRef<SpeechRecognitionLike | null>(null);

  const speechCtor = useMemo<SpeechCtor | null>(() => {
    const win = window as unknown as {
      SpeechRecognition?: SpeechCtor;
      webkitSpeechRecognition?: SpeechCtor;
    };
    return win.SpeechRecognition || win.webkitSpeechRecognition || null;
  }, []);

  const cart = cartsByOutlet[selectedOutlet];

  const setCart = useCallback(
    (updater: CartItem[] | ((prev: CartItem[]) => CartItem[])) => {
      setCartsByOutlet((prev) => {
        const current = prev[selectedOutlet];
        const next = typeof updater === "function" ? updater(current) : updater;
        return { ...prev, [selectedOutlet]: next };
      });
    },
    [selectedOutlet]
  );

  const outletCounts = useMemo(() => {
    const counts: Record<OutletId, number> = { canteen: 0, cafe_1: 0, cafe_2: 0 };
    for (const item of allMenu) {
      if (item.outlet in counts) counts[item.outlet] += 1;
    }
    return counts;
  }, [allMenu]);

  const menu = useMemo(
    () => allMenu.filter((item) => item.outlet === selectedOutlet),
    [allMenu, selectedOutlet]
  );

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
      setAllMenu(menuRes);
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

  const localRangeError = useMemo(
    () => validateCustomPickupRange(pickupFrom, pickupTo),
    [pickupFrom, pickupTo]
  );

  const windowDurationMins = useMemo(() => {
    const start = parseHHMMToMinutes(pickupFrom);
    const end = parseHHMMToMinutes(pickupTo);
    if (start === null || end === null || end <= start) return 0;
    return end - start;
  }, [pickupFrom, pickupTo]);

  const checkSeqRef = useRef(0);

  const checkCustomWindow = useCallback(async () => {
    const seq = ++checkSeqRef.current;
    if (localRangeError || cart.length === 0) {
      setRangeCheck(null);
      setRangeChecking(false);
      if (cart.length === 0) setSlotAlert(null);
      return;
    }

    setRangeChecking(true);
    try {
      const check = await api.checkSlot({
        pickup_from: pickupFrom,
        pickup_to: pickupTo,
        outlet: selectedOutlet,
        items: cart.map((c) => ({ menu_item_id: c.menu_item_id, quantity: c.quantity })),
        reference_time: referenceTime,
      });
      if (seq !== checkSeqRef.current) return;
      setRangeCheck(check);
      if (check.eligible) {
        setSlotAlert(null);
      } else {
        setSlotAlert({ message: check.message, nearest: check.nearest_slots });
      }
    } catch {
      // handled cleanly by error state on action
    } finally {
      if (seq === checkSeqRef.current) {
        setRangeChecking(false);
      }
    }
  }, [localRangeError, cart, pickupFrom, pickupTo, selectedOutlet, referenceTime]);

  useEffect(() => {
    void checkCustomWindow();
  }, [checkCustomWindow]);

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
      void checkCustomWindow();
    };
    es.addEventListener("order_status_updated", refresh);
    es.addEventListener("order_created", refresh);
    return () => es.close();
  }, [student.id, checkCustomWindow]);

  const showToast = (msg: string) => {
    setToastMsg(msg);
    window.setTimeout(() => {
      setToastMsg((cur) => (cur === msg ? null : cur));
    }, 3500);
  };

  const applyRequestedSlotFromText = (hhmm: string | null) => {
    if (!hhmm) return;
    const duration = windowDurationMins >= 5 && windowDurationMins <= 120 ? windowDurationMins : 15;
    let nextTo = addMinutesHHMM(hhmm, duration);
    const fMin = parseHHMMToMinutes(hhmm);
    const tMin = parseHHMMToMinutes(nextTo);
    if (fMin !== null && tMin !== null && tMin - fMin < 5) {
      nextTo = addMinutesHHMM(hhmm, 5);
    }
    setPickupFrom(hhmm);
    setPickupTo(nextTo);
    setSlotAlert(null);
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
        outlet: selectedOutlet,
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

  const updateDraftQuantity = (idx: number, delta: number) => {
    setDraftParsedItems((prev) =>
      prev
        .map((item, i) =>
          i === idx ? { ...item, quantity: Math.min(20, item.quantity + delta) } : item
        )
        .filter((item) => item.quantity > 0)
    );
  };

  const toggleDraftModifier = (idx: number, mod: string) => {
    setDraftParsedItems((prev) =>
      prev.map((item, i) => {
        if (i !== idx) return item;
        const exists = item.modifiers.includes(mod);
        return {
          ...item,
          modifiers: exists
            ? item.modifiers.filter((m) => m !== mod)
            : [...item.modifiers, mod],
        };
      })
    );
  };

  const resolveUnparsedWithDish = (dishId: number) => {
    const dish = menuById.get(dishId);
    if (!dish) return;
    setDraftParsedItems((prev) => [
      ...prev,
      {
        menu_item_id: dish.id,
        dish_name: dish.name,
        quantity: 1,
        modifiers: [],
        confidence: 1.0,
        matched_span: dish.name,
      },
    ]);
    setUnparsedTokens((prev) => prev.slice(1));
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

  const applyDurationPreset = (minutes: number) => {
    const startMin = parseHHMMToMinutes(pickupFrom);
    if (startMin === null) return;
    setPickupTo(addMinutesHHMM(pickupFrom, minutes));
    setSlotAlert(null);
  };

  const applySuggestedSlot = (alt: TimeSlotRead) => {
    const nextFrom = extractHHMMFromIso(alt.start_time);
    const duration = windowDurationMins >= 5 && windowDurationMins <= 120 ? windowDurationMins : 15;
    let nextTo = addMinutesHHMM(nextFrom, duration);
    const fMin = parseHHMMToMinutes(nextFrom);
    const tMin = parseHHMMToMinutes(nextTo);
    if (fMin !== null && tMin !== null && tMin - fMin < 5) {
      nextTo = addMinutesHHMM(nextFrom, 5);
    }
    setPickupFrom(nextFrom);
    setPickupTo(nextTo);
    setSlotAlert(null);
  };

  const handleCheckout = async () => {
    if (cart.length === 0 || !pickupFrom || !pickupTo || localRangeError) return;
    setCheckoutLoading(true);
    setErrorMsg(null);
    setSlotAlert(null);

    try {
      const created = await api.createOrder({
        student_id: student.id,
        student_name: student.name,
        raw_input_text: cart.map((c) => `${c.quantity}x ${c.dish_name}`).join(", "),
        outlet: selectedOutlet,
        pickup_from: pickupFrom,
        pickup_to: pickupTo,
        reference_time: referenceTime,
        items: cart.map((c) => ({
          menu_item_id: c.menu_item_id,
          quantity: c.quantity,
          modifiers: c.modifiers,
        })),
      });
      setActiveOrder(created);
      setCart([]);
      setRangeCheck(null);
      setRecentOrders((prev) => [created, ...prev]);
      const pickupPlace = getPickupPlaceLabel(created.outlet, created.pickup_location);
      showToast(
        `Payment confirmed for ${created.order_code}! Pick up at ${created.slot_label} from ${pickupPlace}.`
      );
      window.requestAnimationFrame(() => {
        qrPassRef.current?.scrollIntoView({ behavior: "smooth", block: "nearest" });
      });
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

  const switchOutlet = (nextOutlet: OutletId) => {
    setSelectedOutlet(nextOutlet);
    setCategoryFilter("All");
    setMenuSearch("");
    setDraftParsedItems([]);
    setUnparsedTokens([]);
    setLastParse(null);
    setSlotAlert(null);
    setRangeCheck(null);
  };

  const activeOutletLabel =
    OUTLET_OPTIONS.find((o) => o.id === selectedOutlet)?.label ?? "Canteen";

  return (
    <div className="mx-auto max-w-[1100px] px-4 py-6">
      <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-extrabold tracking-tight text-[#18181B]">
            Voice &amp; Hinglish Pre-Order
          </h1>
          <p className="text-sm text-[#52525B]">
            Select an outlet menu, then speak or type naturally or tap dishes below to build your cart.
          </p>
        </div>

        <div className="flex items-center gap-2 rounded-full border border-[#E6E0D8] bg-white px-3 py-1.5 text-xs font-semibold text-[#18181B]">
          <span>Signed in as:</span>
          <span className="font-bold text-[#EA580C]">{student.name}</span>
          <span className="font-mono-tabular text-[#52525B]">({student.id})</span>
        </div>
      </div>

      {/* Menu Outlet Option Selector: Canteen | Cafe 1 | Cafe 2 */}
      <div className="mb-5 flex flex-wrap items-center gap-2 rounded-2xl border border-[#E6E0D8] bg-white p-2 shadow-sm">
        <span className="flex items-center gap-1.5 px-2.5 text-xs font-bold text-[#52525B]">
          <Store className="h-4 w-4 text-[#EA580C]" />
          Menu Option:
        </span>
        {OUTLET_OPTIONS.map((opt) => {
          const active = selectedOutlet === opt.id;
          const count = outletCounts[opt.id];
          return (
            <button
              key={opt.id}
              type="button"
              onClick={() => switchOutlet(opt.id)}
              className={`flex items-center gap-2 rounded-xl px-3.5 py-2 text-xs font-bold transition sm:text-sm ${
                active
                  ? "bg-[#EA580C] text-white shadow-sm"
                  : "bg-[#FAF8F5] text-[#18181B] hover:bg-[#F3EFEA]"
              }`}
            >
              <span>{opt.label}</span>
              <span
                className={`font-mono-tabular rounded-full px-2 py-0.5 text-[11px] ${
                  active ? "bg-white/20 text-white" : "bg-[#E6E0D8] text-[#52525B]"
                }`}
              >
                {count}
              </span>
            </button>
          );
        })}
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
                {QUICK_PROMPTS_BY_OUTLET[selectedOutlet].map((sample) => (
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
                  <div className="mb-2.5 flex flex-wrap items-center justify-between gap-2 rounded-lg bg-white/90 px-2.5 py-2 text-xs text-[#92400E]">
                    <div>
                      Unrecognized phrase(s):{" "}
                      <span className="font-semibold">{unparsedTokens.join(", ")}</span>
                    </div>
                    {menu.length > 0 && (
                      <select
                        value=""
                        onChange={(e) => {
                          const id = Number(e.target.value);
                          if (id) resolveUnparsedWithDish(id);
                        }}
                        className="rounded-md border border-[#F59E0B]/50 bg-white px-2 py-1 text-[11px] font-semibold text-[#18181B] focus:outline-none"
                      >
                        <option value="">+ Pick dish manually...</option>
                        {menu.map((dish) => (
                          <option key={dish.id} value={dish.id}>
                            {dish.name} (₹{dish.price_inr})
                          </option>
                        ))}
                      </select>
                    )}
                  </div>
                )}

                <div className="flex flex-wrap gap-2">
                  {draftParsedItems.map((item, idx) => {
                    const dishMeta = menuById.get(item.menu_item_id);
                    const availableExtraMods = (dishMeta?.allowed_modifiers ?? []).filter(
                      (m) => !item.modifiers.includes(m)
                    );
                    return (
                      <div
                        key={`${item.menu_item_id}-${idx}`}
                        className="flex flex-wrap items-center gap-2 rounded-xl border border-[#E6E0D8] bg-white px-2.5 py-1.5 text-xs shadow-xs"
                      >
                        <span
                          title={`Parser confidence: ${Math.round(item.confidence * 100)}%`}
                          className={`h-2 w-2 rounded-full ${
                            item.confidence >= 0.85 ? "bg-[#10B981]" : "bg-[#F59E0B]"
                          }`}
                        />
                        <div className="flex items-center gap-1 rounded-md border border-[#E6E0D8] bg-[#FAF8F5] px-1">
                          <button
                            type="button"
                            onClick={() => updateDraftQuantity(idx, -1)}
                            className="p-0.5 text-[#52525B] hover:text-[#18181B]"
                            title="Decrease quantity"
                          >
                            <Minus className="h-3 w-3" />
                          </button>
                          <span className="font-mono-tabular w-4 text-center font-bold">
                            {item.quantity}
                          </span>
                          <button
                            type="button"
                            onClick={() => updateDraftQuantity(idx, 1)}
                            className="p-0.5 text-[#52525B] hover:text-[#18181B]"
                            title="Increase quantity"
                          >
                            <Plus className="h-3 w-3" />
                          </button>
                        </div>
                        <span className="font-bold text-[#18181B]">{item.dish_name}</span>

                        {item.modifiers.map((mod) => (
                          <button
                            key={mod}
                            type="button"
                            onClick={() => toggleDraftModifier(idx, mod)}
                            title="Click to remove modifier"
                            className="rounded bg-[#FFF7ED] px-1.5 py-0.5 text-[11px] font-medium text-[#EA580C] hover:bg-[#FED7AA]"
                          >
                            {formatModifierLabel(mod)} ×
                          </button>
                        ))}

                        {availableExtraMods.length > 0 && (
                          <select
                            value=""
                            onChange={(e) => {
                              if (e.target.value) toggleDraftModifier(idx, e.target.value);
                            }}
                            className="rounded border border-dashed border-[#E6E0D8] bg-[#FAF8F5] px-1.5 py-0.5 text-[11px] text-[#52525B] focus:outline-none"
                          >
                            <option value="">+ mod</option>
                            {availableExtraMods.map((mod) => (
                              <option key={mod} value={mod}>
                                {formatModifierLabel(mod)}
                              </option>
                            ))}
                          </select>
                        )}

                        <button
                          type="button"
                          onClick={() =>
                            setDraftParsedItems((prev) => prev.filter((_, i) => i !== idx))
                          }
                          className="ml-0.5 text-[#71717A] hover:text-[#EF4444]"
                          title="Remove draft item"
                        >
                          ×
                        </button>
                      </div>
                    );
                  })}
                </div>
              </div>
            )}
          </section>

          {/* Browsable Outlet Menu */}
          <section className="rounded-2xl border border-[#E6E0D8] bg-white p-4 shadow-sm sm:p-5">
            <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
              <h2 className="text-base font-bold text-[#18181B]">
                {activeOutletLabel} Menu ({filteredMenu.length})
              </h2>
              <div className="relative w-full sm:w-56">
                <Search className="pointer-events-none absolute left-2.5 top-2 h-3.5 w-3.5 text-[#71717A]" />
                <input
                  type="text"
                  value={menuSearch}
                  onChange={(e) => setMenuSearch(e.target.value)}
                  placeholder="Search dish, roll, puff, samosa, dosa..."
                  className="w-full rounded-lg border border-[#E6E0D8] bg-[#FAF8F5] py-1.5 pl-8 pr-2.5 text-xs focus:border-[#EA580C] focus:bg-white focus:outline-none"
                />
              </div>
            </div>

            {menu.length === 0 ? (
              <div className="rounded-xl border border-dashed border-[#E6E0D8] bg-[#FAF8F5] px-4 py-8 text-center">
                <div className="text-sm font-bold text-[#18181B]">
                  {activeOutletLabel} menu items haven&apos;t been added yet
                </div>
                <p className="mt-1 text-xs text-[#52525B]">
                  Switch to the Canteen menu option to browse all {outletCounts.canteen} items.
                </p>
                <button
                  type="button"
                  onClick={() => switchOutlet("canteen")}
                  className="mt-3 rounded-lg bg-[#EA580C] px-3.5 py-1.5 text-xs font-bold text-white hover:bg-[#C2410C]"
                >
                  Open Canteen Menu
                </button>
              </div>
            ) : (
              <>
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
              </>
            )}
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
                  {activeOutletLabel} Cart ({cartSummary.totalCount})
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

            {/* Custom Pickup Time Window (From - To) */}
            <div className="mt-4">
              <div className="mb-2 flex items-center justify-between">
                <span className="flex items-center gap-1.5 text-xs font-bold uppercase tracking-wide text-[#52525B]">
                  <Clock className="h-3.5 w-3.5 text-[#EA580C]" />
                  Pickup Time Window
                </span>
                <span className="text-[11px] font-medium text-[#52525B]">
                  8:30 AM – 6:30 PM
                </span>
              </div>

              <div className="rounded-xl border border-[#E6E0D8] bg-[#FAF8F5] p-3">
                <div className="grid grid-cols-2 gap-2.5">
                  <div>
                    <label
                      htmlFor="pickup-from"
                      className="mb-1 flex items-center justify-between text-[11px] font-bold uppercase tracking-wide text-[#52525B]"
                    >
                      <span>From</span>
                      <span className="font-mono-tabular font-semibold text-[#18181B]">
                        {pickupFrom ? formatHHMM12h(pickupFrom) : "--"}
                      </span>
                    </label>
                    <input
                      id="pickup-from"
                      type="time"
                      min="08:30"
                      max="18:25"
                      value={pickupFrom}
                      onChange={(e) => {
                        setPickupFrom(e.target.value);
                        setSlotAlert(null);
                      }}
                      className="font-mono-tabular w-full rounded-lg border border-[#E6E0D8] bg-white px-2.5 py-2 text-sm font-bold text-[#18181B] outline-none transition focus:border-[#EA580C] focus:ring-2 focus:ring-[#EA580C]/20"
                    />
                  </div>

                  <div>
                    <label
                      htmlFor="pickup-to"
                      className="mb-1 flex items-center justify-between text-[11px] font-bold uppercase tracking-wide text-[#52525B]"
                    >
                      <span>To</span>
                      <span className="font-mono-tabular font-semibold text-[#18181B]">
                        {pickupTo ? formatHHMM12h(pickupTo) : "--"}
                      </span>
                    </label>
                    <input
                      id="pickup-to"
                      type="time"
                      min="08:35"
                      max="18:30"
                      value={pickupTo}
                      onChange={(e) => {
                        setPickupTo(e.target.value);
                        setSlotAlert(null);
                      }}
                      className="font-mono-tabular w-full rounded-lg border border-[#E6E0D8] bg-white px-2.5 py-2 text-sm font-bold text-[#18181B] outline-none transition focus:border-[#EA580C] focus:ring-2 focus:ring-[#EA580C]/20"
                    />
                  </div>
                </div>

                <div className="mt-2.5 flex flex-wrap items-center justify-between gap-1.5">
                  <span className="text-[11px] font-medium text-[#52525B]">Quick span:</span>
                  <div className="flex flex-wrap gap-1.5">
                    {[10, 15, 30, 45].map((mins) => (
                      <button
                        key={mins}
                        type="button"
                        onClick={() => applyDurationPreset(mins)}
                        className={`rounded-md px-2 py-0.5 text-[11px] font-semibold transition ${
                          windowDurationMins === mins
                            ? "bg-[#EA580C] text-white"
                            : "border border-[#E6E0D8] bg-white text-[#52525B] hover:border-[#EA580C] hover:text-[#EA580C]"
                        }`}
                      >
                        {mins}m
                      </button>
                    ))}
                  </div>
                </div>
              </div>

              {localRangeError && (
                <div className="mt-2.5 flex items-start gap-2 rounded-xl border border-[#EF4444]/30 bg-[#FEF2F2] p-2.5 text-xs font-medium text-[#991B1B]">
                  <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[#EF4444]" />
                  <span>{localRangeError}</span>
                </div>
              )}

              {!localRangeError && slotAlert && (
                <div className="mt-2.5 rounded-xl border border-[#EF4444]/30 bg-[#FEF2F2] p-3 text-xs text-[#991B1B]">
                  <div className="font-semibold">{slotAlert.message}</div>
                  {slotAlert.nearest.length > 0 && (
                    <div className="mt-2 flex flex-wrap gap-1.5">
                      {slotAlert.nearest.map((alt) => (
                        <button
                          key={alt.slot_id}
                          type="button"
                          onClick={() => applySuggestedSlot(alt)}
                          className="rounded-lg bg-white px-2.5 py-1 font-semibold text-[#EA580C] shadow-sm ring-1 ring-[#EA580C]/40 hover:bg-[#FFF7ED]"
                        >
                          Switch to {formatClockLabel(alt.start_time)} ({alt.remaining_points} pts free)
                        </button>
                      ))}
                    </div>
                  )}
                </div>
              )}

              {!localRangeError && !slotAlert && cart.length > 0 && rangeChecking && (
                <div className="mt-2.5 rounded-xl border border-[#E6E0D8] bg-[#FAF8F5] px-3 py-2 text-xs text-[#52525B]">
                  Checking kitchen availability for your window...
                </div>
              )}

              {!localRangeError && !slotAlert && cart.length > 0 && !rangeChecking && rangeCheck?.eligible && (
                <div className="mt-2.5 flex items-center justify-between gap-2 rounded-xl border border-[#10B981]/30 bg-[#10B981]/10 px-3 py-2 text-xs font-semibold text-[#065F46]">
                  <span className="flex items-center gap-1.5">
                    <CheckCircle2 className="h-3.5 w-3.5 shrink-0 text-[#10B981]" />
                    <span>
                      {rangeCheck.window_label ?? `${formatHHMM12h(pickupFrom)} - ${formatHHMM12h(pickupTo)}`}{" "}
                      ({windowDurationMins} min)
                    </span>
                  </span>
                  <span className="font-mono-tabular shrink-0 text-[11px]">
                    {rangeCheck.available_points ?? 25} pts free
                  </span>
                </div>
              )}

              {!localRangeError && !slotAlert && cart.length === 0 && (
                <div className="mt-2.5 flex items-center justify-between rounded-xl border border-[#E6E0D8] bg-white px-3 py-2 text-xs text-[#52525B]">
                  <span>Selected window:</span>
                  <span className="font-mono-tabular font-semibold text-[#18181B]">
                    {formatHHMM12h(pickupFrom)} – {formatHHMM12h(pickupTo)} ({windowDurationMins} min)
                  </span>
                </div>
              )}

              {cart.length > 0 && (
                <div className="mt-2 flex items-center gap-1.5 px-1 text-[11px] font-medium text-[#52525B]">
                  <MapPin className="h-3.5 w-3.5 shrink-0 text-[#EA580C]" />
                  <span>
                    Pickup place:{" "}
                    <strong className="font-semibold text-[#18181B]">
                      {getPickupPlaceLabel(selectedOutlet)}
                    </strong>
                  </span>
                </div>
              )}
            </div>

            <button
              type="button"
              disabled={
                cart.length === 0 ||
                Boolean(localRangeError) ||
                rangeChecking ||
                (rangeCheck !== null && !rangeCheck.eligible) ||
                checkoutLoading
              }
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
            <section
              ref={qrPassRef}
              className="rounded-2xl border border-[#E6E0D8] bg-white p-4 shadow-sm sm:p-5"
            >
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

              {/* Explicit Post-Payment When & Where Pickup Instructions */}
              <div className="mb-3 rounded-xl border border-[#10B981]/30 bg-[#10B981]/10 p-3">
                <div className="mb-1.5 flex items-center justify-between text-xs font-extrabold text-[#065F46]">
                  <span className="flex items-center gap-1.5">
                    <CheckCircle2 className="h-4 w-4 text-[#10B981]" />
                    Order Confirmed • Pickup Instructions
                  </span>
                  <span className="font-mono-tabular">₹{activeOrder.total_price_inr} Paid</span>
                </div>
                <div className="space-y-1.5 text-xs text-[#18181B]">
                  <div className="flex items-start gap-2">
                    <Clock className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[#EA580C]" />
                    <span>
                      Pick up between{" "}
                      <strong className="font-mono-tabular font-bold">
                        {activeOrder.slot_label}
                      </strong>{" "}
                      <span className="text-[#52525B]">
                        (grace until {formatClockLabel(activeOrder.grace_expires_at)})
                      </span>
                    </span>
                  </div>
                  <div className="flex items-start gap-2">
                    <MapPin className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[#EA580C]" />
                    <span>
                      Collect from{" "}
                      <strong className="font-bold">
                        {getPickupPlaceLabel(activeOrder.outlet, activeOrder.pickup_location)}
                      </strong>
                    </span>
                  </div>
                </div>
              </div>

              <div className="flex flex-col items-center rounded-xl border border-[#E6E0D8] bg-[#FAF8F5] p-4">
                <div className="rounded-xl bg-white p-3 shadow-sm">
                  <QRCodeSVG value={activeOrder.qr_token} size={148} />
                </div>
                <div className="mt-3 text-center">
                  <div className="font-mono-tabular text-sm font-bold text-[#18181B]">
                    {activeOrder.slot_label} •{" "}
                    {getOutletShortLabel(activeOrder.outlet, activeOrder.outlet_label)}
                  </div>
                  {activeOrder.items.length > 0 && (
                    <div className="mt-1 text-xs text-[#52525B]">
                      {activeOrder.items
                        .map((i) => `${i.quantity}× ${i.dish_name}`)
                        .join(", ")}
                    </div>
                  )}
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

              {/* Quick Post-Meal Review (feeds Manager ABSA Dashboard) */}
              {activeOrder.items.length > 0 && (
                <div className="mt-3 rounded-xl border border-[#E6E0D8] bg-white p-3">
                  <div className="mb-1.5 text-[11px] font-bold uppercase tracking-wide text-[#52525B]">
                    Quick Meal Feedback (ABSA)
                  </div>
                  <div className="flex gap-1.5">
                    <input
                      type="text"
                      value={mealReviewText}
                      onChange={(e) => setMealReviewText(e.target.value)}
                      placeholder="e.g. dosa thanda tha par delivery fast"
                      className="flex-1 rounded-lg border border-[#E6E0D8] bg-[#FAF8F5] px-2.5 py-1.5 text-xs focus:border-[#EA580C] focus:bg-white focus:outline-none"
                    />
                    <button
                      type="button"
                      disabled={mealReviewLoading || !mealReviewText.trim()}
                      onClick={() => {
                        const firstItem = activeOrder.items[0];
                        if (!firstItem || !mealReviewText.trim()) return;
                        setMealReviewLoading(true);
                        void api
                          .submitReview({
                            menu_item_id: firstItem.menu_item_id,
                            order_id: activeOrder.id,
                            raw_text: mealReviewText.trim(),
                          })
                          .then((res) => {
                            setMealReviewResult(res);
                            setMealReviewText("");
                          })
                          .finally(() => setMealReviewLoading(false));
                      }}
                      className="rounded-lg bg-[#18181B] px-3 py-1.5 text-xs font-bold text-white hover:bg-[#EA580C] disabled:opacity-50"
                    >
                      {mealReviewLoading ? "..." : "Send"}
                    </button>
                  </div>
                  {mealReviewResult && (
                    <div className="mt-2 flex flex-wrap gap-1">
                      {mealReviewResult.aspects.map((asp) => (
                        <span
                          key={asp.aspect}
                          className={`rounded-full px-2 py-0.5 text-[10px] font-bold ${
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
              )}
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
                      <span className="text-[#52525B]">
                        • {getOutletShortLabel(ord.outlet, ord.outlet_label)} • {ord.slot_label}
                      </span>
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
