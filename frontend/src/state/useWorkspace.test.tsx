import { act, renderHook, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { isResults, isWorkspaceState } from "@/api/payloadGuards";
import type { ResultsUpdate, ServerEvent, StateUpdate } from "@/api/types";
import { useWorkspace } from "@/state/useWorkspace";
import { recordedReply } from "@/testing/recordedReplies";

/** Stands in for the browser's WebSocket, letting the test open, message and drop each connection. */
class FakeSocket {
  static readonly opened: FakeSocket[] = [];
  readonly url: string;
  isClosed = false;
  onopen: (() => void) | null = null;
  onmessage: ((message: MessageEvent<unknown>) => void) | null = null;
  onclose: (() => void) | null = null;

  constructor(url: string) {
    this.url = url;
    FakeSocket.opened.push(this);
  }

  static last(): FakeSocket {
    const socket = FakeSocket.opened.at(-1);
    if (socket === undefined) throw new RangeError("No socket was opened");
    return socket;
  }

  open(): void {
    act(() => this.onopen?.());
  }

  send(data: ServerEvent | string): void {
    const text = typeof data === "string" ? data : JSON.stringify(data);
    act(() => this.onmessage?.(new MessageEvent("message", { data: text })));
  }

  drop(): void {
    act(() => this.onclose?.());
  }

  close(): void {
    this.isClosed = true;
  }
}

const STATE: StateUpdate = { ...recordedReply("recognized_state", isWorkspaceState), media_revision: "media.1" };
const RESULTS: ResultsUpdate = { ...recordedReply("recognized_results", isResults), revision: "results.1" };

/** What the fake server answers, by address with its query; a missing address fails the request. */
let replies: Map<string, () => unknown>;
const fetchMock = vi.fn<typeof fetch>();

function requested(): string[] {
  return fetchMock.mock.calls.map(([url]) => String(url));
}

beforeEach(() => {
  FakeSocket.opened.length = 0;
  replies = new Map<string, () => unknown>([
    ["/api/state", () => STATE],
    ["/api/results", () => RESULTS],
    // Nothing changed since what the browser holds, unless a test says otherwise.
    ["/api/state?media_since=media.1", () => ({ ...STATE, media_since: "media.1", media: [] })],
    ["/api/results?since=results.1", () => ({ ...RESULTS, since: "results.1", paths: null, pictures: [] })],
  ]);
  fetchMock.mockReset();
  fetchMock.mockImplementation((input) => {
    const reply = replies.get(String(input));
    return Promise.resolve(
      reply === undefined
        ? new Response(JSON.stringify({ detail: "Not here" }), { status: 404 })
        : new Response(JSON.stringify(reply())),
    );
  });
  vi.stubGlobal("fetch", fetchMock);
  vi.stubGlobal("WebSocket", FakeSocket);
});

afterEach(() => {
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

async function connected() {
  const hook = renderHook(() => useWorkspace());
  FakeSocket.last().open();
  await waitFor(() => expect(hook.result.current.results).not.toBeNull());
  return hook;
}

describe("useWorkspace", () => {
  it("loads the state and the results once the events connect", async () => {
    const { result } = renderHook(() => useWorkspace());
    expect(result.current.connection).toBe("connecting");
    expect(FakeSocket.last().url).toMatch(/^ws:\/\/[^/]+\/api\/events$/);
    expect(fetchMock).not.toHaveBeenCalled();
    FakeSocket.last().open();
    await waitFor(() => expect(result.current.results).not.toBeNull());
    expect(result.current.connection).toBe("open");
    expect(result.current.state).toEqual(STATE);
    expect(result.current.results).toEqual(RESULTS);
    expect(result.current.resultsVersion).toBe(1);
    expect(result.current.classSetsVersion).toBe(1);
    expect(requested()).toEqual(["/api/state", "/api/results"]);
  });

  it("puts the changed pictures in place of their entries in the held results", async () => {
    const { result } = await connected();
    const [first, second] = result.current.results?.pictures ?? [];
    if (first === undefined || second === undefined) throw new RangeError("Two recorded pictures are needed");
    const changed = { ...second, findings: [] };
    replies.set("/api/results?since=results.1", () => ({
      ...RESULTS,
      revision: "results.2",
      since: "results.1",
      paths: null,
      pictures: [changed],
    }));
    FakeSocket.last().send({ type: "changed", topics: ["results"] });
    await waitFor(() => expect(result.current.resultsVersion).toBe(2));
    const pictures = result.current.results?.pictures ?? [];
    expect(pictures).toHaveLength(RESULTS.pictures.length);
    expect(pictures[0]).toBe(first);
    expect(pictures[1]).toEqual(changed);
    expect(requested().at(-1)).toBe("/api/results?since=results.1");
  });

  it("puts the changed files in place of their entries in the held state", async () => {
    const { result } = await connected();
    const [first, second] = result.current.state?.media ?? [];
    if (first === undefined || second === undefined) throw new RangeError("Two recorded files are needed");
    const changed = { ...second, name: "renamed.png" };
    replies.set("/api/state?media_since=media.1", () => ({
      ...STATE,
      media_revision: "media.2",
      media_since: "media.1",
      media: [changed],
    }));
    FakeSocket.last().send({ type: "changed", topics: ["state"] });
    await waitFor(() => expect(result.current.state?.media[1]).toEqual(changed));
    expect(result.current.state?.media[0]).toBe(first);
    expect(requested()).not.toContain("/api/results?since=results.1");
  });

  it("loads the whole results again when the change follows another table", async () => {
    const { result } = await connected();
    replies.set("/api/results?since=results.1", () => ({
      ...RESULTS,
      revision: "results.3",
      since: "results.2",
      paths: null,
      pictures: [],
    }));
    const whole = { ...RESULTS, revision: "results.3", pictures: RESULTS.pictures.slice(1) };
    replies.set("/api/results", () => whole);
    FakeSocket.last().send({ type: "changed", topics: ["results"] });
    await waitFor(() => expect(result.current.results).toEqual(whole));
    expect(requested().slice(-2)).toEqual(["/api/results?since=results.1", "/api/results"]);
  });

  it("counts changed class sets and shows notices once", async () => {
    const { result } = await connected();
    FakeSocket.last().send({ type: "changed", topics: ["class_sets"] });
    expect(result.current.classSetsVersion).toBe(2);
    const notice: ServerEvent = { type: "notice", level: "error", title: "Export failed", message: "Disk full" };
    FakeSocket.last().send(notice);
    FakeSocket.last().send(notice);
    expect(result.current.notices).toHaveLength(1);
    const [shown] = result.current.notices;
    expect(shown).toMatchObject({ title: "Export failed", message: "Disk full" });
    act(() => result.current.dismissNotice(shown?.id ?? -1));
    expect(result.current.notices).toEqual([]);
  });

  it("loads everything again on an event it cannot read", async () => {
    const { result } = await connected();
    const count = fetchMock.mock.calls.length;
    FakeSocket.last().send("not an event");
    expect(result.current.classSetsVersion).toBe(2);
    await waitFor(() =>
      expect(requested().slice(count)).toEqual(["/api/state?media_since=media.1", "/api/results?since=results.1"]),
    );
  });

  it("reports a failed load until a retry succeeds", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    replies.delete("/api/results");
    const { result } = renderHook(() => useWorkspace());
    FakeSocket.last().open();
    await waitFor(() => expect(result.current.loadError).toBe("Not here"));
    replies.set("/api/results", () => RESULTS);
    await act(() => vi.advanceTimersByTimeAsync(2000));
    await waitFor(() => expect(result.current.loadError).toBeNull());
    expect(result.current.results).toEqual(RESULTS);
  });

  it("connects again after the connection drops, and loads everything again", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    const { result } = await connected();
    const first = FakeSocket.last();
    first.drop();
    expect(result.current.connection).toBe("closed");
    await act(() => vi.advanceTimersByTimeAsync(1500));
    const second = FakeSocket.last();
    expect(second).not.toBe(first);
    expect(result.current.connection).toBe("connecting");
    const count = fetchMock.mock.calls.length;
    second.open();
    expect(result.current.connection).toBe("open");
    await waitFor(() =>
      expect(requested().slice(count)).toEqual(["/api/state?media_since=media.1", "/api/results?since=results.1"]),
    );
    expect(result.current.classSetsVersion).toBe(2);
  });

  it("tells why a server started again refuses the page, until it accepts it", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    const { result } = await connected();
    FakeSocket.last().drop();
    expect(result.current.refusal).toBeNull();
    fetchMock.mockImplementation(() =>
      Promise.resolve(
        new Response("Open the address printed in the terminal", {
          status: 403,
          headers: { "Content-Type": "text/plain; charset=utf-8" },
        }),
      ),
    );
    await act(() => vi.advanceTimersByTimeAsync(1500));
    FakeSocket.last().drop();
    await waitFor(() => expect(result.current.refusal).toBe("Open the address printed in the terminal"));
    await act(() => vi.advanceTimersByTimeAsync(1500));
    expect(result.current.refusal).not.toBeNull();
    FakeSocket.last().open();
    expect(result.current.refusal).toBeNull();
  });

  it("closes the connection and stops connecting once unmounted", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    const { unmount } = await connected();
    const socket = FakeSocket.last();
    unmount();
    expect(socket.isClosed).toBe(true);
    socket.drop();
    await vi.advanceTimersByTimeAsync(3000);
    expect(FakeSocket.opened).toHaveLength(1);
  });
});
