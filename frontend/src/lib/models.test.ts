import assert from "node:assert/strict";
import test from "node:test";
import { detectTheme, economics, irr, npv } from "./models.ts";

test("detects the three supported themes", () => {
  assert.equal(detectTheme("Small car park"), "parking");
  assert.equal(detectTheme("Lookout tower"), "tower");
  assert.equal(detectTheme("Two cottages"), "cottages");
});
test("npv at 0% equals undiscounted cash minus capex", () => assert.equal(npv(0, 100, 10, 15), 50));
test("irr is null when the investment never pays back", () => assert.equal(irr(100, 5, 15), null));
test("parking capacity is derived from capex", () => assert.equal(economics(120000, "parking").units, 48));
