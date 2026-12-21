export interface TimelineSpan<Value> {
  readonly startFrame: number;
  readonly endFrame: number;
  readonly value: Value;
}

/**
 * Joins neighbouring spans with the same value, and spans too narrow to be told apart, so that the number of drawn
 * marks depends on the width of the timeline rather than on the length of the video.
 *
 * @param spans Spans in frame order.
 * @param narrowestFrames Frames that a mark has to cover to be drawn on its own.
 * @param mergedValue Value standing for two spans drawn as one.
 */
export function joinedSpans<Value>(
  spans: Iterable<TimelineSpan<Value>>,
  narrowestFrames: number,
  mergedValue: (left: Value, right: Value) => Value,
): TimelineSpan<Value>[] {
  // Spans being joined grow while the later ones are read.
  const joined: { -readonly [Key in keyof TimelineSpan<Value>]: TimelineSpan<Value>[Key] }[] = [];
  let last: (typeof joined)[number] | null = null;
  for (const span of spans) {
    if (last !== null) {
      const isContinued = span.startFrame <= last.endFrame && span.value === last.value;
      const isNarrow =
        last.endFrame - last.startFrame < narrowestFrames && span.startFrame - last.endFrame < narrowestFrames;
      if (isContinued || isNarrow) {
        last.value = isContinued ? last.value : mergedValue(last.value, span.value);
        last.endFrame = Math.max(last.endFrame, span.endFrame);
        continue;
      }
    }
    last = { ...span };
    joined.push(last);
  }
  return joined;
}
