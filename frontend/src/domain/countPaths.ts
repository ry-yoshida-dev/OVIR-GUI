import type { ClassTrack, VideoEventSummary } from "./videoEvents";

export interface CountPaths {
  readonly line: string;
  readonly area: string;
}

/**
 * Step line of the counts of one class along a video, and the area under it. Both stop where the video was not
 * inferred, instead of carrying the last count on.
 */
export function countPathsOf(
  track: ClassTrack,
  { sampleFrames, sampleEndFrames }: Pick<VideoEventSummary, "sampleFrames" | "sampleEndFrames">,
  xOf: (frame: number) => number,
  yOf: (count: number) => number,
): CountPaths {
  const baseline = yOf(0).toFixed(2);
  const lines: string[] = [];
  const areas: string[] = [];
  let line = "";
  let lineStart = "";
  let previousCount = 0;
  track.counts.forEach((count, position) => {
    const start = xOf(sampleFrames[position] ?? 0).toFixed(2);
    const y = yOf(count).toFixed(2);
    if (line === "") {
      line = `M${start} ${y}`;
      lineStart = start;
    } else if (count !== previousCount) line += ` H${start} V${y}`;
    previousCount = count;
    const endFrame = sampleEndFrames[position] ?? 0;
    if (endFrame === sampleFrames[position + 1]) return;
    line += ` H${xOf(endFrame).toFixed(2)}`;
    lines.push(line);
    areas.push(`${line} V${baseline} H${lineStart} Z`);
    line = "";
  });
  return { line: lines.join(" "), area: areas.join(" ") };
}
