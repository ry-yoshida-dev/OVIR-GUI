import { type ReactNode, useId, useRef, useState } from "react";
import { api, attempt, errorMessage } from "@/api/client";
import type { ClassEntry, ClassSetState } from "@/api/types";
import { downloadFrom } from "@/behaviors/download";
import { useAsyncResource } from "@/behaviors/useAsyncResource";
import { Dialog } from "@/components/Dialog";
import { useDialogs } from "@/components/DialogHost";
import { isSameClassSetName } from "@/domain/classSetNames";
import { countedNoun } from "@/domain/statisticsFormat";
import { clamp } from "@/domain/numbers";
import { useClassSetLoader } from "./useClassSetLoader";

interface ClassSetDialogProps {
  readonly classSet: ClassSetState;
  /** Edited classes, whose drawings loading a set may delete. */
  readonly classes: readonly ClassEntry[];
  readonly version: number;
  readonly onReport: (message: string) => void;
  readonly onClose: () => void;
}

export function ClassSetDialog({ classSet, classes, version, onReport, onClose }: ClassSetDialogProps): ReactNode {
  const id = useId();
  const dialogs = useDialogs();
  const [search, setSearch] = useState("");
  const [selectedName, setSelectedName] = useState<string | null>(classSet.name || null);
  const [error, setError] = useState("");
  const fileInput = useRef<HTMLInputElement>(null);
  const loaded = useAsyncResource(String(version), api.classSets, {
    onLoaded: () => setError(""),
    onError: (caught) => setError(errorMessage(caught)),
  });
  const isLoading = loaded === null && error === "";
  const entries = loaded?.entries ?? [];
  const preview = useAsyncResource(
    selectedName === null ? null : JSON.stringify([selectedName, version]),
    () => api.classSetPreview(selectedName ?? ""),
    { isStaleShown: false, onLoaded: () => setError(""), onError: (caught) => setError(errorMessage(caught)) },
  );

  const needle = search.trim().toLowerCase();
  const shown = entries.filter(
    (entry) =>
      needle === "" ||
      entry.name.toLowerCase().includes(needle) ||
      entry.class_names.some((name) => name.toLowerCase().includes(needle)),
  );
  const selectedIndex = shown.findIndex((entry) => entry.name === selectedName);
  const selected = entries.find((entry) => entry.name === selectedName) ?? null;

  const classSetLoader = useClassSetLoader(classSet, classes, setError);

  const run = async (action: () => Promise<unknown>, message: string) => {
    const isDone = await attempt(action, setError);
    if (isDone) {
      setError("");
      onReport(message);
    }
    return isDone;
  };

  const load = async () => {
    if (selected === null) return;
    if (!(await classSetLoader.loadSet(selected.name))) return;
    onReport(`Loaded the class set '${selected.name}'.`);
    onClose();
  };

  const selectBeside = (step: number) => {
    const next = shown[clamp(selectedIndex + step, 0, shown.length - 1)];
    if (next !== undefined) setSelectedName(next.name);
  };

  const rename = async () => {
    if (selected === null) return;
    const name = await dialogs.prompt({ title: "Rename Class Set", label: "New name", initialValue: selected.name });
    if (name === null || name === selected.name) return;
    if (await run(() => api.renameClassSet(selected.name, name), `Renamed '${selected.name}' to '${name}'.`)) {
      setSelectedName(name);
    }
  };

  const importFile = async (file: File) => {
    const name = file.name.replace(/\.ovirset$/i, "").trim();
    const isExisting = entries.some((entry) => isSameClassSetName(entry.name, name));
    if (isExisting) {
      const isConfirmed = await dialogs.confirm({
        title: "Replace Class Set",
        message: `A class set named '${name}' exists. Replace it with ${file.name}?`,
        confirmLabel: "Replace",
        isDanger: true,
      });
      if (!isConfirmed) return;
    }
    if (await run(() => api.importClassSet(file), `Imported ${file.name}.`)) setSelectedName(name);
  };

  const remove = async () => {
    if (selected === null) return;
    const isConfirmed = await dialogs.confirm({
      title: "Delete Class Set",
      message: `Delete the class set '${selected.name}'? This cannot be undone.`,
      confirmLabel: "Delete",
      isDanger: true,
    });
    if (isConfirmed && (await run(() => api.deleteClassSet(selected.name), `Deleted '${selected.name}'.`))) {
      setSelectedName(null);
    }
  };

  return (
    <Dialog
      title="Class Sets"
      onClose={onClose}
      width={820}
      height={560}
      footer={
        <>
          <div className="left row">
            <button onClick={() => fileInput.current?.click()}>Import…</button>
            {selected !== null && (
              <button onClick={() => downloadFrom(api.classSetFileUrl(selected.name))}>Export…</button>
            )}
          </div>
          <button onClick={onClose}>Close</button>
          <button className="primary" disabled={selected === null || !selected.is_readable} onClick={() => void load()}>
            Load
          </button>
        </>
      }
    >
      {error !== "" && <div className="error-text">{error}</div>}
      <div className="split-view class-sets-split">
        <div className="class-sets-catalog">
          <input type="search" placeholder="Search sets and classes" value={search} onChange={(event) => setSearch(event.target.value)} />
          <div
            className="list"
            tabIndex={0}
            role="listbox"
            aria-label="Class sets"
            aria-activedescendant={selectedIndex < 0 ? undefined : `${id}-${selectedIndex}`}
            onKeyDown={(event) => {
              if (event.key === "ArrowDown" || event.key === "ArrowUp") {
                event.preventDefault();
                selectBeside(event.key === "ArrowDown" ? 1 : -1);
              }
              if (event.key === "Delete" || event.key === "Backspace") void remove();
              if (event.key === "F2") void rename();
              if (event.key === "Enter") {
                // Kept from also pressing the button focused in the confirmation this may open.
                event.preventDefault();
                void load();
              }
            }}
          >
            {shown.length === 0 && (
              <div className="list-item faint">{isLoading ? "Loading class sets…" : "No class sets."}</div>
            )}
            {shown.map((entry, index) => (
              <div
                key={entry.name}
                id={`${id}-${index}`}
                className={`list-item class-set-entry${entry.name === selectedName ? " selected" : ""}`}
                role="option"
                aria-selected={entry.name === selectedName}
                onClick={() => setSelectedName(entry.name)}
                onDoubleClick={() => void load()}
              >
                <div className="row">
                  <b className="grow">{entry.name}</b>
                  {entry.name === classSet.name && <span className="badge">current</span>}
                </div>
                <div className="small muted class-set-description">
                  {entry.is_readable ? entry.description : "Unreadable file"} · {new Date(entry.saved_at).toLocaleString()}
                </div>
              </div>
            ))}
          </div>
        </div>
        <div className="class-sets-preview">
          <div className="row">
            <b className="grow">{selected?.name ?? "Select a class set"}</b>
            <button disabled={selected === null} onClick={() => void rename()}>
              Rename
            </button>
            <button className="danger" disabled={selected === null} onClick={() => void remove()}>
              Delete
            </button>
          </div>
          <div className="list class-sets-preview-list">
            {preview?.classes.map((entry) => (
              <div key={entry.name} className="class-set-preview-class">
                <div className="row">
                  <span className="swatch" style={{ background: entry.color }} />
                  <b>{entry.name}</b>
                  <span className="muted small">{entry.phrases.join(", ")}</span>
                </div>
                {entry.references.length > 0 && (
                  <div className="row wrap class-set-preview-references">
                    {entry.references.map((reference) => (
                      <img
                        key={reference.digest}
                        className="thumb class-set-preview-thumb"
                        title={`${reference.name} · ${countedNoun(reference.boxes.length, "box", "boxes")}`}
                        src={api.classSetImageUrl(preview.name, reference.digest)}
                        alt={reference.name}
                      />
                    ))}
                  </div>
                )}
              </div>
            ))}
          </div>
        </div>
      </div>
      <input
        ref={fileInput}
        type="file"
        accept=".ovirset"
        hidden
        onChange={(event) => {
          const file = event.target.files?.[0];
          event.target.value = "";
          if (file !== undefined) void importFile(file);
        }}
      />
    </Dialog>
  );
}
