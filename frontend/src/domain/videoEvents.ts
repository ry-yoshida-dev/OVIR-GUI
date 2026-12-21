import type { FramePayload } from "@/api/types";

export interface ClassTrack {
  readonly className: string;
  readonly counts: readonly number[];
  readonly peakCount: number;
  readonly keptSampleCount: number;
  readonly eventCount: number;
  readonly totalFrames: number;
}

export interface VideoEvent {
  readonly key: string;
  readonly className: string;
  readonly startFrame: number;
  readonly endFrame: number;
  readonly shownEndFrame: number;
  readonly peakFrame: number;
  readonly peakConfidence: number;
  readonly maximumCount: number;
  readonly sampleCount: number;
}

export interface VideoEventSummary {
  readonly tracks: readonly ClassTrack[];
  readonly events: readonly VideoEvent[];
  readonly sampleFrames: readonly number[];
  // Frame up to which each sample stands for the video: the next sample, or one step on where the next is missing.
  readonly sampleEndFrames: readonly number[];
  readonly recognizedCount: number;
}

/** An event still growing while the later samples are read. */
type GrowingEvent = { -readonly [Key in keyof VideoEvent]: VideoEvent[Key] };

interface OpenEvent {
  readonly event: GrowingEvent;
  missedCount: number;
}

/**
 * Turns the per-frame findings of a video into one count track per class and the spans where each class keeps being found.
 *
 * Only findings that are accepted and above the class minimum are counted.
 */
export class VideoEventBuilder {
  private readonly frames: readonly FramePayload[];
  private readonly frameCount: number;
  private readonly frameStep: number;
  private readonly allowedMissCount: number;

  /**
   * @param frames Recognized frames in frame order.
   * @param frameCount Frames of the video.
   * @param frameStep Frames between two samples; samples further apart have frames between them that were not inferred.
   * @param allowedMissCount Samples without the class, inferred or not, that may lie inside one event.
   */
  constructor(
    frames: readonly FramePayload[],
    frameCount: number,
    frameStep: number,
    allowedMissCount: number,
  ) {
    this.frames = frames.filter(
      (frame) => frame.is_recognized && frame.frame !== null,
    );
    this.frameCount = frameCount;
    this.frameStep = Math.max(1, frameStep);
    this.allowedMissCount = Math.max(0, allowedMissCount);
  }

  build(): VideoEventSummary {
    const sampleFrames = this.frames.map((payload) => payload.frame ?? 0);
    const sampleEndFrames = sampleFrames.map((frame, position) =>
      Math.min(
        sampleFrames[position + 1] ?? this.frameCount,
        frame + this.frameStep,
        this.frameCount,
      ),
    );
    const countsByClass = new Map<string, number[]>();
    const openEvents = new Map<string, OpenEvent>();
    const events: VideoEvent[] = [];
    const closeMissed = (): void => {
      for (const [className, open] of openEvents) {
        if (open.missedCount <= this.allowedMissCount) continue;
        events.push(open.event);
        openEvents.delete(className);
      }
    };
    this.frames.forEach((payload, position) => {
      const frame = sampleFrames[position] ?? 0;
      const shownEndFrame = sampleEndFrames[position] ?? frame;
      const skippedCount =
        Math.ceil((frame - (sampleFrames[position - 1] ?? frame)) / this.frameStep) - 1;
      if (skippedCount > 0) {
        for (const open of openEvents.values()) open.missedCount += skippedCount;
        closeMissed();
      }
      const found = VideoEventBuilder.keptByClass(payload);
      for (const [className, sample] of found) {
        const counts =
          countsByClass.get(className) ??
          new Array<number>(sampleFrames.length).fill(0);
        counts[position] = sample.count;
        countsByClass.set(className, counts);
        const open = openEvents.get(className);
        if (open === undefined) {
          openEvents.set(className, {
            event: VideoEventBuilder.started(
              className,
              frame,
              shownEndFrame,
              sample,
            ),
            missedCount: 0,
          });
          continue;
        }
        VideoEventBuilder.extend(open.event, frame, shownEndFrame, sample);
        open.missedCount = 0;
      }
      for (const [className, open] of openEvents) {
        if (!found.has(className)) open.missedCount += 1;
      }
      closeMissed();
    });
    for (const open of openEvents.values()) events.push(open.event);
    events.sort(
      (left, right) =>
        left.startFrame - right.startFrame ||
        left.className.localeCompare(right.className),
    );
    const eventsByClass = new Map<string, VideoEvent[]>();
    for (const event of events) {
      const classEvents = eventsByClass.get(event.className);
      if (classEvents === undefined) eventsByClass.set(event.className, [event]);
      else classEvents.push(event);
    }
    const tracks: ClassTrack[] = [...countsByClass.entries()].map(
      ([className, counts]) => {
        const classEvents = eventsByClass.get(className) ?? [];
        return {
          className,
          counts,
          peakCount: counts.reduce((peak, count) => Math.max(peak, count), 0),
          keptSampleCount: counts.filter((count) => count > 0).length,
          eventCount: classEvents.length,
          totalFrames: classEvents.reduce(
            (total, event) => total + event.shownEndFrame - event.startFrame,
            0,
          ),
        };
      },
    );
    tracks.sort(
      (left, right) =>
        right.totalFrames - left.totalFrames ||
        right.peakCount - left.peakCount ||
        left.className.localeCompare(right.className),
    );
    return {
      tracks,
      events,
      sampleFrames,
      sampleEndFrames,
      recognizedCount: this.frames.length,
    };
  }

  private static keptByClass(
    payload: FramePayload,
  ): Map<string, { count: number; confidence: number }> {
    const found = new Map<string, { count: number; confidence: number }>();
    for (const finding of payload.findings) {
      if (!finding.is_accepted || !finding.is_passing) continue;
      const entry = found.get(finding.class_name) ?? {
        count: 0,
        confidence: 0,
      };
      entry.count += 1;
      entry.confidence = Math.max(entry.confidence, finding.confidence);
      found.set(finding.class_name, entry);
    }
    return found;
  }

  private static started(
    className: string,
    frame: number,
    shownEndFrame: number,
    sample: { count: number; confidence: number },
  ): GrowingEvent {
    return {
      key: `${className}@${frame}`,
      className,
      startFrame: frame,
      endFrame: frame,
      shownEndFrame,
      peakFrame: frame,
      peakConfidence: sample.confidence,
      maximumCount: sample.count,
      sampleCount: 1,
    };
  }

  private static extend(
    event: GrowingEvent,
    frame: number,
    shownEndFrame: number,
    sample: { count: number; confidence: number },
  ): void {
    event.endFrame = frame;
    event.shownEndFrame = shownEndFrame;
    event.sampleCount += 1;
    event.maximumCount = Math.max(event.maximumCount, sample.count);
    if (sample.confidence > event.peakConfidence) {
      event.peakConfidence = sample.confidence;
      event.peakFrame = frame;
    }
  }
}

/** Samples, by position, from the first to the last of one event. */
export interface SampleSpan {
  readonly first: number;
  readonly last: number;
}

/**
 * Spans of samples that make one event of a class found on the samples marked true, by the rule VideoEventBuilder
 * applies: this many samples without the class may lie inside one event.
 */
export function bridgedSampleSpans(isFoundBySample: readonly boolean[], allowedMissCount: number): readonly SampleSpan[] {
  const className = "class";
  const frames = isFoundBySample.map(
    (isFound, sample): FramePayload => ({
      path: "",
      frame: sample,
      task: "detection",
      result_frame: sample,
      is_recognized: true,
      is_exact: true,
      outdated: null,
      findings: isFound
        ? [
            {
              index: 0,
              class_name: className,
              matched_prompt: null,
              matched_template: null,
              confidence: 1,
              box: null,
              area: null,
              is_accepted: true,
              is_passing: true,
            },
          ]
        : [],
      scores: [],
      compared: null,
    }),
  );
  return new VideoEventBuilder(frames, isFoundBySample.length, 1, allowedMissCount)
    .build()
    .events.map((event) => ({ first: event.startFrame, last: event.endFrame }));
}
