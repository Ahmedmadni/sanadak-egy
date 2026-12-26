import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { describe, it } from "node:test";

describe("checkout contact privacy at the provider entry point", () => {
  it("does not persist checkout contact fields in durable browser preferences", () => {
    const source = readFileSync(new URL("./sanadak-context.tsx", import.meta.url), "utf8");
    assert.doesNotMatch(source, /localStorage\.setItem\("sanadak",\s*JSON\.stringify\(\{[^}]*\bcustomer\b/);
    assert.doesNotMatch(source, /setCustomerState\(p\.customer\)/);
    assert.match(source, /restoreCheckoutCustomer\(getCustomerSessionStorage\(\)\)/);
    assert.match(source, /persistCheckoutCustomer\(getCustomerSessionStorage\(\), customer\)/);
  });
});

import { CUSTOMER_SESSION_KEY, emptyCustomer, persistCheckoutCustomer, purgeLegacyCustomer, restoreCheckoutCustomer } from "./customer-browser-state.ts";

function storage(initial: Record<string, string> = {}) {
  const values = new Map(Object.entries(initial));
  return {
    getItem: (k: string) => values.get(k) ?? null,
    setItem: (k: string, v: string) => { values.set(k, v); },
    removeItem: (k: string) => { values.delete(k); },
  };
}

const contact = { name: "Synthetic customer", phone: "01000000000", address: "Synthetic address" };
describe("checkout customer session retention", () => {
  it("purges legacy persistent contacts without deleting cart or preferences", () => {
    const preferences = { lang: "ar", cart: [{ id: "one" }], bookings: [], sound: false };
    const durable = storage({ sanadak: JSON.stringify({ ...preferences, customer: contact }) });
    const session = storage();
    purgeLegacyCustomer(durable);
    assert.deepEqual(JSON.parse(durable.getItem("sanadak")!), preferences);
    assert.deepEqual(restoreCheckoutCustomer(session), emptyCustomer());
  });

  it("preserves contact on reload in the same session but not a new session", () => {
    const session = storage();
    persistCheckoutCustomer(session, contact);
    assert.deepEqual(restoreCheckoutCustomer(session), contact);
    assert.deepEqual(restoreCheckoutCustomer(storage()), emptyCustomer());
  });

  it("clears session data on logout rather than re-persisting blank private state", () => {
    const session = storage();
    persistCheckoutCustomer(session, contact);
    persistCheckoutCustomer(session, emptyCustomer());
    assert.equal(session.getItem(CUSTOMER_SESSION_KEY), null);
    assert.deepEqual(restoreCheckoutCustomer(session), emptyCustomer());
  });

  it("fails closed when session storage is unavailable", () => {
    assert.deepEqual(restoreCheckoutCustomer(null), emptyCustomer());
    assert.doesNotThrow(() => persistCheckoutCustomer(null, contact));
  });

  it("rejects malformed or nonstring customer data", () => {
    for (const raw of ["invalid", JSON.stringify({ name: 123, address: "x", phone: "y" })]) {
      const session = storage({ [CUSTOMER_SESSION_KEY]: raw });
      assert.deepEqual(restoreCheckoutCustomer(session), emptyCustomer());
      assert.equal(session.getItem(CUSTOMER_SESSION_KEY), null);
    }
  });
});
