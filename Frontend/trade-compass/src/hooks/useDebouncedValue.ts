import { useState, useEffect } from "react";

/**
 * Returns a value that updates only after the source value has been stable for delayMs.
 * Used to stabilize S/R query key when loading older data (Phase 3).
 */
export function useDebouncedValue<T>(value: T, delayMs: number): T {
  const [debouncedValue, setDebouncedValue] = useState<T>(value);

  useEffect(() => {
    const t = setTimeout(() => setDebouncedValue(value), delayMs);
    return () => clearTimeout(t);
  }, [value, delayMs]);

  return debouncedValue;
}
