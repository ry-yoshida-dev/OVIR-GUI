interface CountSample {
  readonly count: number;
  readonly at: number;
}

/**
 * Estimates the time a run still takes from how fast its count of finished pictures went up lately.
 */
export class ProgressPace {
  private static readonly WINDOW_MILLISECONDS = 30_000;
  private static readonly MINIMUM_ADVANCES = 2;
  private samples: CountSample[] = [];
  private total = 0;
  private advances = 0;

  /** Notes the count at a moment; a smaller count or another total starts a new run. */
  record(count: number, total: number, at: number): void {
    const last = this.samples[this.samples.length - 1];
    if (total !== this.total || (last !== undefined && count < last.count)) this.reset();
    this.total = total;
    const previous = this.samples[this.samples.length - 1];
    if (previous !== undefined && count === previous.count) return;
    if (previous !== undefined) this.advances += 1;
    this.samples.push({ count, at });
    // Keeps one sample from the edge of the window, so that a slow picture still leaves two to measure between.
    while (this.samples.length > 2 && at - (this.samples[1]?.at ?? at) >= ProgressPace.WINDOW_MILLISECONDS)
      this.samples.shift();
  }

  reset(): void {
    this.samples = [];
    this.total = 0;
    this.advances = 0;
  }

  /** Milliseconds left, or null until the count went up twice. */
  remainingMilliseconds(): number | null {
    const first = this.samples[0];
    const last = this.samples[this.samples.length - 1];
    if (this.advances < ProgressPace.MINIMUM_ADVANCES || first === undefined || last === undefined) return null;
    const elapsed = last.at - first.at;
    const advanced = last.count - first.count;
    if (elapsed <= 0 || advanced <= 0) return null;
    return (Math.max(0, this.total - last.count) * elapsed) / advanced;
  }
}

/**
 * Writes a time left as "< 1 min left", "3 min left" or "1 h 20 min left", rounding up to whole minutes.
 */
export function remainingTimeText(milliseconds: number): string {
  if (milliseconds < 60_000) return "< 1 min left";
  const minutes = Math.ceil(milliseconds / 60_000);
  if (minutes < 60) return `${minutes} min left`;
  const hours = Math.floor(minutes / 60);
  const rest = minutes % 60;
  return rest === 0 ? `${hours} h left` : `${hours} h ${rest} min left`;
}
