import type { CartItem, MenuItemRead } from "../types/api";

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
