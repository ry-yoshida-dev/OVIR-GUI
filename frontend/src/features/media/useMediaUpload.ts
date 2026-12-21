import {
  type ChangeEvent,
  useCallback,
  useEffect,
  useRef,
  useState,
} from "react";
import { api, errorMessage } from "@/api/client";
import { reportError, takeOrigin } from "@/behaviors/errorReports";
import { isAnyDialogOpen } from "@/components/Dialog";
import {
  type DroppedFile,
  hasFiles,
  droppedFilesOf,
  pickedFilesOf,
  unreadableNoteOf,
} from "@/domain/droppedFiles";

export interface UploadProgress {
  readonly done: number;
  readonly total: number;
}

export interface MediaUpload {
  readonly progress: UploadProgress | null;
  readonly isDragOver: boolean;
  /** Attaches the hidden picker of files, shown by `chooseFiles`. */
  readonly attachFileInput: (element: HTMLInputElement | null) => void;
  /** Attaches the hidden picker of a folder, shown by `chooseFolder`. */
  readonly attachFolderInput: (element: HTMLInputElement | null) => void;
  /** File types the file picker offers, as its `accept` attribute. */
  readonly acceptedTypes: string;
  /** Uploads the media chosen in a picker and empties it for the next choice. */
  readonly uploadChosen: (event: ChangeEvent<HTMLInputElement>) => void;
  readonly chooseFiles: () => void;
  readonly chooseFolder: () => void;
}

const UPLOAD_CHUNK_FILE_COUNT = 8;
const UPLOAD_CHUNK_BYTE_LIMIT = 256 * 1024 * 1024;

function nextChunk(files: readonly DroppedFile[], start: number): DroppedFile[] {
  const chunk: DroppedFile[] = [];
  let size = 0;
  while (
    start + chunk.length < files.length &&
    chunk.length < UPLOAD_CHUNK_FILE_COUNT
  ) {
    const next = files[start + chunk.length];
    if (
      next === undefined ||
      (chunk.length > 0 && size + next.file.size > UPLOAD_CHUNK_BYTE_LIMIT)
    )
      break;
    chunk.push(next);
    size += next.file.size;
  }
  return chunk;
}

/**
 * Uploads media chosen in the hidden file pickers (drawn by MediaFilePickers), or dropped anywhere on the window while no dialog is
 * open, in chunks.
 */
export function useMediaUpload(
  report: (text: string) => void,
  acceptedSuffixes: readonly string[],
): MediaUpload {
  const [progress, setProgress] = useState<UploadProgress | null>(null);
  const [isDragOver, setIsDragOver] = useState(false);
  const dragDepth = useRef(0);
  const fileInput = useRef<HTMLInputElement>(null);
  const folderInput = useRef<HTMLInputElement>(null);

  // Uploads started while others are sent wait for them, and the progress counts the files of all of them.
  const uploadQueue = useRef<Promise<void>>(Promise.resolve());
  const queuedCounts = useRef<UploadProgress>({ done: 0, total: 0 });
  const uploadFiles = useCallback(async (files: readonly DroppedFile[]) => {
    const origin = takeOrigin();
    if (files.length === 0) {
      reportError("No images or videos found.", origin);
      return;
    }
    queuedCounts.current = { ...queuedCounts.current, total: queuedCounts.current.total + files.length };
    setProgress(queuedCounts.current);
    const send = async () => {
      let start = 0;
      try {
        while (start < files.length) {
          const chunk = nextChunk(files, start);
          await api.upload(chunk, start === 0);
          start += chunk.length;
          queuedCounts.current = { ...queuedCounts.current, done: queuedCounts.current.done + chunk.length };
          setProgress(queuedCounts.current);
        }
      } catch (error) {
        reportError(`Upload failed: ${errorMessage(error)}`, origin);
        queuedCounts.current = { ...queuedCounts.current, done: queuedCounts.current.done + files.length - start };
      }
      if (queuedCounts.current.done >= queuedCounts.current.total) {
        queuedCounts.current = { done: 0, total: 0 };
        setProgress(null);
      } else setProgress(queuedCounts.current);
    };
    const sent = uploadQueue.current.then(send);
    uploadQueue.current = sent;
    await sent;
  }, []);

  const uploadDropped = useCallback(
    async (transfer: DataTransfer) => {
      const selection = await droppedFilesOf(transfer, acceptedSuffixes);
      const note = unreadableNoteOf(selection);
      if (selection.files.length > 0 || note === null) await uploadFiles(selection.files);
      if (note !== null) report(note);
    },
    [uploadFiles, report, acceptedSuffixes],
  );

  useEffect(() => {
    const onDragEnter = (event: DragEvent) => {
      if (!hasFiles(event.dataTransfer) || isAnyDialogOpen()) return;
      event.preventDefault();
      dragDepth.current += 1;
      setIsDragOver(true);
    };
    const onDragOver = (event: DragEvent) => {
      if (!hasFiles(event.dataTransfer)) return;
      event.preventDefault();
      if (event.dataTransfer !== null) event.dataTransfer.dropEffect = "copy";
    };
    const onDragLeave = () => {
      dragDepth.current = Math.max(0, dragDepth.current - 1);
      if (dragDepth.current === 0) setIsDragOver(false);
    };
    const onDrop = (event: DragEvent) => {
      dragDepth.current = 0;
      setIsDragOver(false);
      if (!hasFiles(event.dataTransfer) || event.dataTransfer === null) return;
      event.preventDefault();
      if (isAnyDialogOpen()) return;
      void uploadDropped(event.dataTransfer);
    };
    window.addEventListener("dragenter", onDragEnter);
    window.addEventListener("dragover", onDragOver);
    window.addEventListener("dragleave", onDragLeave);
    window.addEventListener("drop", onDrop);
    return () => {
      window.removeEventListener("dragenter", onDragEnter);
      window.removeEventListener("dragover", onDragOver);
      window.removeEventListener("dragleave", onDragLeave);
      window.removeEventListener("drop", onDrop);
    };
  }, [uploadDropped]);

  const attachFileInput = useCallback((element: HTMLInputElement | null) => {
    fileInput.current = element;
  }, []);
  const attachFolderInput = useCallback((element: HTMLInputElement | null) => {
    folderInput.current = element;
  }, []);

  const uploadChosen = (event: ChangeEvent<HTMLInputElement>) => {
    const files = pickedFilesOf(event.target.files, acceptedSuffixes);
    event.target.value = "";
    void uploadFiles(files);
  };

  return {
    progress,
    isDragOver,
    attachFileInput,
    attachFolderInput,
    acceptedTypes: ["image/*", "video/*", ...acceptedSuffixes].join(","),
    uploadChosen,
    chooseFiles: () => fileInput.current?.click(),
    chooseFolder: () => folderInput.current?.click(),
  };
}
