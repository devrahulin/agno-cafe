import type { CartItem, MenuItemRead, OutletId } from "../types/api";

export function buildCartKey(menuItemId: number, modifiers: string[]): string {
  const sortedMods = [...modifiers].sort().join("|");
  return `${menuItemId}::${sortedMods}`;
}

export interface CartAdditionInput {
  menu_item_id: number;
  quantity: number;
  modifiers: string[];
}

/**
 * Deterministically merge new items into the Active Cart keyed by
 * (menu_item_id, sorted(modifiers)) per ARCHITECTURE.md Section 4.1.
 */
export function mergeCartItems(
  existing: CartItem[],
  additions: CartAdditionInput[],
  menuById: Map<number, MenuItemRead>
): CartItem[] {
  const map = new Map<string, CartItem>();
  for (const item of existing) {
    map.set(item.key, { ...item, modifiers: [...item.modifiers] });
  }

  for (const add of additions) {
    const dish = menuById.get(add.menu_item_id);
    if (!dish) continue;
    const normalizedMods = [...new Set(add.modifiers)].sort();
    const key = buildCartKey(dish.id, normalizedMods);
    const prev = map.get(key);
    if (prev) {
      map.set(key, {
        ...prev,
        quantity: Math.min(20, prev.quantity + add.quantity),
      });
    } else {
      map.set(key, {
        key,
        menu_item_id: dish.id,
        dish_name: dish.name,
        unit_price_inr: dish.price_inr,
        prep_minutes: dish.prep_minutes,
        complexity_weight: dish.complexity_weight,
        quantity: Math.min(20, Math.max(1, add.quantity)),
        modifiers: normalizedMods,
        allowed_modifiers: dish.allowed_modifiers,
      });
    }
  }

  return Array.from(map.values());
}

export function formatModifierLabel(mod: string): string {
  return mod.replaceAll("_", " ");
}

export function formatClockLabel(isoDateTime: string): string {
  const dt = new Date(isoDateTime);
  if (Number.isNaN(dt.getTime())) return isoDateTime;
  return dt.toLocaleTimeString([], { hour: "numeric", minute: "2-digit" });
}

const CANTEEN_OPEN_MIN = 8 * 60 + 30; // 08:30
const CANTEEN_CLOSE_MIN = 18 * 60 + 30; // 18:30

export function parseHHMMToMinutes(hhmm: string): number | null {
  const m = /^(\d{2}):(\d{2})$/.exec(hhmm.trim());
  if (!m) return null;
  const hh = Number(m[1]);
  const mm = Number(m[2]);
  if (hh < 0 || hh > 23 || mm < 0 || mm > 59) return null;
  return hh * 60 + mm;
}

export function minutesToHHMM(totalMinutes: number): string {
  const clamped = Math.max(0, Math.min(23 * 60 + 59, Math.round(totalMinutes)));
  const hh = String(Math.floor(clamped / 60)).padStart(2, "0");
  const mm = String(clamped % 60).padStart(2, "0");
  return `${hh}:${mm}`;
}

export function formatHHMM12h(hhmm: string): string {
  const mins = parseHHMMToMinutes(hhmm);
  if (mins === null) return hhmm;
  const h24 = Math.floor(mins / 60);
  const mm = String(mins % 60).padStart(2, "0");
  const period = h24 >= 12 ? "PM" : "AM";
  const h12 = h24 % 12 === 0 ? 12 : h24 % 12;
  return `${h12}:${mm} ${period}`;
}

export function addMinutesHHMM(hhmm: string, deltaMinutes: number): string {
  const mins = parseHHMMToMinutes(hhmm);
  if (mins === null) return hhmm;
  return minutesToHHMM(
    Math.min(CANTEEN_CLOSE_MIN, Math.max(CANTEEN_OPEN_MIN, mins + deltaMinutes))
  );
}

export function extractHHMMFromIso(isoDateTime: string): string {
  const m = /T(\d{2}:\d{2})/.exec(isoDateTime);
  if (m) return m[1];
  const dt = new Date(isoDateTime);
  if (Number.isNaN(dt.getTime())) return "13:10";
  return minutesToHHMM(dt.getHours() * 60 + dt.getMinutes());
}

export function defaultPickupWindow(referenceTime?: string): { from: string; to: string } {
  let baseMins = 12 * 60 + 55;
  if (referenceTime) {
    const refMin = parseHHMMToMinutes(extractHHMMFromIso(referenceTime));
    if (refMin !== null) baseMins = refMin;
  }
  const roundedStart = Math.ceil((baseMins + 12) / 5) * 5;
  const start = Math.max(
    CANTEEN_OPEN_MIN,
    Math.min(CANTEEN_CLOSE_MIN - 15, roundedStart)
  );
  const end = Math.min(CANTEEN_CLOSE_MIN, start + 15);
  return { from: minutesToHHMM(start), to: minutesToHHMM(end) };
}

export function validateCustomPickupRange(fromHHMM: string, toHHMM: string): string | null {
  const start = parseHHMMToMinutes(fromHHMM);
  const end = parseHHMMToMinutes(toHHMM);
  if (start === null || end === null) {
    return "Select both From and To pickup times.";
  }
  if (start < CANTEEN_OPEN_MIN || end > CANTEEN_CLOSE_MIN) {
    return "Kitchen pickup hours are 8:30 AM to 6:30 PM.";
  }
  const diff = end - start;
  if (diff <= 0) {
    return "End time (To) must be after start time (From).";
  }
  if (diff < 5) {
    return "Pickup window must be at least 5 minutes.";
  }
  if (diff > 120) {
    return "Pickup window cannot exceed 2 hours.";
  }
  return null;
}

export const OUTLET_LOCATIONS: Record<
  OutletId,
  { label: string; pickupPlace: string; shortPlace: string }
> = {
  canteen: {
    label: "Canteen",
    pickupPlace: "College Canteen — Express Pickup Counter",
    shortPlace: "College Canteen",
  },
  cafe_1: {
    label: "Cafe 1",
    pickupPlace: "Cafe 1 — St. Agnes Student Service Centre Counter",
    shortPlace: "Cafe 1 (Service Centre)",
  },
  cafe_2: {
    label: "Cafe 2",
    pickupPlace: "Cafe 2 — Express Pickup Counter",
    shortPlace: "Cafe 2",
  },
};

export function getOutletShortLabel(
  outlet: OutletId,
  serverLabel?: string | null
): string {
  return serverLabel || OUTLET_LOCATIONS[outlet]?.shortPlace || outlet;
}

export function getPickupPlaceLabel(
  outlet: OutletId,
  serverLocation?: string | null
): string {
  return serverLocation || OUTLET_LOCATIONS[outlet]?.pickupPlace || "Campus Canteen Counter";
}
