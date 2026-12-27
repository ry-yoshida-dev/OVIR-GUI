import { type KeyboardEvent, type ReactNode, useEffect, useRef, useState } from "react";
import { api, attempt } from "@/api/client";
import type {
  ClassDrawing,
  ClassEntry,
  ClassSetState,
  DrawingKindEntry,
  DrawingKindValue,
  LabelModeState,
  LabelModeValue,
} from "@/api/types";
import { isSameClassSetName } from "@/domain/classSetNames";
import { SWATCH_FALLBACK_COLOR } from "@/domain/frameView";
import { toggledMembership } from "@/domain/sets";
import { ClassRow } from "@/features/classes/class-tree/ClassRow";
import { CollapsedClassRows } from "@/features/classes/class-tree/CollapsedClassRows";
import {
  type AddedRow,
  contentsTextOf,
  classRunsOf,
  drawingKeyOf,
  type Editing,
  followedRow,
  isSameRow,
  removalOf,
  rowStepsAway,
  SELECTED_ROW_ID,
  shownAddedRow,
  shownRowsOf,
  type TreeRow,
  typedClassNameOf,
  typedPhraseOf,
} from "@/features/classes/class-tree/classTreeModel";
import { DrawingRow } from "@/features/classes/class-tree/DrawingRow";
import { InlineInput } from "@/features/classes/class-tree/InlineInput";
import { PhraseRow } from "@/features/classes/class-tree/PhraseRow";
import { PromptKindTile } from "@/features/classes/class-tree/PromptKindTile";
import { ReferenceRow } from "@/features/classes/class-tree/ReferenceRow";
import { reportError, takeOrigin } from "@/behaviors/errorReports";
import { useDialogs } from "@/components/DialogHost";
import { SaveGlyph } from "@/components/glyphs/SaveGlyph";
import { TrashGlyph } from "@/components/glyphs/TrashGlyph";
import type { UnusedPromptKind } from "@/domain/unusedPrompt";
import { LabelModePicker } from "./LabelModePicker";
import { type MenuEntry, useMenu } from "@/components/Menu";
import { useClassSetLoader } from "./useClassSetLoader";
import { useClassTreeDrag } from "./useClassTreeDrag";
import "./Classes.css";

interface ClassEditorProps {
  readonly isUsed: boolean;
  readonly classes: readonly ClassEntry[];
  readonly classSet: ClassSetState;
  readonly isImagePromptSupported: boolean;
  readonly drawingKinds: readonly DrawingKindEntry[];
  readonly isPointSupported: boolean;
  readonly unusedReasonOf: (kind: UnusedPromptKind) => string;
  readonly labelMode: LabelModeState | null;
  readonly onLabelModeChange: (labelMode: LabelModeValue) => void;
  readonly onReport: (message: string) => void;
  readonly onAddImagePrompt: (classIndex: number) => void;
  readonly onStartDrawing: (kind: DrawingKindValue, className: string) => void;
  readonly onShowDrawing: (drawing: ClassDrawing, className: string) => void;
  readonly onOpenLibrary: () => void;
  readonly onEditAsText: () => void;
}

export function ClassEditor({
  isUsed,
  classes,
  classSet,
  isImagePromptSupported,
  drawingKinds,
  isPointSupported,
  unusedReasonOf,
  labelMode,
  onLabelModeChange,
  onReport,
  onAddImagePrompt,
  onStartDrawing,
  onShowDrawing,
  onOpenLibrary,
  onEditAsText,
}: ClassEditorProps): ReactNode {
  const dialogs = useDialogs();
  const menu = useMenu();
  const [expanded, setExpanded] = useState<ReadonlySet<string>>(new Set());
  const [selected, setSelected] = useState<TreeRow | null>(null);
  // Grows with every row the user selects or adds, which is then scrolled into view once.
  const [selectionSerial, setSelectionSerial] = useState(0);
  const revealedSerial = useRef(0);
  // A row just added, selected once the server shows it.
  const [addedRow, setAddedRow] = useState<AddedRow | null>(null);
  // The classes the selected row was last found in.
  const [followedClasses, setFollowedClasses] = useState(classes);
  const [editing, setEditing] = useState<Editing | null>(null);
  const fileInput = useRef<HTMLInputElement>(null);
  const [tree, setTree] = useState<HTMLDivElement | null>(null);

  if (classes !== followedClasses) {
    setFollowedClasses(classes);
    if (selected !== null) setSelected(followedRow(selected, followedClasses, classes));
  }
  const shownAdded = addedRow === null ? null : shownAddedRow(addedRow, classes);
  if (shownAdded !== null) {
    setSelected(shownAdded);
    setSelectionSerial((serial) => serial + 1);
    setAddedRow(null);
  }
  const select = (row: TreeRow | null) => {
    setSelected(row);
    setSelectionSerial((serial) => serial + 1);
    setAddedRow(null);
  };
  /** Position after the last class, counting one that was added and is not shown yet. */
  const endPosition = addedRow?.kind === "class" ? Math.max(classes.length, addedRow.classIndex + 1) : classes.length;

  const classSetLoader = useClassSetLoader(classSet, classes, reportError);

  const run = (action: () => Promise<unknown>, origin = takeOrigin()): Promise<boolean> => {
    return attempt(action, (message) => reportError(message, origin));
  };

  const expand = (name: string) => setExpanded((current) => new Set(current).add(name));

  const { dropTarget, clearDropTarget, onDragStart, onDragOver, onDrop } = useClassTreeDrag(classes, run, expand);

  const startNewRow = () => {
    const previous = addedRow ?? selected;
    if (previous === null) {
      setEditing({ kind: "new-class", position: endPosition });
      return;
    }
    const { classIndex } = previous;
    switch (previous.kind) {
      case "class":
        setEditing({ kind: "new-class", position: classIndex + 1 });
        break;
      case "phrase":
        setEditing({ kind: "new-phrase", classIndex, position: previous.phraseIndex + 1 });
        break;
      case "reference":
      case "drawing": {
        const entry = classes[classIndex];
        if (entry === undefined) return;
        expand(entry.name);
        setEditing({ kind: "new-phrase", classIndex, position: entry.phrases.length });
        break;
      }
      default: {
        const unknown: never = previous;
        throw new TypeError(`Unknown row: ${JSON.stringify(unknown)}`);
      }
    }
  };

  const removeDrawing = async (drawing: ClassDrawing): Promise<boolean> => {
    const picture = { path: drawing.path, frame: drawing.frame };
    return drawing.kind === "mark"
      ? run(() => api.removeMark(picture, drawing.object_id))
      : run(() => api.removeDrawings(picture, drawing.boxes.map((entry) => entry.exemplar_id), []));
  };

  /** Selects a row as a click does, which also shows the picture of a drawing. */
  const choose = (row: TreeRow) => {
    select(row);
    if (row.kind !== "drawing") return;
    const entry = classes[row.classIndex];
    const drawing = entry?.drawings.find((candidate) => drawingKeyOf(candidate) === row.drawingKey);
    if (entry !== undefined && drawing !== undefined) onShowDrawing(drawing, entry.name);
  };

  /**
   * Removes a row, letting go of it first: once it is gone the next row takes its place, which a Delete key held down
   * would remove as well.
   */
  const removeRow = async (row: TreeRow, remove: () => Promise<boolean>) => {
    select(null);
    if (!(await remove())) setSelected((current) => current ?? row);
    // The button that removed it is disabled now, so shortcuts such as undo would leave the classes.
    tree?.focus();
  };

  const removeSelection = async () => {
    if (selected === null) return;
    if (selected.kind === "drawing") {
      const key = selected.drawingKey;
      const drawing = classes[selected.classIndex]?.drawings.find((entry) => drawingKeyOf(entry) === key);
      if (drawing !== undefined) await removeRow(selected, () => removeDrawing(drawing));
      return;
    }
    const body = removalOf(selected, classes);
    if (body === null) return;
    const origin = takeOrigin();
    const entry = selected.kind === "class" ? classes[selected.classIndex] : undefined;
    const contents = entry === undefined ? null : contentsTextOf(entry);
    if (entry !== undefined && contents !== null) {
      const isConfirmed = await dialogs.confirm({
        title: "Remove Class",
        message: `Remove the class '${entry.name}' with its ${contents}?`,
        confirmLabel: "Remove",
        isDanger: true,
      });
      if (!isConfirmed) return;
    }
    await removeRow(selected, () => run(() => api.removeClassRows(body), origin));
  };

  const commitEditing = async (value: string): Promise<boolean> => {
    if (editing === null) return true;
    let isDone = false;
    switch (editing.kind) {
      case "rename-class":
        isDone = await run(() => api.renameClass(editing.classIndex, value));
        break;
      case "rename-phrase":
        isDone = await run(() => api.renamePhrase(editing.classIndex, editing.phraseIndex, value));
        break;
      case "new-class": {
        isDone = await run(() => api.addClassRow(value, null, editing.position));
        if (isDone) {
          const name = typedClassNameOf(value);
          if (value.includes(":")) expand(name);
          setAddedRow({ kind: "class", classIndex: editing.position, name });
        }
        break;
      }
      case "new-phrase": {
        isDone = await run(() => api.addClassRow(value, editing.classIndex, editing.position));
        const entry = classes[editing.classIndex];
        if (isDone && entry !== undefined) {
          expand(entry.name);
          setAddedRow({
            kind: "phrase",
            classIndex: editing.classIndex,
            phraseIndex: editing.position,
            className: entry.name,
            phrase: typedPhraseOf(value),
          });
        }
        break;
      }
      default: {
        const unknown: never = editing;
        throw new TypeError(`Unknown edit: ${JSON.stringify(unknown)}`);
      }
    }
    if (isDone) {
      setEditing(null);
      tree?.focus();
    }
    return isDone;
  };

  const onTreeKeyDown = (event: KeyboardEvent<HTMLDivElement>) => {
    // Keys pressed on the buttons inside the tree are theirs.
    if (editing !== null || event.target !== event.currentTarget) return;
    const entry = selected === null ? undefined : classes[selected.classIndex];
    switch (event.key) {
      case "Delete":
      case "Backspace":
        void removeSelection();
        break;
      case "F2":
        if (selected?.kind === "class") setEditing({ kind: "rename-class", classIndex: selected.classIndex });
        if (selected?.kind === "phrase")
          setEditing({ kind: "rename-phrase", classIndex: selected.classIndex, phraseIndex: selected.phraseIndex });
        break;
      case "Enter":
        startNewRow();
        break;
      case "ArrowUp":
      case "ArrowDown": {
        const row = rowStepsAway(shownRowsOf(classes, expanded), selected, event.key === "ArrowDown" ? 1 : -1);
        if (row !== null) choose(row);
        break;
      }
      case "ArrowRight":
        if (entry !== undefined) expand(entry.name);
        break;
      case "ArrowLeft":
        if (selected === null || entry === undefined) break;
        if (selected.kind === "class")
          setExpanded((current) => new Set([...current].filter((name) => name !== entry.name)));
        else select({ kind: "class", classIndex: selected.classIndex });
        break;
      default:
        return;
    }
    event.preventDefault();
  };

  useEffect(() => {
    // Runs after those of the collapsed rows, which reveal a row that is not drawn yet.
    if (revealedSerial.current === selectionSerial) return;
    revealedSerial.current = selectionSerial;
    document.getElementById(SELECTED_ROW_ID)?.scrollIntoView({ block: "nearest" });
  }, [selectionSerial]);

  const chooseClassSet = async (name: string) => {
    if (name === "" || (name === classSet.name && !classSet.is_edited)) return;
    if (await classSetLoader.loadSet(name)) onReport(`Loaded the class set '${name}'.`);
  };

  const saveClassSet = async () => {
    const name = await dialogs.prompt({
      title: "Save Class Set",
      label: "Set name",
      initialValue: classSet.name,
      confirmLabel: "Save",
      hint: `Saved with the prompts and reference images in ${classSet.directory}.`,
    });
    if (name === null) return;
    const isReplacing =
      classSet.names.some((saved) => isSameClassSetName(saved, name)) && !isSameClassSetName(name, classSet.name);
    if (isReplacing) {
      const isConfirmed = await dialogs.confirm({
        title: "Replace Class Set",
        message: `A class set named '${name}' exists. Replace it?`,
        confirmLabel: "Replace",
        isDanger: true,
      });
      if (!isConfirmed) return;
    }
    if (await run(() => api.saveClassSet(name))) onReport(`Saved the class set '${name}'.`);
  };

  const clearAll = async () => {
    const isConfirmed = await dialogs.confirm({
      title: "Clear All Classes",
      message: classes.length === 1
          ? "Remove the class with its prompts and reference images?"
          : `Remove all ${classes.length} classes with their prompts and reference images?`,
      confirmLabel: "Clear",
      isDanger: true,
    });
    if (isConfirmed) await run(api.clearClasses);
  };

  const kindEntryOf = (kind: DrawingKindValue) => drawingKinds.find((candidate) => candidate.value === kind);
  const markKind = kindEntryOf("mark");
  const exemplarKind = kindEntryOf("exemplar");
  const isDrawingUsed = (drawing: ClassDrawing): boolean =>
    drawing.kind === "exemplar"
      ? exemplarKind?.is_used === true
      : markKind?.is_used === true && (isPointSupported || drawing.box !== null);

  const drawingEntries = (entry: ClassEntry, classIndex: number): MenuEntry[] => {
    const start = (kind: DrawingKindValue) => () => {
      expand(entry.name);
      select({ kind: "class", classIndex });
      onStartDrawing(kind, entry.name);
    };
    const entries: MenuEntry[] = [];
    if (markKind !== undefined) {
      const markReason = markKind.is_used ? "" : ` (${unusedReasonOf("mark")})`;
      const pointReason = !markKind.is_used
        ? markReason
        : isPointSupported
          ? ""
          : " (this model takes boxes only)";
      entries.push(
        {
          label: `Point Prompt${pointReason}`,
          icon: <PromptKindTile kind="point" />,
          isDisabled: pointReason !== "",
          onSelect: start("mark"),
        },
        {
          label: `Box Prompt${markReason}`,
          icon: <PromptKindTile kind="box" />,
          isDisabled: !markKind.is_used,
          onSelect: start("mark"),
        },
      );
    }
    if (exemplarKind !== undefined) {
      entries.push({
        label: exemplarKind.is_used ? "Exemplar Prompt" : `Exemplar Prompt (${unusedReasonOf("exemplar")})`,
        icon: <PromptKindTile kind="exemplar" />,
        isDisabled: !exemplarKind.is_used,
        onSelect: start("exemplar"),
      });
    }
    return entries;
  };

  const promptEntries = (entry: ClassEntry, classIndex: number): MenuEntry[] => [
    {
      label: "Text Prompt",
      icon: <PromptKindTile kind="text" />,
      onSelect: () => {
        expand(entry.name);
        select({ kind: "class", classIndex });
        setEditing({ kind: "new-phrase", classIndex, position: entry.phrases.length });
      },
    },
    {
      label: isImagePromptSupported ? "Image Prompt…" : `Image Prompt… (${unusedReasonOf("visual")})`,
      icon: <PromptKindTile kind="image" />,
      isDisabled: !isImagePromptSupported,
      onSelect: () => {
        select({ kind: "class", classIndex });
        onAddImagePrompt(classIndex);
      },
    },
    ...drawingEntries(entry, classIndex),
  ];

  const renderEditing = (placeholder: string, initialValue = "") => (
    <InlineInput
      initialValue={initialValue}
      placeholder={placeholder}
      onCommit={commitEditing}
      onCancel={() => {
        setEditing(null);
        tree?.focus();
      }}
    />
  );

  // Positions after the last class, which a class just added and not shown yet gives, count as the end.
  const isAddingClassAt = (position: number) =>
    editing?.kind === "new-class" && Math.min(editing.position, classes.length) === position;
  /**
   * Row typing a new class. Its key is the same wherever it is drawn among the classes, so what is being typed stays when
   * the classes around it change, as when the one added just before shows.
   */
  const newClassRow = (position: number) =>
    isAddingClassAt(position) ? (
      <div key="new-class" className="tree-row">
        <span className="toggle" />
        <span className="swatch" style={{ background: SWATCH_FALLBACK_COLOR }} />
        {renderEditing("class or class: prompt, prompt")}
      </div>
    ) : null;

  const renderClassRow = (entry: ClassEntry, classIndex: number) => (
    <ClassRow
      key={`${classIndex}:${entry.name}`}
      entry={entry}
      classIndex={classIndex}
      place={{ index: classIndex, count: classes.length }}
      isExpanded={expanded.has(entry.name)}
      isSelected={isSameRow(selected, { kind: "class", classIndex })}
      isDropInto={dropTarget?.kind === "into-class" && dropTarget.classIndex === classIndex}
      isDropBefore={dropTarget?.kind === "before-class" && dropTarget.classIndex === classIndex}
      isDisabled={entry.phrases.length === 0 && entry.references.length > 0 && !isImagePromptSupported}
      renameInput={
        editing?.kind === "rename-class" && editing.classIndex === classIndex
          ? renderEditing("class name", entry.name)
          : null
      }
      onSelect={() => select({ kind: "class", classIndex })}
      onRename={() => setEditing({ kind: "rename-class", classIndex })}
      onToggleExpanded={() => setExpanded((current) => toggledMembership(current, entry.name))}
      onDragOver={onDragOver}
    />
  );

  /** Whether a class is drawn with rows of any height around it, rather than as one row among many. */
  const isDrawnWhole = (classIndex: number): boolean =>
    expanded.has(classes[classIndex]?.name ?? "") ||
    isAddingClassAt(classIndex) ||
    (editing !== null && editing.kind !== "new-class" && editing.classIndex === classIndex);

  return (
    <>
      <div className="row">
        <select
          className="grow"
          value={classSet.names.includes(classSet.name) ? classSet.name : ""}
          disabled={classSet.names.length === 0}
          title={
            classSet.names.length === 0
              ? "Save the classes to load them here later and pick up where you left off."
              : `Class sets saved in ${classSet.directory}; choose one to load it and resume.`
          }
          onChange={(event) => void chooseClassSet(event.target.value)}
        >
          <option value="" disabled>
            {classSet.names.length === 0 ? "Save to reuse later" : "Load a saved set…"}
          </option>
          {classSet.names.map((name) => (
            <option key={name} value={name}>
              {name}
            </option>
          ))}
        </select>
        {classSet.name !== "" && classSet.is_edited && <span className="badge warning">Edited</span>}
        <button
          className="ghost icon"
          onClick={() => void saveClassSet()}
          disabled={classes.length === 0}
          title="Save the classes as a class set…"
          aria-label="Save class set"
        >
          <SaveGlyph />
        </button>
        <button className="ghost icon" onClick={() => void removeSelection()} disabled={selected === null} title="Remove (Delete)" aria-label="Remove the selected row">
          <TrashGlyph />
        </button>
        <button
          className="ghost icon"
          title="More"
          aria-label="More class actions"
          aria-haspopup="menu"
          onClick={(event) =>
            menu.openBelow(event.currentTarget, [
              { label: "Class Sets…", onSelect: onOpenLibrary },
              { label: "Edit as Text…", onSelect: onEditAsText },
              { label: "Open File…", onSelect: () => fileInput.current?.click() },
              { isSeparator: true, label: "" },
              { label: "Clear All…", onSelect: () => void clearAll(), isDisabled: classes.length === 0 },
            ])
          }
        >
          ⋯
        </button>
      </div>
      {labelMode !== null && (
        <div className="row label-mode-row">
          <span className="muted small">Label type</span>
          <LabelModePicker labelMode={labelMode} onChange={onLabelModeChange} />
        </div>
      )}
      <div
        ref={setTree}
        className={`list class-tree${isUsed ? "" : " is-unused"}`}
        tabIndex={0}
        role="tree"
        aria-label="Classes"
        aria-activedescendant={selected === null ? undefined : SELECTED_ROW_ID}
        onKeyDown={onTreeKeyDown}
        onDragLeave={(event) => {
          if (!(event.relatedTarget instanceof Node) || !event.currentTarget.contains(event.relatedTarget)) clearDropTarget();
        }}
        onDrop={(event) => void onDrop(event)}
      >
        {classRunsOf(classes.length, isDrawnWhole).flatMap(({ first, count, isWhole }) => {
          const entry = classes[first];
          const classIndex = first;
          if (entry === undefined) return [];
          if (!isWhole)
            return (
              <CollapsedClassRows
                key={`collapsed-${first}`}
                scroller={tree}
                classes={classes}
                first={first}
                count={count}
                selectedIndex={selected?.kind === "class" ? selected.classIndex : null}
                selectionSerial={selectionSerial}
                revealedSerial={revealedSerial}
                renderRow={renderClassRow}
              />
            );
          const isExpanded = expanded.has(entry.name);
          const promptCount = entry.phrases.length + entry.references.length + entry.drawings.length;
          const isAddingPhraseAtEnd =
            editing?.kind === "new-phrase" &&
            editing.classIndex === classIndex &&
            editing.position >= entry.phrases.length;
          return [
            newClassRow(classIndex),
            <div key={`${classIndex}:${entry.name}`}>
              {renderClassRow(entry, classIndex)}
              {isExpanded &&
                entry.phrases.map((phrase, phraseIndex) => (
                  <div key={`p-${phraseIndex}`}>
                    {editing?.kind === "new-phrase" &&
                      editing.classIndex === classIndex &&
                      editing.position === phraseIndex && (
                        <div className="tree-row child">{renderEditing("prompt, prompt")}</div>
                      )}
                    <PhraseRow
                      phrase={phrase}
                      place={{ index: phraseIndex, count: promptCount }}
                      isSelected={isSameRow(selected, { kind: "phrase", classIndex, phraseIndex })}
                      isDropBefore={
                        dropTarget?.kind === "before-phrase" &&
                        dropTarget.classIndex === classIndex &&
                        dropTarget.phraseIndex === phraseIndex
                      }
                      isDraggable={editing === null}
                      renameInput={
                        editing?.kind === "rename-phrase" &&
                        editing.classIndex === classIndex &&
                        editing.phraseIndex === phraseIndex
                          ? renderEditing("prompt", phrase)
                          : null
                      }
                      onSelect={() => select({ kind: "phrase", classIndex, phraseIndex })}
                      onRename={() => setEditing({ kind: "rename-phrase", classIndex, phraseIndex })}
                      onDragStart={(event) => onDragStart(event, { kind: "phrase", classIndex, phraseIndex })}
                      onDragEnd={() => clearDropTarget()}
                      onDragOver={(event) => onDragOver(event, { kind: "before-phrase", classIndex, phraseIndex })}
                    />
                  </div>
                ))}
              {isAddingPhraseAtEnd && <div className="tree-row child">{renderEditing("prompt, prompt")}</div>}
              {isExpanded &&
                entry.references.map((reference, index) => (
                  <ReferenceRow
                    key={`r-${reference.digest}-${reference.name}`}
                    reference={reference}
                    place={{ index: entry.phrases.length + index, count: promptCount }}
                    isSelected={isSameRow(selected, {
                      kind: "reference",
                      classIndex,
                      name: reference.name,
                      digest: reference.digest,
                    })}
                    isImagePromptSupported={isImagePromptSupported}
                    onSelect={() =>
                      select({ kind: "reference", classIndex, name: reference.name, digest: reference.digest })
                    }
                    onDragStart={(event) =>
                      onDragStart(event, {
                        kind: "reference",
                        classIndex,
                        name: reference.name,
                        digest: reference.digest,
                      })
                    }
                    onDragEnd={() => clearDropTarget()}
                    onDragOver={(event) => onDragOver(event, { kind: "into-class", classIndex })}
                  />
                ))}
              {isExpanded &&
                entry.drawings.map((drawing, index) => {
                  const drawingKey = drawingKeyOf(drawing);
                  return (
                    <DrawingRow
                      key={drawingKey}
                      drawing={drawing}
                      place={{ index: entry.phrases.length + entry.references.length + index, count: promptCount }}
                      color={entry.color}
                      isSelected={isSameRow(selected, { kind: "drawing", classIndex, drawingKey })}
                      isUsed={isDrawingUsed(drawing)}
                      onSelect={() => choose({ kind: "drawing", classIndex, drawingKey })}
                    />
                  );
                })}
              {isExpanded && !isAddingPhraseAtEnd && (
                <div className="tree-row child tree-add-prompt">
                  <button
                    className="ghost"
                    onClick={(event) => menu.openBelow(event.currentTarget, promptEntries(entry, classIndex))}
                    title={`Add a prompt to ${entry.name}`}
                  >
                    + Add Prompt
                  </button>
                </div>
              )}
            </div>,
          ];
        }).concat(newClassRow(classes.length))}
        {!isAddingClassAt(classes.length) && (
          <button
            className="ghost tree-add-class"
            onClick={() => {
              setEditing({ kind: "new-class", position: endPosition });
              select(null);
            }}
            title="Add a class; write 'class: prompt, prompt' to give it several prompts"
          >
            + Add Class
          </button>
        )}
        <div
          className={`tree-drop-end${dropTarget?.kind === "end" ? " drop-before" : ""}`}
          onDragOver={(event) => onDragOver(event, { kind: "end" })}
          onClick={() => select(null)}
          onDoubleClick={() => setEditing({ kind: "new-class", position: endPosition })}
          title="Double-click to add a class"
        />
      </div>
      <input
        ref={fileInput}
        type="file"
        accept=".ovirset,.txt,.names"
        hidden
        onChange={(event) => {
          const file = event.target.files?.[0];
          event.target.value = "";
          if (file !== undefined) void classSetLoader.loadFile(file);
        }}
      />
      {menu.element}
    </>
  );
}
