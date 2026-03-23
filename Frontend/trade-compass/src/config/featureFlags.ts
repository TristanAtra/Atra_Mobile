export type FeatureFlag = "indicatorBatch" | "indicatorWarmup";

const DEFAULT_FLAGS: Record<FeatureFlag, boolean> = {
  indicatorBatch: true,
  indicatorWarmup: true,
};

export function getFeatureFlag(flag: FeatureFlag): boolean {
  if (typeof window === "undefined") {
    return DEFAULT_FLAGS[flag];
  }

  try {
    const stored = window.localStorage.getItem(`feature:${flag}`);
    if (stored === null) return DEFAULT_FLAGS[flag];
    return stored === "true";
  } catch {
    return DEFAULT_FLAGS[flag];
  }
}
