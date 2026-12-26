import type { Box, FrameInstance, FramePayload } from "@/api/types";
import { BELOW_MINIMUM_OPACITY, textColorOn, type DisplayOptions } from "./displayOptions";
import { type ClassColors, classColorOf, comparedOf, labelOf, visibleInstancesOf } from "./frameView";

/**
 * Placement of a picture on screen: screen = offset + picture coordinate × scale.
 */
export interface PictureView {
  readonly scale: number;
  readonly x: number;
  readonly y: number;
}

/** Width and height of the painted region in screen pixels, from the top left corner. */
export interface PaintedSize {
  readonly width: number;
  readonly height: number;
}

export type PaintContext = CanvasRenderingContext2D | OffscreenCanvasRenderingContext2D;

/**
 * What lies under a point: nothing, a shape that cannot be chosen, or a finding to choose.
 */
export type PaintedTarget =
  | { readonly kind: "none" }
  | { readonly kind: "shape" }
  | { readonly kind: "finding"; readonly index: number };

/**
 * Layer drawn over a picture on a canvas, with what lies under a point of the screen.
 */
export interface PaintedLayer {
  paint(context: PaintContext, view: PictureView, size: PaintedSize): void;
  targetAt(point: readonly [number, number], view: PictureView): PaintedTarget;
}

export interface PictureScene {
  readonly frame: FramePayload;
  readonly listedIndices: Set<number> | null;
  readonly highlightedIndex: number | null;
  // False while a drawing tool is on, so clicks on findings draw instead of choosing them.
  readonly isSelectable: boolean;
}

/** Creates a transparent canvas of the given size, to paint a translucent group on before it is put down at once. */
export type LayerFactory = (width: number, height: number) => PaintContext | null;

interface MaskPlan {
  readonly polygons: readonly (readonly number[])[];
  readonly color: string;
  readonly opacity: number;
  readonly fillOpacity: number | null;
  readonly strokeWidth: number;
  readonly dash: readonly number[];
  readonly haloWidth: number | null;
  readonly isHit: boolean;
}

interface BoxPlan {
  readonly box: Box;
  readonly color: string;
  readonly opacity: number;
  readonly fillOpacity: number;
  readonly strokeWidth: number;
  readonly isStroked: boolean;
  readonly dash: readonly number[];
  readonly haloWidth: number | null;
  readonly label: string | undefined;
  readonly isHit: boolean;
}

interface FindingPlan {
  readonly index: number | null;
  readonly opacity: number;
  readonly mask: MaskPlan | null;
  readonly box: BoxPlan;
  // Extent of the box and the mask in picture coordinates: left, top, right, bottom.
  readonly extent: Box;
  readonly widestStroke: number;
}

interface ScreenRect {
  readonly left: number;
  readonly top: number;
  readonly right: number;
  readonly bottom: number;
}

const LABEL_FONT_SIZE = 12;
const LABEL_PADDING = 3;
const LABEL_FONT = `${LABEL_FONT_SIZE}px ui-monospace, Menlo, Consolas, monospace`;
// Width of a label character in font sizes, an estimate that needs no text measuring.
const LABEL_CHARACTER_WIDTH = 0.6;
const WIDE_LABEL_CHARACTER_WIDTH = 1;
// Scripts written in squares, such as kana, kanji and hangul, and pictograms.
const WIDE_CHARACTERS = /[\u1100-\u115f\u2e80-\ua4cf\uac00-\ud7a3\uf900-\ufaff\ufe30-\ufe6f\uff01-\uff60\uffe0-\uffe6]|[\u{1f300}-\u{1faff}\u{20000}-\u{3fffd}]/gu;
// Baseline of the label text below its top, in font sizes.
const LABEL_BASELINE = 0.85;
const HIGHLIGHT_COLOR = "#ffffff";
const REJECTED_BOX_OPACITY = 0.55;
const REJECTED_MASK_OPACITY = 0.5;
const FILLED_BOX_OPACITY = 0.18;
const HIGHLIGHTED_BOX_OPACITY = 0.22;
const MAX_HIGHLIGHTED_MASK_OPACITY = 0.85;
const HIGHLIGHTED_MASK_OPACITY_INCREASE = 0.2;
const REJECTED_BOX_DASH: readonly number[] = [7, 4];
const REJECTED_MASK_DASH: readonly number[] = [6, 4];
const COMPARED_DASH: readonly number[] = [2, 3];
const SOLID: readonly number[] = [];
// The miter limit of SVG, which canvases set to 10 unless told.
const MITER_LIMIT = 4;

function defaultLayerFactory(width: number, height: number): PaintContext | null {
  if (typeof OffscreenCanvas === "undefined") return null;
  return new OffscreenCanvas(width, height).getContext("2d");
}

function extentOf(box: Box, polygons: readonly (readonly number[])[]): Box {
  let [left, top, right, bottom] = box;
  for (const polygon of polygons) {
    for (let index = 0; index + 1 < polygon.length; index += 2) {
      const x = polygon[index] ?? 0;
      const y = polygon[index + 1] ?? 0;
      left = Math.min(left, x);
      right = Math.max(right, x);
      top = Math.min(top, y);
      bottom = Math.max(bottom, y);
    }
  }
  return [left, top, right, bottom];
}

function hasPoints(polygons: readonly (readonly number[])[]): boolean {
  return polygons.some((polygon) => polygon.length >= 2);
}

function distanceToSegment(x: number, y: number, startX: number, startY: number, endX: number, endY: number): number {
  const deltaX = endX - startX;
  const deltaY = endY - startY;
  const lengthSquared = deltaX * deltaX + deltaY * deltaY;
  const along = lengthSquared === 0 ? 0 : Math.max(0, Math.min(1, ((x - startX) * deltaX + (y - startY) * deltaY) / lengthSquared));
  return Math.hypot(x - (startX + along * deltaX), y - (startY + along * deltaY));
}

/**
 * Draws the findings of a still picture on a canvas the way the viewer showed them as SVG: kept, rejected (dashed and
 * fainter), below the minimum (dimmed), compared (dotted) and the highlighted one on top with a white halo. Lines,
 * dashes and labels keep their size on screen at any zoom. Translucent findings are put down as one piece, so their
 * fill does not show through their outline.
 */
export class PictureFindingPainter implements PaintedLayer {
  private readonly plans: readonly FindingPlan[];
  private readonly createLayer: LayerFactory;
  private readonly layers: PaintContext[] = [];

  constructor(
    scene: PictureScene,
    options: DisplayOptions,
    classColors: ClassColors,
    createLayer: LayerFactory = defaultLayerFactory,
  ) {
    this.plans = PictureFindingPainter.plansOf(scene, options, classColors);
    this.createLayer = createLayer;
  }

  paint(context: PaintContext, view: PictureView, size: PaintedSize): void {
    context.save();
    context.lineJoin = "miter";
    context.lineCap = "butt";
    context.miterLimit = MITER_LIMIT;
    context.font = LABEL_FONT;
    context.textAlign = "start";
    context.textBaseline = "alphabetic";
    for (const plan of this.plans) {
      const bounds = this.boundsOf(plan, view);
      if (bounds.right < 0 || bounds.bottom < 0 || bounds.left > size.width || bounds.top > size.height) continue;
      this.withOpacity(context, plan.opacity, bounds, 0, (group, depth) => {
        if (plan.mask !== null) {
          const mask = plan.mask;
          this.withOpacity(group, mask.opacity, bounds, depth, (target) => this.paintMask(target, mask, view));
        }
        this.withOpacity(group, plan.box.opacity, bounds, depth, (target) => this.paintBox(target, plan.box, view));
      });
    }
    context.restore();
  }

  targetAt(point: readonly [number, number], view: PictureView): PaintedTarget {
    const [x, y] = point;
    let isShapeHit = false;
    for (let position = this.plans.length - 1; position >= 0; position -= 1) {
      const plan = this.plans[position];
      if (plan === undefined) continue;
      const bounds = this.boundsOf(plan, view);
      if (x < bounds.left || x > bounds.right || y < bounds.top || y > bounds.bottom) continue;
      const hit = this.hitOf(plan, x, y, view);
      if (hit === "chosen" && plan.index !== null) return { kind: "finding", index: plan.index };
      if (hit !== "none") {
        isShapeHit = true;
        break;
      }
    }
    return isShapeHit ? { kind: "shape" } : { kind: "none" };
  }

  private static plansOf(scene: PictureScene, options: DisplayOptions, classColors: ClassColors): FindingPlan[] {
    const plans: FindingPlan[] = [];
    const compared = comparedOf(scene.frame, options);
    if (compared !== null) {
      const prefix = `${compared.model_name}: `;
      for (const finding of compared.findings) plans.push(PictureFindingPainter.comparedPlanOf(finding, prefix, options, classColors));
    }
    const visible = visibleInstancesOf(scene.frame, scene.listedIndices, options);
    for (const finding of visible) {
      if (finding.index !== scene.highlightedIndex) plans.push(PictureFindingPainter.instancePlanOf(finding, false, scene, options, classColors));
    }
    for (const finding of visible) {
      if (finding.index === scene.highlightedIndex) plans.push(PictureFindingPainter.instancePlanOf(finding, true, scene, options, classColors));
    }
    return plans;
  }

  private static comparedPlanOf(finding: FrameInstance, prefix: string, options: DisplayOptions, classColors: ClassColors): FindingPlan {
    const color = classColorOf(classColors, finding.class_name);
    const isMaskDrawn = finding.polygons.length > 0 && options.isMaskShown && hasPoints(finding.polygons);
    const mask: MaskPlan | null = isMaskDrawn
      ? {
          polygons: finding.polygons,
          color,
          opacity: 1,
          fillOpacity: null,
          strokeWidth: options.lineWidth,
          dash: COMPARED_DASH,
          haloWidth: null,
          isHit: false,
        }
      : null;
    return {
      index: null,
      opacity: 1,
      mask,
      box: {
        box: finding.box,
        color,
        opacity: 1,
        fillOpacity: 0,
        strokeWidth: options.lineWidth,
        isStroked: true,
        dash: COMPARED_DASH,
        haloWidth: null,
        label: labelOf(finding, options, prefix),
        isHit: false,
      },
      extent: extentOf(finding.box, mask === null ? [] : finding.polygons),
      widestStroke: options.lineWidth,
    };
  }

  private static instancePlanOf(
    finding: FrameInstance,
    isHighlighted: boolean,
    scene: PictureScene,
    options: DisplayOptions,
    classColors: ClassColors,
  ): FindingPlan {
    const color = finding.color ?? classColorOf(classColors, finding.class_name);
    const isRejected = !finding.is_accepted;
    const hasMask = finding.polygons.length > 0;
    const isMaskShown = hasMask && options.isMaskShown;
    const maskLineWidth = Math.max(1, options.lineWidth - 1);
    const mask: MaskPlan | null =
      isMaskShown && hasPoints(finding.polygons)
        ? {
            polygons: finding.polygons,
            color,
            opacity: isRejected ? REJECTED_MASK_OPACITY : 1,
            fillOpacity: isHighlighted
              ? Math.min(MAX_HIGHLIGHTED_MASK_OPACITY, options.maskOpacity + HIGHLIGHTED_MASK_OPACITY_INCREASE)
              : options.maskOpacity,
            strokeWidth: isHighlighted ? maskLineWidth + 1 : maskLineWidth,
            dash: isRejected ? REJECTED_MASK_DASH : SOLID,
            haloWidth: isHighlighted ? maskLineWidth + 3 : null,
            isHit: scene.isSelectable,
          }
        : null;
    const isBoxHighlighted = isHighlighted && !isMaskShown;
    const isFilled = options.isFilled && !hasMask;
    const isBoxHidden = isMaskShown && !options.isMaskBoxShown && !isHighlighted;
    const boxStrokeWidth = isBoxHighlighted ? options.lineWidth + 2 : options.lineWidth;
    const boxHaloWidth = isBoxHighlighted ? boxStrokeWidth + 3 : null;
    return {
      index: finding.index,
      opacity: finding.is_passing ? 1 : BELOW_MINIMUM_OPACITY,
      mask,
      box: {
        box: finding.box,
        color,
        opacity: isRejected ? REJECTED_BOX_OPACITY : 1,
        fillOpacity: isBoxHighlighted ? HIGHLIGHTED_BOX_OPACITY : isFilled ? FILLED_BOX_OPACITY : 0,
        strokeWidth: boxStrokeWidth,
        isStroked: !isBoxHidden,
        dash: isRejected ? REJECTED_BOX_DASH : SOLID,
        haloWidth: boxHaloWidth,
        label: labelOf(finding, options),
        isHit: scene.isSelectable && !isBoxHidden,
      },
      extent: extentOf(finding.box, mask === null ? [] : finding.polygons),
      widestStroke: Math.max(boxHaloWidth ?? boxStrokeWidth, mask?.haloWidth ?? mask?.strokeWidth ?? 0),
    };
  }

  /** Screen rectangle holding everything a finding paints, with room for mitred corners. */
  private boundsOf(plan: FindingPlan, view: PictureView): ScreenRect {
    const [left, top, right, bottom] = plan.extent;
    const margin = plan.widestStroke * MITER_LIMIT * 0.5 + 2;
    const rect: { -readonly [Side in keyof ScreenRect]: number } = {
      left: view.x + left * view.scale - margin,
      top: view.y + top * view.scale - margin,
      right: view.x + right * view.scale + margin,
      bottom: view.y + bottom * view.scale + margin,
    };
    const label = plan.box.label;
    if (label !== undefined && label !== "") {
      const labelRect = this.labelRectOf(plan.box.box, label, view.scale);
      rect.left = Math.min(rect.left, view.x + labelRect.left * view.scale - 1);
      rect.top = Math.min(rect.top, view.y + labelRect.top * view.scale - 1);
      rect.right = Math.max(rect.right, view.x + (labelRect.left + labelRect.width) * view.scale + 1);
      rect.bottom = Math.max(rect.bottom, view.y + (labelRect.top + labelRect.height) * view.scale + 1);
    }
    return rect;
  }

  /** Label rectangle in picture coordinates, above the box unless that leaves the picture. */
  private labelRectOf(box: Box, label: string, scale: number): { left: number; top: number; width: number; height: number; fontSize: number; padding: number } {
    const [left, top] = box;
    const fontSize = LABEL_FONT_SIZE / scale;
    const padding = LABEL_PADDING / scale;
    const height = fontSize + padding * 2;
    const narrowText = label.replace(WIDE_CHARACTERS, "");
    const wideCount = [...label].length - [...narrowText].length;
    const textWidth = narrowText.length * fontSize * LABEL_CHARACTER_WIDTH + wideCount * fontSize * WIDE_LABEL_CHARACTER_WIDTH;
    const width = textWidth + padding * 2;
    return { left, top: top - height >= 0 ? top - height : top, width, height, fontSize, padding };
  }

  /**
   * Paints a group at an opacity: straight onto the context when opaque, otherwise on a layer that is then put down
   * with the opacity, the way SVG groups are.
   */
  private withOpacity(
    context: PaintContext,
    opacity: number,
    bounds: ScreenRect,
    depth: number,
    paint: (target: PaintContext, depth: number) => void,
  ): void {
    if (opacity >= 1) {
      paint(context, depth);
      return;
    }
    const canvasWidth = context.canvas.width;
    const canvasHeight = context.canvas.height;
    const layer = this.layerAt(depth, canvasWidth, canvasHeight);
    if (layer === null) {
      context.save();
      context.globalAlpha *= opacity;
      paint(context, depth + 1);
      context.restore();
      return;
    }
    const transform = context.getTransform();
    const left = Math.max(0, Math.floor(transform.a * bounds.left + transform.e));
    const top = Math.max(0, Math.floor(transform.d * bounds.top + transform.f));
    const right = Math.min(canvasWidth, Math.ceil(transform.a * bounds.right + transform.e));
    const bottom = Math.min(canvasHeight, Math.ceil(transform.d * bounds.bottom + transform.f));
    if (right <= left || bottom <= top) return;
    layer.setTransform(1, 0, 0, 1, 0, 0);
    layer.clearRect(left, top, right - left, bottom - top);
    layer.save();
    layer.setTransform(transform);
    layer.lineJoin = context.lineJoin;
    layer.lineCap = context.lineCap;
    layer.miterLimit = context.miterLimit;
    layer.font = context.font;
    layer.textAlign = context.textAlign;
    layer.textBaseline = context.textBaseline;
    paint(layer, depth + 1);
    layer.restore();
    context.save();
    context.setTransform(1, 0, 0, 1, 0, 0);
    context.globalAlpha = opacity;
    context.drawImage(layer.canvas, left, top, right - left, bottom - top, left, top, right - left, bottom - top);
    context.restore();
  }

  private layerAt(depth: number, width: number, height: number): PaintContext | null {
    const existing = this.layers[depth];
    if (existing !== undefined && existing.canvas.width === width && existing.canvas.height === height) return existing;
    const created = this.createLayer(width, height);
    if (created === null) return null;
    this.layers[depth] = created;
    return created;
  }

  private paintMask(context: PaintContext, mask: MaskPlan, view: PictureView): void {
    context.beginPath();
    for (const polygon of mask.polygons) {
      for (let index = 0; index + 1 < polygon.length; index += 2) {
        const x = view.x + (polygon[index] ?? 0) * view.scale;
        const y = view.y + (polygon[index + 1] ?? 0) * view.scale;
        if (index === 0) context.moveTo(x, y);
        else context.lineTo(x, y);
      }
      if (polygon.length >= 2) context.closePath();
    }
    if (mask.haloWidth !== null) this.stroke(context, HIGHLIGHT_COLOR, mask.haloWidth, SOLID);
    if (mask.fillOpacity !== null && mask.fillOpacity > 0) {
      const alpha = context.globalAlpha;
      context.globalAlpha = alpha * mask.fillOpacity;
      context.fillStyle = mask.color;
      context.fill("evenodd");
      context.globalAlpha = alpha;
    }
    this.stroke(context, mask.color, mask.strokeWidth, mask.dash);
  }

  private paintBox(context: PaintContext, box: BoxPlan, view: PictureView): void {
    const [left, top, right, bottom] = box.box;
    const width = Math.max(0, right - left);
    const height = Math.max(0, bottom - top);
    // SVG does not draw a rectangle without area.
    if (width > 0 && height > 0) {
      context.beginPath();
      context.rect(view.x + left * view.scale, view.y + top * view.scale, width * view.scale, height * view.scale);
      if (box.haloWidth !== null) this.stroke(context, HIGHLIGHT_COLOR, box.haloWidth, SOLID);
      if (box.fillOpacity > 0) {
        const alpha = context.globalAlpha;
        context.globalAlpha = alpha * box.fillOpacity;
        context.fillStyle = box.color;
        context.fill();
        context.globalAlpha = alpha;
      }
      if (box.isStroked) this.stroke(context, box.color, box.strokeWidth, box.dash);
    }
    if (box.label === undefined || box.label === "") return;
    const label = this.labelRectOf(box.box, box.label, view.scale);
    context.fillStyle = box.color;
    context.fillRect(
      view.x + label.left * view.scale,
      view.y + label.top * view.scale,
      label.width * view.scale,
      label.height * view.scale,
    );
    context.fillStyle = textColorOn(box.color);
    context.fillText(
      box.label,
      view.x + (label.left + label.padding) * view.scale,
      view.y + (label.top + label.padding + label.fontSize * LABEL_BASELINE) * view.scale,
    );
  }

  private stroke(context: PaintContext, color: string, width: number, dash: readonly number[]): void {
    context.strokeStyle = color;
    context.lineWidth = width;
    context.setLineDash(dash);
    context.stroke();
  }

  /**
   * Whether a screen point falls on a finding: "chosen" on the parts that choose it, "shape" on the halo of the
   * highlighted one while drawing, which catches the pointer without choosing.
   */
  private hitOf(plan: FindingPlan, x: number, y: number, view: PictureView): "chosen" | "shape" | "none" {
    // Compared findings let the pointer through to what lies under them.
    if (plan.index === null) return "none";
    const box = plan.box;
    const [left, top, right, bottom] = box.box;
    const isBoxDrawn = right - left > 0 && bottom - top > 0;
    const screenBox: Box = [view.x + left * view.scale, view.y + top * view.scale, view.x + right * view.scale, view.y + bottom * view.scale];
    const isOnHalo =
      (isBoxDrawn && box.haloWidth !== null && PictureFindingPainter.isOnRectEdge(screenBox, x, y, box.haloWidth)) ||
      (plan.mask !== null && plan.mask.haloWidth !== null && this.isOnOutline(plan.mask.polygons, x, y, view, plan.mask.haloWidth));
    if (box.isHit && isBoxDrawn && PictureFindingPainter.isInRect(screenBox, x, y, box.strokeWidth / 2)) return "chosen";
    const mask = plan.mask;
    const isOnMask =
      mask !== null &&
      ((mask.fillOpacity !== null && this.isInPolygons(mask.polygons, x, y, view)) ||
        this.isOnOutline(mask.polygons, x, y, view, mask.strokeWidth));
    if (mask?.isHit === true && isOnMask) return "chosen";
    if ((box.isHit || mask?.isHit === true) && isOnHalo) return "chosen";
    return isOnHalo ? "shape" : "none";
  }

  private static isInRect([left, top, right, bottom]: Box, x: number, y: number, margin: number): boolean {
    return x >= left - margin && x <= right + margin && y >= top - margin && y <= bottom + margin;
  }

  private static isOnRectEdge(box: Box, x: number, y: number, width: number): boolean {
    const half = width / 2;
    const [left, top, right, bottom] = box;
    const isInside = right - left > width && bottom - top > width && PictureFindingPainter.isInRect([left + half, top + half, right - half, bottom - half], x, y, 0);
    return PictureFindingPainter.isInRect(box, x, y, half) && !isInside;
  }

  private isOnOutline(polygons: readonly (readonly number[])[], x: number, y: number, view: PictureView, width: number): boolean {
    const half = width / 2;
    for (const polygon of polygons) {
      const count = Math.floor(polygon.length / 2);
      if (count < 2) continue;
      for (let current = 0, previous = count - 1; current < count; previous = current, current += 1) {
        const distance = distanceToSegment(
          x,
          y,
          view.x + (polygon[previous * 2] ?? 0) * view.scale,
          view.y + (polygon[previous * 2 + 1] ?? 0) * view.scale,
          view.x + (polygon[current * 2] ?? 0) * view.scale,
          view.y + (polygon[current * 2 + 1] ?? 0) * view.scale,
        );
        if (distance <= half) return true;
      }
    }
    return false;
  }

  /** Even-odd test over every polygon of a mask, so holes are left out. */
  private isInPolygons(polygons: readonly (readonly number[])[], x: number, y: number, view: PictureView): boolean {
    const pictureX = (x - view.x) / view.scale;
    const pictureY = (y - view.y) / view.scale;
    let isInside = false;
    for (const polygon of polygons) {
      const count = Math.floor(polygon.length / 2);
      for (let current = 0, previous = count - 1; current < count; previous = current, current += 1) {
        const currentX = polygon[current * 2] ?? 0;
        const currentY = polygon[current * 2 + 1] ?? 0;
        const previousX = polygon[previous * 2] ?? 0;
        const previousY = polygon[previous * 2 + 1] ?? 0;
        const isCrossing =
          currentY > pictureY !== previousY > pictureY &&
          pictureX < ((previousX - currentX) * (pictureY - currentY)) / (previousY - currentY) + currentX;
        if (isCrossing) isInside = !isInside;
      }
    }
    return isInside;
  }
}
