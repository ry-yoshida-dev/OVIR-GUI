import { useDialogs } from "./DialogHost";

/** What closing a window now would lose, as the title and text of the question asked first. */
export interface UnsavedWork {
  readonly title: string;
  readonly message: string;
}

/**
 * Closes a window that work is entered in, asking first when that would lose some of it; null closes it at once.
 * For the ways a window is closed by accident, such as Escape or a press beside it.
 */
export function useDiscardConfirmation(unsaved: UnsavedWork | null, onClose: () => void): () => void {
  const dialogs = useDialogs();
  const close = async () => {
    const isClosing =
      unsaved === null ||
      (await dialogs.confirm({ ...unsaved, confirmLabel: "Discard", cancelLabel: "Keep Editing", isDanger: true }));
    if (isClosing) onClose();
  };
  return () => void close();
}
