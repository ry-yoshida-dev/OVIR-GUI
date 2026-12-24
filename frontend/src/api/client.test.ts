import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { api, ApiError, onEdited, SHOW_URL } from "@/api/client";
import { ConnectionLostError } from "@/domain/connectionLostError";
import { UnexpectedDataError } from "@/domain/guards";

const fetchMock = vi.fn<typeof fetch>();

function jsonResponse(body: unknown, status = 200, statusText = "OK"): Response {
  return new Response(JSON.stringify(body), {
    status,
    statusText,
    headers: { "Content-Type": "application/json" },
  });
}

function sentRequest(index = 0): { readonly url: string; readonly init: RequestInit } {
  const call = fetchMock.mock.calls[index];
  if (call === undefined) throw new RangeError(`No request ${index} was sent`);
  const [url, init] = call;
  return { url: String(url), init: init ?? {} };
}

beforeEach(() => {
  fetchMock.mockReset();
  vi.stubGlobal("fetch", fetchMock);
});

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("errors of the server", () => {
  it("are thrown with the detail it gives", async () => {
    fetchMock.mockResolvedValue(jsonResponse({ detail: "No such file" }, 404, "Not Found"));
    const reply = api.openPaths(["/missing.png"]);
    await expect(reply).rejects.toThrow(ApiError);
    await expect(reply).rejects.toThrow("No such file");
  });

  it("name the place of each problem found in the request", async () => {
    fetchMock.mockResolvedValue(
      jsonResponse(
        {
          detail: [
            { loc: ["body", "frame"], msg: "Input should be a valid integer" },
            { msg: "Field required" },
            "free text",
          ],
        },
        422,
        "Unprocessable Content",
      ),
    );
    await expect(api.show("/clip.mp4", 1)).rejects.toThrow(
      'body.frame: Input should be a valid integer; Field required; "free text"',
    );
  });

  it("fall back to the status without a readable detail", async () => {
    fetchMock.mockResolvedValue(new Response("<html>broken</html>", { status: 500, statusText: "Internal Server Error" }));
    await expect(api.statistics()).rejects.toThrow("500 Internal Server Error");
  });

  it("are told in the words of a plain text answer", async () => {
    fetchMock.mockResolvedValue(
      new Response("Open the address", { status: 403, headers: { "Content-Type": "text/plain; charset=utf-8" } }),
    );
    await expect(api.statistics()).rejects.toMatchObject({ message: "Open the address", status: 403 });
  });

  it("are told apart from a server that cannot be reached", async () => {
    fetchMock.mockRejectedValue(new TypeError("Failed to fetch"));
    await expect(api.statistics()).rejects.toThrow(ConnectionLostError);
  });

  it("include replies that do not have the types of the API", async () => {
    fetchMock.mockResolvedValue(jsonResponse({ is_following_playback: "yes" }));
    const reply = api.show("/clip.mp4", 3);
    await expect(reply).rejects.toThrow(UnexpectedDataError);
    await expect(reply).rejects.toThrow(`Unexpected data from POST ${SHOW_URL} at is_following_playback`);
  });

  it("name the endpoint without its query", async () => {
    fetchMock.mockResolvedValue(jsonResponse({}));
    await expect(api.results("rev.1")).rejects.toThrow("Unexpected data from GET /api/results at ");
    expect(sentRequest().url).toBe("/api/results?since=rev.1");
  });
});

describe("request bodies", () => {
  it("are sent as JSON", async () => {
    fetchMock.mockResolvedValue(jsonResponse({ is_following_playback: true }));
    await expect(api.show("/clip.mp4", 4, true)).resolves.toEqual({ is_following_playback: true });
    const { init } = sentRequest();
    expect(init.method).toBe("POST");
    expect(init.headers).toEqual({ "Content-Type": "application/json" });
    expect(JSON.parse(String(init.body))).toEqual({ path: "/clip.mp4", frame: 4, is_playing: true });
  });

  it("are sent as a form for files, with the type left to the browser", async () => {
    fetchMock.mockResolvedValue(jsonResponse({}));
    await api.upload([{ file: new File(["x"], "a.png"), name: "folder/a.png" }], true);
    const { url, init } = sentRequest();
    expect(url).toBe("/api/uploads?is_first_shown=true");
    expect(init.body).toBeInstanceOf(FormData);
    expect(init.headers).toBeUndefined();
  });
});

describe("onEdited", () => {
  it("is told of every request that can change the state, once carried out", async () => {
    const listener = vi.fn<(url: string) => void>();
    const stop = onEdited(listener);
    fetchMock.mockImplementation(() => Promise.resolve(jsonResponse({ is_following_playback: false })));
    await api.closeMedia(["/a.png"]);
    await api.show("/clip.mp4", 2);
    expect(listener.mock.calls).toEqual([["/api/media/close"], [SHOW_URL]]);
    stop();
    await api.closeMedia(["/a.png"]);
    expect(listener).toHaveBeenCalledTimes(2);
  });

  it("is not told of reads, refused requests or frames passed over while seeking", async () => {
    const listener = vi.fn<(url: string) => void>();
    const stop = onEdited(listener);
    fetchMock.mockResolvedValueOnce(jsonResponse({ is_following_playback: false }));
    await api.show("/clip.mp4", 2, false, true);
    fetchMock.mockResolvedValueOnce(jsonResponse({ detail: "busy" }, 409, "Conflict"));
    await expect(api.closeMedia(["/a.png"])).rejects.toThrow("busy");
    fetchMock.mockResolvedValueOnce(jsonResponse({ entry_count: 2 }));
    await expect(api.exportFolderEntryCount("/media")).resolves.toEqual({ entry_count: 2 });
    stop();
    expect(listener).not.toHaveBeenCalled();
  });
});
