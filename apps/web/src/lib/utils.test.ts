import { describe, expect, it } from "vitest";

import { bytes, compact, cost, duration, isActive, num, parseJson, pct, plural, relativeTime, reward, rowsChanged, shortHash, titleCase } from "./utils";

describe("formatters never invent a value for missing data", () => {
  it("shows a dash, not zero, when there is nothing to report", () => {
    for (const format of [pct, num, compact, reward, cost, duration, bytes]) {
      expect(format(null)).toBe("—");
      expect(format(undefined)).toBe("—");
    }
    expect(pct(Number.NaN)).toBe("—");
    expect(shortHash(null)).toBe("—");
  });

  it("formats rates, including real zeros", () => {
    expect(pct(0)).toBe("0%");
    expect(pct(0.5)).toBe("50%");
    expect(pct(2 / 3, 1)).toBe("66.7%");
    expect(pct(1)).toBe("100%");
  });

  it("formats rewards and costs", () => {
    expect(reward(1)).toBe("1.00");
    expect(reward(0.3333)).toBe("0.33");
    expect(cost(0)).toBe("$0");
    expect(cost(0.00042)).toBe("$0.0004");
    expect(cost(12.345)).toBe("$12.35");
  });

  it("formats durations across units", () => {
    expect(duration(0)).toBe("0 ms");
    expect(duration(250)).toBe("250 ms");
    expect(duration(1500)).toBe("1.5 s");
    expect(duration(42_000)).toBe("42 s");
    expect(duration(125_000)).toBe("2m 5s");
    expect(duration(3 * 3600_000 + 5 * 60_000)).toBe("3h 5m");
  });

  it("formats sizes and counts", () => {
    expect(bytes(0)).toBe("0 B");
    expect(bytes(1536)).toBe("1.5 KB");
    expect(bytes(5 * 1024 * 1024)).toBe("5.0 MB");
    expect(num(1234567)).toBe("1,234,567");
    expect(compact(950)).toBe("950");
    expect(compact(1_250_000)).toBe("1.3M");
  });
});

describe("helpers", () => {
  it("knows which run statuses are still active", () => {
    expect(["queued", "running", "paused"].every(isActive)).toBe(true);
    expect(["succeeded", "failed", "error", "cancelled", "timed_out", null, undefined].some(isActive)).toBe(false);
  });

  it("reports JSON errors instead of throwing", () => {
    expect(parseJson('{"a": 1}')).toEqual({ value: { a: 1 } });
    expect(parseJson("")).toEqual({ value: undefined });
    expect(parseJson("{nope").error).toBeTruthy();
  });

  it("describes times relative to now", () => {
    const now = Date.parse("2026-12-11T12:00:00Z");
    expect(relativeTime("2026-12-11T11:59:58Z", now)).toBe("just now");
    expect(relativeTime("2026-12-11T11:59:00Z", now)).toBe("1m ago");
    expect(relativeTime("2026-12-11T09:00:00Z", now)).toBe("3h ago");
    expect(relativeTime("2026-12-09T12:00:00Z", now)).toBe("2d ago");
    expect(relativeTime(null, now)).toBe("—");
  });

  it("turns identifiers into labels", () => {
    expect(titleCase("retention_days")).toBe("Retention days");
    expect(shortHash("abcdef0123456789", 6)).toBe("abcdef");
  });
});

describe("rowsChanged", () => {
  const total = (count: number) => ({ total_changes: count, tables: { tickets: { updated: count } } });
  it("tells what one call changed from the total since the start", () => {
    expect(rowsChanged({ step_changes: total(1), state_diff: total(3) })).toMatchObject({ own: 1, total: 3, tables: { tickets: { updated: 1 } } });
    expect(rowsChanged({ step_changes: total(0), state_diff: total(3) }).own).toBe(0);
  });
  it("does not pass a total off as the change of one call", () => {
    expect(rowsChanged({ state_diff: total(3) })).toMatchObject({ own: null, total: 3 });
    expect(rowsChanged({ state_diff: total(0) }).own).toBe(0);
    expect(rowsChanged(null)).toMatchObject({ own: 0, total: 0 });
  });
});

describe("plural", () => {
  it("chooses the word by the number", () => {
    expect(plural(1, "row")).toBe("1 row");
    expect(plural(1200, "row")).toBe("1,200 rows");
    expect(plural(2, "reply", "replies")).toBe("2 replies");
  });
});
