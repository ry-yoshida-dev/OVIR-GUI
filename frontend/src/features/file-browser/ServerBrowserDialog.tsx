import { type ReactElement, useState } from "react";
import { api, errorMessage } from "@/api/client";
import type { DirectoryListing } from "@/api/types";
import { hasSuffixIn } from "@/domain/droppedFiles";
import { toggledMembership } from "@/domain/sets";
import { useAccumulatedResource } from "@/behaviors/useAsyncResource";
import { useVisibleRows } from "@/behaviors/useVisibleRows";
import { onPressKeys } from "@/behaviors/pressKeys";
import { isConvertingText } from "@/behaviors/textConversion";
import { Dialog } from "@/components/Dialog";
import { commandKeyText } from "@/domain/shortcutText";
import "./FileBrowser.css";

export type BrowseMode = "media" | "images" | "directory";

interface ServerBrowserDialogProps {
  readonly mode: BrowseMode;
  readonly title: string;
  readonly isFolderChoosable?: boolean;
  /** Suffixes of the files chosen in media or images mode; a typed path ending in one is chosen as it is. */
  readonly acceptedSuffixes?: readonly string[];
  readonly onChoose: (paths: readonly string[]) => void;
  readonly onClose: () => void;
}

const NO_SUFFIXES: readonly string[] = [];
const LAST_DIRECTORY_KEY = "ovir-gui.last-directory";
const ROW_HEIGHT = 24;
const OVERSCAN = 10;

function joinPath(directory: string, name: string): string {
  const separator = directory.includes("\\") && !directory.includes("/") ? "\\" : "/";
  return directory.endsWith(separator) ? `${directory}${name}` : `${directory}${separator}${name}`;
}

interface FolderRequest {
  /** Null asks for the folder the server starts in. */
  readonly path: string | null;
  /** Whether the folder is chosen as soon as it turns out to exist, instead of only being listed. */
  readonly isChosen: boolean;
  readonly serial: number;
}

/** A listing with the request it answers. */
interface ListedFolder {
  readonly listing: DirectoryListing;
  readonly request: FolderRequest;
}

function rememberedDirectory(): string | null {
  try {
    return window.localStorage.getItem(LAST_DIRECTORY_KEY);
  } catch {
    return null;
  }
}

/**
 * Chooses files or a folder on the server, starting in the folder shown last.
 */
export function ServerBrowserDialog({
  mode,
  title,
  isFolderChoosable = true,
  acceptedSuffixes = NO_SUFFIXES,
  onChoose,
  onClose,
}: ServerBrowserDialogProps): ReactElement {
  const [pathText, setPathText] = useState("");
  const [error, setError] = useState("");
  const [selectedImages, setSelectedImages] = useState<ReadonlySet<string>>(new Set());

  const [list, setList] = useState<HTMLElement | null>(null);
  const [rows, setRows] = useState<HTMLElement | null>(null);

  const rememberListing = (listed: ListedFolder | null) => {
    if (listed === null || listed.request.serial !== request.serial) return;
    const next = listed.listing;
    if (request.isChosen) onChoose([next.path]);
    setPathText(next.path);
    setSelectedImages(new Set());
    setError("");
    try {
      window.localStorage.setItem(LAST_DIRECTORY_KEY, next.path);
    } catch {
      return;
    }
  };
  const [request, setRequest] = useState<FolderRequest>(() => ({ path: rememberedDirectory(), isChosen: false, serial: 0 }));
  const listed = useAccumulatedResource<ListedFolder, ListedFolder | null>(
    String(request.serial),
    async () => {
      const { path, serial } = request;
      if (path === null) return { listing: await api.files(), request };
      // The remembered folder may be gone, or its disk unmounted.
      const listing = await (serial === 0 ? api.files(path).catch(() => api.files()) : api.files(path));
      return { listing, request };
    },
    {
      // The answer to an earlier request is not the folder asked for last, whose own answer is still to come.
      accumulate: (loaded, previous) => (loaded.request.serial === request.serial ? loaded : previous),
      onLoaded: rememberListing,
      onError: (caught) => setError(errorMessage(caught)),
    },
  );
  const listing = listed?.listing ?? null;
  const load = (path: string | null, isChosen = false) => {
    // Shown at once, so that choosing the folder before it is listed does not choose the one listed still.
    if (path !== null) setPathText(path);
    setRequest(({ serial }) => ({ path, isChosen, serial: serial + 1 }));
  };

  const chooseTypedPath = () => {
    const typed = pathText.trim();
    if (typed === "") return;
    if (mode !== "directory" && hasSuffixIn(typed, acceptedSuffixes)) {
      onChoose([typed]);
      return;
    }
    load(typed);
  };

  /** Chooses the folder named in the field, which is not the one listed while a path is typed. */
  const chooseFolder = () => {
    const typed = pathText.trim();
    if (listing !== null && (typed === "" || typed === listing.path)) onChoose([listing.path]);
    else if (typed !== "") load(typed, true);
  };

  const selectedPaths = listing === null ? [] : [...selectedImages].map((name) => joinPath(listing.path, name));
  const isMultiple = mode !== "directory";
  const listedFiles = (listing?.files ?? []).filter((file) => mode === "media" || file.kind === "image");
  const directories = listing?.directories ?? [];
  const shownFiles = isMultiple ? listedFiles : [];
  const rowCount = directories.length + shownFiles.length;
  const { first, last } = useVisibleRows(list, rows, ROW_HEIGHT, rowCount, OVERSCAN);

  return (
    <Dialog
      title={title}
      onClose={onClose}
      width={640}
      footer={
        <>
          <span className="left hint">
            {isMultiple && listing !== null && `${listedFiles.length} ${mode === "media" ? "files" : "images"} in this folder`}
          </span>
          <button onClick={onClose}>Cancel</button>
          {isMultiple && (
            <button disabled={selectedPaths.length === 0} onClick={() => onChoose(selectedPaths)}>
              Open {selectedPaths.length || ""} Selected
            </button>
          )}
          {(mode === "directory" || (isMultiple && isFolderChoosable)) && (
            <button className="primary" disabled={listing === null && pathText.trim() === ""} onClick={chooseFolder}>
              {isMultiple ? "Open This Folder" : "Choose This Folder"}
            </button>
          )}
        </>
      }
    >
      <div className="file-browser">
        <div className="row">
          <button className="icon" disabled={listing?.parent == null} onClick={() => load(listing?.parent ?? null)} title="Parent folder" aria-label="Parent folder">
            ↑
          </button>
          <input
            type="text"
            className="grow mono"
            aria-label="Path on the server"
            value={pathText}
            onChange={(event) => setPathText(event.target.value)}
            onKeyDown={(event) => {
              if (event.key !== "Enter" || isConvertingText(event)) return;
              // Kept from also pressing the button that gets the focus once this dialog closes.
              event.preventDefault();
              chooseTypedPath();
            }}
            placeholder="Path on the server"
          />
          <button onClick={chooseTypedPath}>Go</button>
        </div>
        {listing !== null && listing.shortcuts.length > 0 && (
          <div className="row wrap small">
            {listing.shortcuts.map((shortcut) => (
              <button key={shortcut.name} className="ghost" onClick={() => load(shortcut.path)} title={shortcut.path}>
                {shortcut.name}
              </button>
            ))}
          </div>
        )}
        {error !== "" && <div className="error-text">{error}</div>}
        <div className="list" key={listing?.path ?? ""} ref={setList}>
          {listing === null && error === "" && <div className="list-item faint">Loading…</div>}
          {listing !== null && (
            <div ref={setRows} style={{ paddingTop: first * ROW_HEIGHT, paddingBottom: (rowCount - last) * ROW_HEIGHT }}>
              {directories.slice(first, last).map((name) => (
                <div
                  key={`d-${name}`}
                  className="list-item"
                  style={{ height: ROW_HEIGHT }}
                  role="button"
                  tabIndex={0}
                  onClick={(event) => {
                    // The second click of a double click lands on whatever the folder just opened shows there.
                    if (event.detail > 1) return;
                    load(joinPath(listing.path, name));
                  }}
                  onKeyDown={onPressKeys(() => load(joinPath(listing.path, name)))}
                >
                  <span aria-hidden="true">📁</span>
                  <span className="name">{name}</span>
                </div>
              ))}
              {shownFiles
                .slice(Math.max(0, first - directories.length), Math.max(0, last - directories.length))
                .map(({ name, kind }) => (
                  <div
                    key={`i-${name}`}
                    className={`list-item${selectedImages.has(name) ? " selected" : ""}`}
                    style={{ height: ROW_HEIGHT }}
                    role="button"
                    aria-pressed={selectedImages.has(name)}
                    tabIndex={0}
                    onKeyDown={onPressKeys(() => setSelectedImages((current) => toggledMembership(current, name)))}
                    onClick={(event) => {
                      if (event.detail > 1) return;
                      setSelectedImages((current) => {
                        const base: ReadonlySet<string> =
                          event.metaKey || event.ctrlKey || event.shiftKey ? current : new Set();
                        return toggledMembership(base, name);
                      });
                    }}
                    onDoubleClick={() => {
                      // Not selected by the first click when that one opened the folder.
                      if (selectedImages.has(name)) onChoose([joinPath(listing.path, name)]);
                    }}
                  >
                    <span aria-hidden="true">{kind === "video" ? "🎞" : "🖼"}</span>
                    <span className="name">{name}</span>
                  </div>
                ))}
            </div>
          )}
          {listing !== null && rowCount === 0 && <div className="list-item faint">Empty folder</div>}
        </div>
        {listing !== null && listing.unnameable_count > 0 && (
          <div className="hint">
            {listing.unnameable_count === 1 ? "1 entry is" : `${listing.unnameable_count} entries are`} left out, as the name is not valid UTF-8.
            Rename to open.
          </div>
        )}
        <div className="hint">
          {isMultiple
            ? `Browse the server's file system. Open a whole folder, or select ${mode === "media" ? "images and videos" : "images"} (${commandKeyText()}-click for several).`
            : "Choose the folder on the server that receives the files."}
        </div>
      </div>
    </Dialog>
  );
}
