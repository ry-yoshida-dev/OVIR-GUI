import { isDeepEqual } from "./deepEquality";

export interface DraftCommitterOptions<Value> {
  /** Time without a further change after which a draft is sent. */
  readonly delayMilliseconds: number;
  /** Sends a draft, given what the server last took, and tells whether the server took it. */
  readonly commit: (draft: Value, known: Value | null) => Promise<boolean>;
  readonly onDraftChanged: (draft: Value | null) => void;
}

/** Time the server's own value may take to arrive after it took a draft, before a draft it changed is dropped. */
const SETTLE_MILLISECONDS = 3000;

/**
 * Holds a value the user is changing until the server shows it as its own. Drafts are sent one at a time, so a later
 * one never overtakes an earlier one, and those replaced while another is sent are skipped.
 */
export class DraftCommitter<Value> {
  private readonly options: DraftCommitterOptions<Value>;
  private draft: Value | null = null;
  private known: Value | null = null;
  private isDue = false;
  private sending: Promise<void> | null = null;
  private sendTimer: ReturnType<typeof setTimeout> | undefined;
  private settleTimer: ReturnType<typeof setTimeout> | undefined;

  constructor(options: DraftCommitterOptions<Value>) {
    this.options = options;
  }

  change(draft: Value): void {
    this.show(draft);
    this.isDue = true;
    clearTimeout(this.sendTimer);
    if (this.options.delayMilliseconds === 0) {
      void this.flush();
      return;
    }
    this.sendTimer = setTimeout(() => void this.flush(), this.options.delayMilliseconds);
  }

  /** Sends the draft now, resolving once nothing is left to send. */
  flush(): Promise<void> {
    clearTimeout(this.sendTimer);
    this.sending ??= this.sendAll().finally(() => {
      this.sending = null;
    });
    return this.sending;
  }

  /** Takes the value the server shows, which ends a draft that has become it. */
  observe(committed: Value | null): void {
    this.known = committed;
    this.settleIfShown();
  }

  /** Forgets the draft without sending it. */
  discard(): void {
    clearTimeout(this.sendTimer);
    this.isDue = false;
    this.show(null);
  }

  private async sendAll(): Promise<void> {
    while (this.isDue && this.draft !== null) {
      this.isDue = false;
      const draft = this.draft;
      const isTaken = await this.options.commit(draft, this.known);
      if (isTaken) this.known = draft;
      if (this.isDue || this.draft !== draft) continue;
      if (isTaken) this.settleTimer = setTimeout(() => this.show(null), SETTLE_MILLISECONDS);
      else this.show(null);
    }
  }

  private settleIfShown(): void {
    if (this.isDue || this.sending !== null || this.draft === null) return;
    if (isDeepEqual(this.draft, this.known)) this.show(null);
  }

  private show(draft: Value | null): void {
    clearTimeout(this.settleTimer);
    if (this.draft === draft) return;
    this.draft = draft;
    this.options.onDraftChanged(draft);
  }
}
