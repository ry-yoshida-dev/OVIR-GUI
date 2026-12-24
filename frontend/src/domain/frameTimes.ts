/**
 * When each frame of a video is shown: evenly spaced, or at the times of a video whose frame rate varies.
 */
export class FrameTimes {
  private readonly frameCount: number;
  private readonly framesPerSecond: number;
  private readonly seconds: readonly number[] | null;

  /** @param seconds Time of every frame from the first one; null when they are evenly spaced. */
  constructor(frameCount: number, framesPerSecond: number, seconds: readonly number[] | null = null) {
    this.frameCount = frameCount;
    this.framesPerSecond = framesPerSecond;
    this.seconds = seconds;
  }

  get durationSeconds(): number {
    return this.secondsOf(this.frameCount);
  }

  /** Time a frame is shown from; for the frame count, when the last one ends. */
  secondsOf(frame: number): number {
    const last = this.seconds?.at(-1);
    if (this.seconds === null || last === undefined) return frame / this.framesPerSecond;
    // The last frame lasts for a usual one.
    return this.seconds[frame] ?? last + 1 / this.framesPerSecond;
  }

  /** Position among the frames, with a fraction between two of them, that is shown at a time. */
  frameAt(seconds: number): number {
    if (this.seconds === null) return seconds * this.framesPerSecond;
    let low = 0;
    let high = this.frameCount;
    while (high - low > 1) {
      const middle = Math.floor((low + high) / 2);
      if (this.secondsOf(middle) <= seconds) low = middle;
      else high = middle;
    }
    const start = this.secondsOf(low);
    return low + (seconds - start) / (this.secondsOf(high) - start);
  }
}
