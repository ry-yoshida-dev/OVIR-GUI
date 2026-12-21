import { describe, expect, it } from "vitest";
import { backPath, tabPath, tabsWidthOf, tabXOf } from "@/domain/binderGeometry";

describe("tab positions", () => {
  it("places each tab one width and gap after the previous", () => {
    expect(tabXOf(0)).toBe(0);
    expect(tabXOf(2)).toBe(372);
  });

  it("measures the tabs side by side without a gap after the last", () => {
    expect(tabsWidthOf(3)).toBe(556);
    expect(tabsWidthOf(1)).toBe(184);
    expect(tabsWidthOf(0)).toBe(0);
  });
});

describe("tabPath", () => {
  it("runs the first tab straight down into the sheet on its left", () => {
    expect(tabPath(0)).toBe(
      "M0 41 L0 11 A11 11 0 0 1 11 0 L173 0 A11 11 0 0 1 184 11 L184 30 A10 10 0 0 0 194 40 L194 41 Z",
    );
  });

  it("joins a later tab to the sheet by fillets on both sides", () => {
    expect(tabPath(186)).toBe(
      "M176 41 L176 40 A10 10 0 0 0 186 30 L186 11 A11 11 0 0 1 197 0 L359 0 A11 11 0 0 1 370 11 L370 30 A10 10 0 0 0 380 40 L380 41 Z",
    );
  });
});

describe("backPath", () => {
  it("draws a tab behind the chosen one, lowered and reaching under the band", () => {
    expect(backPath(372)).toBe("M372 52 L372 18 A11 11 0 0 1 383 7 L545 7 A11 11 0 0 1 556 18 L556 52 Z");
  });
});
