import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { placeBesidePane, roomBesidePane } from "@/domain/panelPlacement";

const SETUP_PANE = { left: 0, right: 300, top: 0, height: 900 };
const RESULTS_PANE = { left: 900, right: 1200, top: 0, height: 900 };
const SIZE = { width: 400, height: 200 };

describe("placeBesidePane", () => {
  beforeEach(() => {
    vi.stubGlobal("window", { innerWidth: 1200, innerHeight: 900 });
  });

  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("opens right of the setup pane, starting above the field so the headers line up", () => {
    const field = { left: 10, right: 290, top: 300, height: 30 };
    expect(placeBesidePane("right", field, SETUP_PANE, SIZE)).toEqual({ left: 310, top: 260 });
  });

  it("keeps a panel on the right inside the window", () => {
    const field = { left: 10, right: 290, top: 850, height: 30 };
    expect(placeBesidePane("right", field, SETUP_PANE, { width: 1000, height: 200 })).toEqual({ left: 192, top: 692 });
  });

  it("opens left of the results pane, centred on the control", () => {
    const control = { left: 950, right: 970, top: 400, height: 20 };
    expect(placeBesidePane("left", control, RESULTS_PANE, SIZE)).toEqual({ left: 488, top: 310 });
  });

  it("keeps a panel on the left inside the window", () => {
    const control = { left: 950, right: 970, top: 10, height: 20 };
    expect(placeBesidePane("left", control, { ...RESULTS_PANE, left: 100 }, SIZE)).toEqual({ left: 8, top: 8 });
  });
});

describe("roomBesidePane", () => {
  it("measures the window right of the setup pane", () => {
    expect(roomBesidePane("right", SETUP_PANE, 1200)).toBe(882);
  });

  it("measures the window left of the results pane", () => {
    expect(roomBesidePane("left", RESULTS_PANE, 1200)).toBe(880);
  });
});
