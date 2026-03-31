import { describe, it, expect } from "vitest";
import { isDisplayablePrice } from "@/lib/chartDisplay";

describe("isDisplayablePrice", () => {
  it("accepts finite numbers including zero", () => {
    expect(isDisplayablePrice(0)).toBe(true);
    expect(isDisplayablePrice(100.5)).toBe(true);
    expect(isDisplayablePrice(-1)).toBe(true);
  });

  it("rejects non-finite and non-numbers", () => {
    expect(isDisplayablePrice(undefined)).toBe(false);
    expect(isDisplayablePrice(null)).toBe(false);
    expect(isDisplayablePrice(NaN)).toBe(false);
    expect(isDisplayablePrice(Infinity)).toBe(false);
    expect(isDisplayablePrice("1")).toBe(false);
  });
});
