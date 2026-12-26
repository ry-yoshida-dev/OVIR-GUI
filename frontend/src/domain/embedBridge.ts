import type { ObjectDocument, OpenReply } from "@/api/types";
import { EditQueue } from "./editQueue";
import { errorMessage } from "./errorMessage";
import { arrayOf, isRecord, isString, nullable, optional } from "./guards";

export const EMBED_PROTOCOL_VERSION = 1;

export interface EmbedHandlers {
  readonly open: (paths: readonly string[], shownPath: string | null) => Promise<OpenReply>;
  readonly show: (path: string, frame: number | null) => Promise<void>;
  readonly close: (paths: readonly string[]) => Promise<void>;
  readonly results: (paths: readonly string[] | null) => Promise<ObjectDocument>;
}

/** What a request is answered with once it is done. */
type EmbedPayload = ObjectDocument | OpenReply | null;

export type EmbedRequest =
  | { readonly type: "ovir-gui:open"; readonly paths: readonly string[]; readonly show: string | null }
  | { readonly type: "ovir-gui:show"; readonly path: string; readonly frame: number | null }
  | { readonly type: "ovir-gui:close"; readonly paths: readonly string[] }
  | { readonly type: "ovir-gui:get-results"; readonly paths: readonly string[] | null };

export type EmbedNotice =
  | { readonly type: "ovir-gui:ready"; readonly version: number }
  | {
      readonly type: "ovir-gui:current-changed";
      readonly path: string | null;
      readonly frame: number | null;
    };

const isStrings = arrayOf(isString);

function isFrame(value: unknown): value is number {
  return typeof value === "number" && Number.isInteger(value) && value >= 0;
}

/** Fields a request may leave out or set to null. */
const isOptionalPath = optional(nullable(isString));
const isOptionalPaths = optional(nullable(isStrings));
const isOptionalFrame = optional(nullable(isFrame));

export function parseEmbedRequest(data: unknown): EmbedRequest | string {
  if (!isRecord(data) || typeof data.type !== "string")
    return "a request needs a string type";
  switch (data.type) {
    case "ovir-gui:open": {
      const { paths, show } = data;
      if (!isStrings(paths) || paths.length === 0)
        return "open needs paths: a non-empty list of server paths";
      if (!isOptionalPath(show)) return "show must be a path";
      return { type: data.type, paths, show: show ?? null };
    }
    case "ovir-gui:show": {
      const { path, frame } = data;
      if (!isString(path)) return "show needs a path";
      if (!isOptionalFrame(frame)) return "frame must be a non-negative integer";
      return { type: data.type, path, frame: frame ?? null };
    }
    case "ovir-gui:close": {
      const { paths } = data;
      if (!isStrings(paths)) return "close needs paths: a list of server paths";
      return { type: data.type, paths };
    }
    case "ovir-gui:get-results": {
      const { paths } = data;
      if (!isOptionalPaths(paths)) return "paths must be a list of server paths";
      return { type: data.type, paths: paths ?? null };
    }
    default:
      return `unknown request type ${data.type}`;
  }
}

export class EmbedBridge {
  private readonly parent: Window;
  private readonly origins: readonly string[];
  private readonly handlers: EmbedHandlers;
  private parentOrigin: string | null = null;
  /** Requests run in the order they were sent, so a picture shown right after opening it waits for the opening. */
  private readonly requests = new EditQueue();

  constructor(
    parent: Window,
    origins: readonly string[],
    handlers: EmbedHandlers,
  ) {
    this.parent = parent;
    this.origins = origins;
    this.handlers = handlers;
  }

  start(): void {
    window.addEventListener("message", this.onMessage);
    this.notify({ type: "ovir-gui:ready", version: EMBED_PROTOCOL_VERSION });
  }

  stop(): void {
    window.removeEventListener("message", this.onMessage);
  }

  notify(notice: EmbedNotice): void {
    const targets =
      this.parentOrigin === null ? this.origins : [this.parentOrigin];
    for (const origin of targets) {
      this.parent.postMessage(notice, origin);
    }
  }

  private readonly onMessage = (event: MessageEvent<unknown>): void => {
    if (event.source !== this.parent || !this.origins.includes(event.origin))
      return;
    this.parentOrigin = event.origin;
    const requestId =
      isRecord(event.data) && typeof event.data.request_id === "string"
        ? event.data.request_id
        : null;
    const request = parseEmbedRequest(event.data);
    if (typeof request === "string") {
      this.respond(event.origin, requestId, { ok: false, error: request });
      return;
    }
    this.requests
      .add(() => this.handle(request))
      .then((payload) =>
        this.respond(event.origin, requestId, { ok: true, payload }),
      )
      .catch((error: unknown) =>
        this.respond(event.origin, requestId, {
          ok: false,
          error: errorMessage(error),
        }),
      );
  };

  private async handle(request: EmbedRequest): Promise<EmbedPayload> {
    switch (request.type) {
      case "ovir-gui:open":
        return this.handlers.open(request.paths, request.show);
      case "ovir-gui:show":
        await this.handlers.show(request.path, request.frame);
        return null;
      case "ovir-gui:close":
        await this.handlers.close(request.paths);
        return null;
      case "ovir-gui:get-results":
        return this.handlers.results(request.paths);
      default: {
        const unexpected: never = request;
        throw new TypeError(`Unexpected embed request: ${JSON.stringify(unexpected)}`);
      }
    }
  }

  private respond(
    origin: string,
    requestId: string | null,
    outcome:
      | { ok: true; payload: EmbedPayload }
      | { ok: false; error: string },
  ): void {
    this.parent.postMessage(
      { type: "ovir-gui:response", request_id: requestId, ...outcome },
      origin,
    );
  }
}
