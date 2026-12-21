export interface RateLimitedLoaderOptions<Value> {
  readonly load: () => Promise<Value>;
  readonly onLoaded: (value: Value) => void;
  readonly onFailed: (error: unknown) => void;
}

const REFILL_MILLISECONDS = 1000;
const RETRY_MILLISECONDS = 2000;
/** Loads allowed in a row, so that the few changes of a short job show at once. */
const BURST_LOAD_COUNT = 5;

/**
 * Loads a value again whenever it is asked to, one load at a time and about one per second while the requests keep
 * coming, as they do during a long job. The last request is always followed by a load, and a failed load is retried.
 */
export class RateLimitedLoader<Value> {
  private readonly options: RateLimitedLoaderOptions<Value>;
  private allowance = BURST_LOAD_COUNT;
  private refilledAt = Date.now();
  private timer: ReturnType<typeof setTimeout> | undefined;
  private isLoading = false;
  private isRequested = false;
  private isExpedited = false;
  private isDisposed = false;

  constructor(options: RateLimitedLoaderOptions<Value>) {
    this.options = options;
  }

  request(): void {
    this.isRequested = true;
    this.schedule();
  }

  /** Lets the next load, or the one waiting, start without delay, for changes the user is waiting to see. */
  expedite(): void {
    this.isExpedited = true;
    if (this.timer === undefined) return;
    clearTimeout(this.timer);
    this.timer = undefined;
    this.schedule();
  }

  /** Whether something changed after the last load began. */
  get isOutdated(): boolean {
    return this.isRequested;
  }

  /** Whether nothing is being loaded or waiting to be. */
  get isSettled(): boolean {
    return !this.isLoading && !this.isRequested;
  }

  dispose(): void {
    this.isDisposed = true;
    clearTimeout(this.timer);
    this.timer = undefined;
  }

  private schedule(minimumDelay = 0): void {
    if (this.isDisposed || this.isLoading || !this.isRequested || this.timer !== undefined) return;
    const delay = this.isExpedited ? 0 : Math.max(minimumDelay, this.delayUntilAllowed());
    if (delay === 0) {
      void this.run();
      return;
    }
    this.timer = setTimeout(() => {
      this.timer = undefined;
      void this.run();
    }, delay);
  }

  private delayUntilAllowed(): number {
    const refilled = (Date.now() - this.refilledAt) / REFILL_MILLISECONDS;
    this.allowance = Math.min(BURST_LOAD_COUNT, this.allowance + refilled);
    this.refilledAt = Date.now();
    return this.allowance >= 1 ? 0 : Math.ceil((1 - this.allowance) * REFILL_MILLISECONDS);
  }

  private async run(): Promise<void> {
    this.isLoading = true;
    this.isRequested = false;
    this.isExpedited = false;
    this.allowance = Math.max(0, this.allowance - 1);
    let retryDelay = 0;
    try {
      const value = await this.options.load();
      if (!this.isDisposed) this.options.onLoaded(value);
    } catch (error) {
      if (!this.isDisposed) this.options.onFailed(error);
      this.isRequested = true;
      retryDelay = RETRY_MILLISECONDS;
    }
    this.isLoading = false;
    // Time spent loading does not count, so slow loads of a large value do not follow each other without a pause.
    this.refilledAt = Date.now();
    this.schedule(retryDelay);
  }
}
