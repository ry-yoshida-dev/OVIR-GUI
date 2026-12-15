import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { DraftCommitter } from "./draftCommitter";

interface Settings {
  confidence: number;
  overlap: number | null;
}

function setUp(delayMilliseconds = 0, replyMilliseconds = 10) {
  const drafts: (Settings | null)[] = [];
  const commit = vi.fn<(draft: Settings, known: Settings | null) => Promise<boolean>>(
    () => new Promise((resolve) => setTimeout(() => resolve(true), replyMilliseconds)),
  );
  const committer = new DraftCommitter<Settings>({
    delayMilliseconds,
    commit,
    onDraftChanged: (draft) => drafts.push(draft),
  });
  return { committer, commit, drafts };
}

const SERVER: Settings = { confidence: 0.1, overlap: null };

describe("DraftCommitter", () => {
  beforeEach(() => {
    vi.useFakeTimers();
  });
  afterEach(() => {
    vi.useRealTimers();
  });

  it("keeps the draft until the server shows it", async () => {
    const { committer, drafts } = setUp();
    committer.observe(SERVER);
    committer.change({ confidence: 0.3, overlap: null });
    await vi.advanceTimersByTimeAsync(20);
    committer.observe({ ...SERVER });
    expect(drafts).toEqual([{ confidence: 0.3, overlap: null }]);
    committer.observe({ confidence: 0.3, overlap: null });
    expect(drafts.at(-1)).toBeNull();
  });

  it("sends one at a time and skips drafts replaced meanwhile", async () => {
    const { committer, commit } = setUp();
    committer.change({ confidence: 0.2, overlap: null });
    committer.change({ confidence: 0.3, overlap: null });
    committer.change({ confidence: 0.3, overlap: 0.5 });
    expect(commit).toHaveBeenCalledTimes(1);
    await vi.advanceTimersByTimeAsync(20);
    expect(commit.mock.calls.map(([draft]) => draft)).toEqual([
      { confidence: 0.2, overlap: null },
      { confidence: 0.3, overlap: 0.5 },
    ]);
    expect(commit.mock.calls[1]?.[1]).toEqual({ confidence: 0.2, overlap: null });
  });

  it("waits for a pause in the changes, unless flushed", async () => {
    const { committer, commit } = setUp(120);
    committer.change({ confidence: 0.2, overlap: null });
    await vi.advanceTimersByTimeAsync(100);
    committer.change({ confidence: 0.3, overlap: null });
    await vi.advanceTimersByTimeAsync(100);
    expect(commit).not.toHaveBeenCalled();
    const flushed = committer.flush();
    expect(commit).toHaveBeenCalledTimes(1);
    await vi.advanceTimersByTimeAsync(10);
    await flushed;
    await vi.advanceTimersByTimeAsync(1000);
    expect(commit).toHaveBeenCalledTimes(1);
  });

  it("drops a draft the server refused", async () => {
    const { committer, commit, drafts } = setUp();
    commit.mockImplementationOnce(() => Promise.resolve(false));
    committer.change({ confidence: 2, overlap: null });
    await vi.advanceTimersByTimeAsync(0);
    expect(drafts.at(-1)).toBeNull();
  });

  it("drops a draft the server took but changed", async () => {
    const { committer, drafts } = setUp();
    committer.change({ confidence: 2, overlap: null });
    await vi.advanceTimersByTimeAsync(20);
    committer.observe({ confidence: 1, overlap: null });
    expect(drafts).toHaveLength(1);
    await vi.advanceTimersByTimeAsync(5000);
    expect(drafts.at(-1)).toBeNull();
  });

  it("sends nothing once discarded", async () => {
    const { committer, commit, drafts } = setUp(120);
    committer.change({ confidence: 0.2, overlap: null });
    committer.discard();
    await vi.advanceTimersByTimeAsync(1000);
    expect(commit).not.toHaveBeenCalled();
    expect(drafts.at(-1)).toBeNull();
  });
});
