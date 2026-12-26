import { type MouseEvent, type ReactNode, useRef, useState } from "react";
import { api, errorMessage } from "@/api/client";
import type { Box, ClassEntry, ReferenceDraft } from "@/api/types";
import { droppedFilesOf, hasFiles, pickedFilesOf, unreadableNoteOf } from "@/domain/droppedFiles";
import { BoxShape } from "@/features/canvas/BoxShape";
import { Dialog } from "@/components/Dialog";
import { type UnsavedWork, useDiscardConfirmation } from "@/components/useDiscardConfirmation";
import { countedNoun } from "@/domain/statisticsFormat";
import { ServerBrowserDialog } from "@/features/file-browser/ServerBrowserDialog";
import { ZoomableImage } from "@/features/canvas/ZoomableImage";

interface ReferenceDialogProps {
  readonly classIndex: number;
  readonly classEntry: ClassEntry;
  readonly hasShownPicture: boolean;
  /** Suffixes of the images the server reads, lower-case with their dot. */
  readonly imageSuffixes: readonly string[];
  readonly onClose: () => void;
}

type DraftLoader = () => Promise<ReferenceDraft>;

/** The image being boxed and the next one; the server keeps only a few, so the others are sent when their turn nears. */
const HELD_DRAFT_COUNT = 2;

/** What closing would lose: the boxes drawn on the image and those waiting; null when there is neither. */
function unsavedWorkOf(current: ReferenceDraft | null, boxCount: number, remainingCount: number): UnsavedWork | null {
  if (current !== null && boxCount > 0) {
    const waiting =
      remainingCount === 0
        ? ""
        : `, and ${countedNoun(remainingCount, "more image")} ${remainingCount === 1 ? "is" : "are"} waiting`;
    const boxes = `${countedNoun(boxCount, "box", "boxes")} on '${current.name}'`;
    const isSingle = boxCount === 1 && remainingCount === 0;
    return {
      title: "Discard Boxes",
      message: `${boxes} ${boxCount === 1 ? "is" : "are"} not added yet${waiting}. Discard ${isSingle ? "it" : "them"}?`,
    };
  }
  if (remainingCount === 0) return null;
  const imageCount = remainingCount + (current === null ? 0 : 1);
  return {
    title: "Discard Images",
    message:
      imageCount === 1
        ? "1 image is not added yet. Discard it?"
        : `${countedNoun(imageCount, "image")} are not added yet. Discard them?`,
  };
}

export function ReferenceDialog({ classIndex, classEntry, hasShownPicture, imageSuffixes, onClose }: ReferenceDialogProps): ReactNode {
  const [queue, setQueue] = useState<ReferenceDraft[]>([]);
  const [boxes, setBoxes] = useState<Box[]>([]);
  const [selectedBox, setSelectedBox] = useState<number | null>(null);
  const [isLoading, setIsLoading] = useState(false);
  const [isAdding, setIsAdding] = useState(false);
  const [isBrowsing, setIsBrowsing] = useState(false);
  const [isDragOver, setIsDragOver] = useState(false);
  const [addedCount, setAddedCount] = useState(0);
  const [error, setError] = useState("");
  const fileInput = useRef<HTMLInputElement>(null);
  const isAddingNow = useRef(false);
  const waitingLoaders = useRef<DraftLoader[]>([]);
  const [waitingCount, setWaitingCount] = useState(0);
  const heldCount = useRef(0);
  const isLoadingNow = useRef(false);
  const current = queue[0] ?? null;
  const remainingCount = Math.max(0, queue.length - 1) + waitingCount;

  const closeAsking = useDiscardConfirmation(unsavedWorkOf(current, boxes.length, remainingCount), onClose);

  const loadNext = async () => {
    if (isLoadingNow.current) return;
    isLoadingNow.current = true;
    setIsLoading(true);
    while (heldCount.current < HELD_DRAFT_COUNT) {
      const load = waitingLoaders.current.shift();
      if (load === undefined) break;
      try {
        const draft = await load();
        heldCount.current += 1;
        setQueue((existing) => [...existing, draft]);
      } catch (caught) {
        setError(errorMessage(caught));
      }
      setWaitingCount(waitingLoaders.current.length);
    }
    setIsLoading(false);
    isLoadingNow.current = false;
  };

  const enqueue = async (loaders: readonly DraftLoader[]) => {
    setError("");
    waitingLoaders.current.push(...loaders);
    setWaitingCount(waitingLoaders.current.length);
    await loadNext();
  };

  const openDropped = async (transfer: DataTransfer) => {
    const selection = await droppedFilesOf(transfer, imageSuffixes);
    await enqueue(selection.files.map((entry) => () => api.uploadReference(entry.file)));
    const note = unreadableNoteOf(selection);
    if (note !== null) setError(note);
  };

  const advance = () => {
    setQueue((existing) => existing.slice(1));
    setBoxes([]);
    setSelectedBox(null);
    heldCount.current -= 1;
    void loadNext();
  };

  const submit = async (event: MouseEvent, submitted: Box[]) => {
    // The second click of a double click would add the image again, or the next one waiting.
    if (current === null || isAddingNow.current || event.detail > 1) return;
    isAddingNow.current = true;
    setIsAdding(true);
    try {
      await api.addReference(current.draft_id, classIndex, submitted);
      setAddedCount((count) => count + 1);
      setError("");
      advance();
    } catch (caught) {
      setError(errorMessage(caught));
    } finally {
      isAddingNow.current = false;
      setIsAdding(false);
    }
  };

  return (
    <>
      <Dialog
        title={
          <span>
            Image Prompts of <span className="swatch reference-title-swatch" style={{ background: classEntry.color }} />{" "}
            {classEntry.name}
          </span>
        }
        onClose={closeAsking}
        width={current === null ? 560 : "min(1100px, 94vw)"}
        height={current === null ? undefined : "min(820px, 92vh)"}
        footer={
          current === null ? (
            <>
              <span className="left hint">{addedCount > 0 ? `${countedNoun(addedCount, "image")} added.` : ""}</span>
              <button onClick={onClose}>{addedCount > 0 ? "Done" : "Cancel"}</button>
            </>
          ) : (
            <>
              <span className="left hint">
                {remainingCount > 0 ? `${countedNoun(remainingCount, "more image")} waiting · ` : ""}Drag to draw boxes around the
                examples; Shift-drag or wheel to move and zoom.
              </span>
              <button disabled={isAdding} onClick={advance}>
                Skip
              </button>
              <button disabled={isAdding} onClick={(event) => void submit(event, [])}>
                Use Whole Image
              </button>
              <button
                className="primary"
                disabled={isAdding || boxes.length === 0}
                onClick={(event) => void submit(event, boxes)}
              >
                Add {boxes.length} Box{boxes.length === 1 ? "" : "es"}
              </button>
            </>
          )
        }
      >
        {error !== "" && <div className="error-text">{error}</div>}
        {current === null ? (
          <div
            className={isDragOver ? "drop-zone reference-drop-zone is-drag-over" : "drop-zone reference-drop-zone"}
            onDragEnter={(event) => {
              if (!hasFiles(event.dataTransfer)) return;
              event.preventDefault();
              event.stopPropagation();
              setIsDragOver(true);
            }}
            onDragOver={(event) => {
              if (!hasFiles(event.dataTransfer)) return;
              event.preventDefault();
              event.stopPropagation();
              event.dataTransfer.dropEffect = "copy";
            }}
            onDragLeave={() => setIsDragOver(false)}
            onDrop={(event) => {
              event.preventDefault();
              event.stopPropagation();
              setIsDragOver(false);
              void openDropped(event.dataTransfer);
            }}
          >
            <div className="reference-drop-title">{isLoading ? "Opening images…" : "Drop example images of this class here"}</div>
            <div className="hint">
              Each image becomes one image prompt of the class. Box the examples on it, or use the whole image.
            </div>
            <div className="row">
              <button onClick={() => fileInput.current?.click()}>Choose Files…</button>
              <button onClick={() => setIsBrowsing(true)}>From Server…</button>
              <button
                disabled={!hasShownPicture}
                title="Box examples on the shown image or video frame"
                onClick={() => void enqueue([() => api.currentReference()])}
              >
                Use Shown Picture
              </button>
            </div>
          </div>
        ) : (
          <div className="reference-stage">
            <ZoomableImage
              src={api.draftImageUrl(current.draft_id)}
              width={current.width}
              height={current.height}
              isDrawing
              drawColor={classEntry.color}
              onDrawn={(box) => {
                setBoxes((existing) => [...existing, box]);
                setSelectedBox(null);
              }}
              onBackgroundClick={() => setSelectedBox(null)}
              onKeyDown={(event) => {
                if ((event.key === "Delete" || event.key === "Backspace") && selectedBox !== null) {
                  setBoxes((existing) => existing.filter((_, index) => index !== selectedBox));
                  setSelectedBox(null);
                }
                if (event.key === "z" && (event.metaKey || event.ctrlKey)) setBoxes((existing) => existing.slice(0, -1));
              }}
              hud={<span> · {current.name} · click a box and press Delete to remove it</span>}
            >
              {(scale) =>
                boxes.map((box, index) => (
                  <BoxShape
                    key={index}
                    box={box}
                    color={classEntry.color}
                    scale={scale}
                    lineWidth={2}
                    isFilled
                    isHighlighted={index === selectedBox}
                    label={`${classEntry.name} ${index + 1}`}
                    onClick={() => setSelectedBox(index)}
                  />
                ))
              }
            </ZoomableImage>
          </div>
        )}
        <input
          ref={fileInput}
          type="file"
          accept={imageSuffixes.join(",")}
          multiple
          hidden
          onChange={(event) => {
            const files = pickedFilesOf(event.target.files, imageSuffixes);
            event.target.value = "";
            void enqueue(files.map((entry) => () => api.uploadReference(entry.file)));
          }}
        />
      </Dialog>
      {isBrowsing && (
        <ServerBrowserDialog
          mode="images"
          title="Open Example Images"
          isFolderChoosable={false}
          acceptedSuffixes={imageSuffixes}
          onChoose={(paths) => {
            setIsBrowsing(false);
            void enqueue(paths.map((path) => () => api.openReference(path)));
          }}
          onClose={() => setIsBrowsing(false)}
        />
      )}
    </>
  );
}
