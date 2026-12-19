import { Car, CarMask, Picture, Placed } from "@/features/canvas/CarPictures";

// Inferred frames of an example video: whether the car was found on each.
const FOUND = [true, true, false, true, false, false, true] as const;
const FRAME_WIDTH = 36;
const FRAME_HEIGHT = 24;
const FRAME_GAP = 3;
const CAR_SCALE = 0.5;
// The car body spans 13 to 51 and 14 to 35 before scaling.
const CAR_X = (FRAME_WIDTH - 38 * CAR_SCALE) / 2 - 13 * CAR_SCALE;
const CAR_Y = (FRAME_HEIGHT - 21 * CAR_SCALE) / 2 - 14 * CAR_SCALE;
const EVENT_Y = FRAME_HEIGHT + 4;
const EVENT_HEIGHT = 11;
const WIDTH = FOUND.length * FRAME_WIDTH + (FOUND.length - 1) * FRAME_GAP;
const HEIGHT = EVENT_Y + EVENT_HEIGHT + 1;

interface Span {
  readonly first: number;
  readonly last: number;
}

/** Spans of frames that make one event when this many frames without the class may lie inside one. */
export function bridgedSpans(found: readonly boolean[], allowedMissCount: number): Span[] {
  const spans: Span[] = [];
  let open: { first: number; last: number } | null = null;
  found.forEach((isFound, index) => {
    if (!isFound) return;
    if (open !== null && index - open.last - 1 <= allowedMissCount) {
      open.last = index;
      return;
    }
    if (open !== null) spans.push(open);
    open = { first: index, last: index };
  });
  if (open !== null) spans.push(open);
  return spans;
}

/**
 * Inferred frames of a video, with or without the car, over the events they make when gaps of this many frames are
 * bridged.
 */
export function GapBridgingPicture({ allowedMissCount }: { readonly allowedMissCount: number }) {
  const xOf = (index: number) => index * (FRAME_WIDTH + FRAME_GAP);
  return (
    <Picture width={WIDTH} height={HEIGHT} isBare>
      {FOUND.map((isFound, index) => (
        <g key={index}>
          <rect
            className="car-picture-frame"
            x={xOf(index) + 0.5}
            y={0.5}
            width={FRAME_WIDTH - 1}
            height={FRAME_HEIGHT - 1}
          />
          {isFound && (
            <Placed x={xOf(index) + CAR_X} y={CAR_Y} scale={CAR_SCALE}>
              <Car />
              <CarMask />
            </Placed>
          )}
        </g>
      ))}
      {bridgedSpans(FOUND, allowedMissCount).map((span, order) => {
        const x = xOf(span.first);
        const width = xOf(span.last) + FRAME_WIDTH - x;
        return (
          <g key={span.first}>
            <rect className="gap-bridging-event" x={x} y={EVENT_Y} width={width} height={EVENT_HEIGHT} />
            <text className="gap-bridging-event-text" x={x + width / 2} y={EVENT_Y + EVENT_HEIGHT - 3}>
              Event {order + 1}
            </text>
          </g>
        );
      })}
    </Picture>
  );
}
