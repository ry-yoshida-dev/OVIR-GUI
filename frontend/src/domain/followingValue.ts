/**
 * Holds back a loaded value until the value it depends on is at least as new, for two values that are loaded on their
 * own. The results of the server follow its state: results of media that the shown state does not know yet would be
 * asked for with the paths of media closed meanwhile.
 */
export class FollowingValue<Value> {
  private readonly onReleased: (value: Value) => void;
  private clock = 0;
  private leaderStartedAt = 0;
  private followerStartedAt = 0;
  private held: { readonly value: Value; readonly startedAt: number } | null = null;

  constructor(onReleased: (value: Value) => void) {
    this.onReleased = onReleased;
  }

  startLeader(): void {
    this.clock += 1;
    this.leaderStartedAt = this.clock;
  }

  startFollower(): void {
    this.clock += 1;
    this.followerStartedAt = this.clock;
  }

  /** Takes the loaded value; it is released at once when the leader has no change left to load. */
  settleFollower(value: Value, isLeaderCurrent: boolean): void {
    this.held = { value, startedAt: this.followerStartedAt };
    if (isLeaderCurrent) this.release();
  }

  /** Releases the held value once the leader is current, or was at least loaded later than the value. */
  settleLeader(isLeaderCurrent: boolean): void {
    if (this.held !== null && (isLeaderCurrent || this.leaderStartedAt > this.held.startedAt)) this.release();
  }

  private release(): void {
    if (this.held === null) return;
    const { value } = this.held;
    this.held = null;
    this.onReleased(value);
  }
}
