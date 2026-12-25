/** Checkout contact details are scoped to the current browsing session. */
export type Customer = { name: string; phone: string; address: string };
type StorageAccess = Pick<Storage, "getItem" | "setItem" | "removeItem">;

export const CUSTOMER_SESSION_KEY = "sanadak_customer";
export const emptyCustomer = (): Customer => ({ name: "", phone: "", address: "" });

export function getCustomerSessionStorage(): StorageAccess | null {
  try { return typeof window === "undefined" ? null : window.sessionStorage; }
  catch { return null; }
}

/** Remove legacy contact details without importing them into a new session. */
export function purgeLegacyCustomer(storage: StorageAccess) {
  try {
    const raw = storage.getItem("sanadak");
    if (raw === null) return;
    const value: unknown = JSON.parse(raw);
    if (value && typeof value === "object" && !Array.isArray(value) && "customer" in value) {
      const preferences: Record<string, unknown> = { ...value };
      delete preferences.customer;
      storage.setItem("sanadak", JSON.stringify(preferences));
    }
  } catch {
    // Keep usable preferences when possible; malformed private state is discarded.
    try { storage.removeItem("sanadak"); } catch { /* storage may be disabled */ }
  }
}

export function restoreCheckoutCustomer(storage: StorageAccess | null): Customer {
  if (!storage) return emptyCustomer();
  try {
    const raw = storage.getItem(CUSTOMER_SESSION_KEY);
    if (raw === null) return emptyCustomer();
    const value: unknown = JSON.parse(raw);
    if (value && typeof value === "object" &&
        "name" in value && typeof value.name === "string" &&
        "phone" in value && typeof value.phone === "string" &&
        "address" in value && typeof value.address === "string") {
      return { name: value.name, phone: value.phone, address: value.address };
    }
  } catch {
    // Invalid or unavailable storage must not restore a previous contact.
  }
  try { storage.removeItem(CUSTOMER_SESSION_KEY); } catch { /* storage may be disabled */ }
  return emptyCustomer();
}

export function persistCheckoutCustomer(storage: StorageAccess | null, customer: Customer) {
  if (!storage) return;
  try {
    const { name, phone, address } = customer;
    if (!name && !phone && !address) storage.removeItem(CUSTOMER_SESSION_KEY);
    else storage.setItem(CUSTOMER_SESSION_KEY, JSON.stringify({ name, phone, address }));
  } catch {
    // Checkout remains usable in memory when storage is disabled.
  }
}
