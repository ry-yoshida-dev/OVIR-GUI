import { describe, expect, it } from "vitest";
import type { Box, FrameInstance, FramePayload } from "@/api/types";
import { DEFAULT_DISPLAY_OPTIONS, type DisplayOptions } from "@/domain/displayOptions";
import {
  type PaintContext,
  PictureFindingPainter,
  type PictureScene,
  type PictureView,
} from "@/domain/pictureFindingPainter";

type Call =
  | { kind: "stroke"; color: string; width: number; dash: readonly number[]; alpha: number }
  | { kind: "fill"; color: string; alpha: number; rule: string }
  | { kind: "fillRect"; color: string; rect: readonly number[] }
  | { kind: "fillText"; color: string; text: string; x: number; y: number }
  | { kind: "rect"; rect: readonly number[] }
  | { kind: "putDown"; alpha: number };

/**
 * 2D context that records what is painted, standing in for a canvas, which Node does not have.
 */
class RecordingContext {
  readonly calls: Call[];
  readonly canvas: { width: number; height: number };
  strokeStyle = "";
  fillStyle = "";
  lineWidth = 1;
  globalAlpha = 1;
  lineJoin = "miter";
  lineCap = "butt";
  miterLimit = 10;
  font = "";
  textAlign = "start";
  textBaseline = "alphabetic";
  private dash: readonly number[] = [];
  private readonly saved: number[] = [];

  constructor(calls: Call[], width = 200, height = 200) {
    this.calls = calls;
    this.canvas = { width, height };
  }

  save(): void {
    this.saved.push(this.globalAlpha);
  }
  restore(): void {
    this.globalAlpha = this.saved.pop() ?? 1;
  }
  setTransform(): void {}
  getTransform(): { a: number; d: number; e: number; f: number } {
    return { a: 1, d: 1, e: 0, f: 0 };
  }
  clearRect(): void {}
  beginPath(): void {}
  moveTo(): void {}
  lineTo(): void {}
  closePath(): void {}
  rect(x: number, y: number, width: number, height: number): void {
    this.calls.push({ kind: "rect", rect: [x, y, width, height] });
  }
  setLineDash(dash: readonly number[]): void {
    this.dash = dash;
  }
  stroke(): void {
    this.calls.push({ kind: "stroke", color: this.strokeStyle, width: this.lineWidth, dash: this.dash, alpha: this.globalAlpha });
  }
  fill(rule = "nonzero"): void {
    this.calls.push({ kind: "fill", color: this.fillStyle, alpha: this.globalAlpha, rule });
  }
  fillRect(x: number, y: number, width: number, height: number): void {
    this.calls.push({ kind: "fillRect", color: this.fillStyle, rect: [x, y, width, height] });
  }
  fillText(text: string, x: number, y: number): void {
    this.calls.push({ kind: "fillText", color: this.fillStyle, text, x, y });
  }
  drawImage(): void {
    this.calls.push({ kind: "putDown", alpha: this.globalAlpha });
  }

  /** The recorder answers every call the painter makes on a 2D context. */
  asContext(): PaintContext {
    return this as unknown as PaintContext;
  }
}

const RED = "#ff0000";
const VIEW: PictureView = { scale: 1, x: 0, y: 0 };
const SIZE = { width: 200, height: 200 };
const SQUARE: number[] = [10, 30, 30, 30, 30, 50, 10, 50];
const NO_LABELS: DisplayOptions = { ...DEFAULT_DISPLAY_OPTIONS, isLabelShown: false };

function instance(index: number, box: Box, overrides: Partial<FrameInstance> = {}): FrameInstance {
  return {
    index,
    class_name: "person",
    matched_prompt: null,
    matched_template: null,
    confidence: 0.9,
    box,
    area: null,
    is_accepted: true,
    is_passing: true,
    polygons: [],
    ...overrides,
  };
}

function frameOf(findings: FrameInstance[], compared: FrameInstance[] | null = null): FramePayload {
  return {
    path: "/picture.png",
    frame: null,
    task: "segmentation",
    result_frame: null,
    is_recognized: true,
    is_exact: true,
    outdated: null,
    findings,
    scores: [],
    compared: compared === null ? null : { model_name: "other", findings: compared, top_class: null },
  };
}

function sceneOf(frame: FramePayload, overrides: Partial<PictureScene> = {}): PictureScene {
  return { frame, listedIndices: null, highlightedIndex: null, isSelectable: true, ...overrides };
}

function painted(scene: PictureScene, options: DisplayOptions = NO_LABELS, view: PictureView = VIEW): Call[] {
  const calls: Call[] = [];
  const painter = new PictureFindingPainter(scene, options, new Map([["person", RED]]), (width, height) =>
    new RecordingContext(calls, width, height).asContext(),
  );
  painter.paint(new RecordingContext(calls).asContext(), view, SIZE);
  return calls;
}

function strokesOf(calls: readonly Call[]): Extract<Call, { kind: "stroke" }>[] {
  return calls.filter((call): call is Extract<Call, { kind: "stroke" }> => call.kind === "stroke");
}

describe("PictureFindingPainter.paint", () => {
  it("strokes a kept box solid with the line width and no fill", () => {
    const calls = painted(sceneOf(frameOf([instance(0, [10, 20, 50, 60])])));
    expect(calls).toEqual([
      { kind: "rect", rect: [10, 20, 40, 40] },
      { kind: "stroke", color: RED, width: 2, dash: [], alpha: 1 },
    ]);
  });

  it("puts a rejected finding down at once, its box dashed at 0.55 and its mask dashed at 0.5", () => {
    const rejected = instance(0, [10, 30, 30, 50], { is_accepted: false, polygons: [SQUARE] });
    const calls = painted(sceneOf(frameOf([rejected])), { ...NO_LABELS, isMaskBoxShown: true });
    expect(strokesOf(calls).map((call) => call.dash)).toEqual([[6, 4], [7, 4]]);
    expect(calls.filter((call) => call.kind === "putDown")).toEqual([
      { kind: "putDown", alpha: 0.5 },
      { kind: "putDown", alpha: 0.55 },
    ]);
  });

  it("dims a finding below the minimum as one piece", () => {
    const calls = painted(sceneOf(frameOf([instance(0, [10, 20, 50, 60], { is_passing: false })])), {
      ...NO_LABELS,
      belowMinimum: "dim",
    });
    expect(calls.filter((call) => call.kind === "putDown")).toEqual([{ kind: "putDown", alpha: 0.3 }]);
  });

  it("fills a mask by the even-odd rule and hides its box unless asked", () => {
    const calls = painted(sceneOf(frameOf([instance(0, [10, 30, 30, 50], { polygons: [SQUARE] })])));
    expect(calls).toEqual([
      { kind: "fill", color: RED, alpha: 0.45, rule: "evenodd" },
      { kind: "stroke", color: RED, width: 1, dash: [], alpha: 1 },
      { kind: "rect", rect: [10, 30, 20, 20] },
    ]);
  });

  it("paints the highlighted finding last, with a white halo and a stronger fill", () => {
    const calls = painted(
      sceneOf(frameOf([instance(0, [10, 20, 50, 60]), instance(1, [60, 20, 90, 60])]), { highlightedIndex: 0 }),
    );
    expect(calls.slice(2)).toEqual([
      { kind: "rect", rect: [10, 20, 40, 40] },
      { kind: "stroke", color: "#ffffff", width: 7, dash: [], alpha: 1 },
      { kind: "fill", color: RED, alpha: 0.22, rule: "nonzero" },
      { kind: "stroke", color: RED, width: 4, dash: [], alpha: 1 },
    ]);
  });

  it("dots compared findings under the own ones, with the full line width", () => {
    const calls = painted(sceneOf(frameOf([instance(0, [10, 20, 50, 60])], [instance(0, [5, 5, 40, 40], { polygons: [SQUARE] })])));
    expect(strokesOf(calls).map((call) => [call.width, call.dash])).toEqual([
      [2, [2, 3]],
      [2, [2, 3]],
      [2, []],
    ]);
    expect(calls.some((call) => call.kind === "fill")).toBe(false);
  });

  it("keeps lines and labels at their screen size when zoomed", () => {
    const calls = painted(sceneOf(frameOf([instance(0, [10, 20, 50, 60])])), DEFAULT_DISPLAY_OPTIONS, {
      scale: 2,
      x: 5,
      y: 0,
    });
    expect(calls).toEqual([
      { kind: "rect", rect: [25, 40, 80, 80] },
      { kind: "stroke", color: RED, width: 2, dash: [], alpha: 1 },
      { kind: "fillRect", color: RED, rect: [25, 22, 11 * 7.2 + 6, 18] },
      { kind: "fillText", color: "#ffffff", text: "person 0.90", x: 28, y: 22 + 3 + 10.2 },
    ]);
  });

  it("puts the label inside the box when there is no room above it", () => {
    const calls = painted(sceneOf(frameOf([instance(0, [10, 5, 50, 60])])), DEFAULT_DISPLAY_OPTIONS);
    expect(calls.find((call) => call.kind === "fillRect")).toMatchObject({ rect: [10, 5, expect.any(Number), 18] });
  });

  it("leaves out findings outside the painted region and boxes without area", () => {
    const calls = painted(sceneOf(frameOf([instance(0, [400, 400, 450, 450]), instance(1, [10, 10, 10, 50])])));
    expect(calls).toEqual([]);
  });
});

describe("PictureFindingPainter.targetAt", () => {
  const painterOf = (scene: PictureScene, options: DisplayOptions = NO_LABELS) =>
    new PictureFindingPainter(scene, options, new Map([["person", RED]]), () => null);

  it("chooses the finding painted on top", () => {
    const painter = painterOf(sceneOf(frameOf([instance(0, [0, 0, 100, 100]), instance(1, [40, 40, 60, 60])])));
    expect(painter.targetAt([50, 50], VIEW)).toEqual({ kind: "finding", index: 1 });
    expect(painter.targetAt([20, 20], VIEW)).toEqual({ kind: "finding", index: 0 });
    expect(painter.targetAt([150, 150], VIEW)).toEqual({ kind: "none" });
  });

  it("counts the outer half of a box line as the box", () => {
    const painter = painterOf(sceneOf(frameOf([instance(0, [10, 10, 50, 50])])));
    expect(painter.targetAt([9.2, 30], VIEW)).toEqual({ kind: "finding", index: 0 });
    expect(painter.targetAt([8.5, 30], VIEW)).toEqual({ kind: "none" });
  });

  it("chooses a mask by its area, not its hidden box, and leaves holes out", () => {
    const ring = [0, 0, 60, 0, 60, 60, 0, 60];
    const hole = [20, 20, 40, 20, 40, 40, 20, 40];
    const corner = instance(0, [0, 0, 100, 100], { polygons: [[0, 0, 10, 0, 0, 10]] });
    const painter = painterOf(sceneOf(frameOf([corner, instance(1, [0, 0, 60, 60], { polygons: [ring, hole] })])));
    expect(painter.targetAt([10, 50], VIEW)).toEqual({ kind: "finding", index: 1 });
    expect(painter.targetAt([30, 30], VIEW)).toEqual({ kind: "none" });
    expect(painter.targetAt([80, 80], VIEW)).toEqual({ kind: "none" });
  });

  it("lets the pointer through compared findings", () => {
    const painter = painterOf(sceneOf(frameOf([], [instance(0, [10, 10, 50, 50])])));
    expect(painter.targetAt([30, 30], VIEW)).toEqual({ kind: "none" });
  });

  it("lets the halo of the highlighted finding catch the pointer while drawing, without choosing it", () => {
    const painter = painterOf(sceneOf(frameOf([instance(0, [10, 10, 50, 50])]), { isSelectable: false, highlightedIndex: 0 }));
    expect(painter.targetAt([10, 30], VIEW)).toEqual({ kind: "shape" });
    expect(painter.targetAt([30, 30], VIEW)).toEqual({ kind: "none" });
  });

  it("chooses nothing while a drawing tool is on", () => {
    const painter = painterOf(sceneOf(frameOf([instance(0, [10, 10, 50, 50])]), { isSelectable: false }));
    expect(painter.targetAt([30, 30], VIEW)).toEqual({ kind: "none" });
  });
});
