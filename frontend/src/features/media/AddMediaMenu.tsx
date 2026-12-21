import type { ReactElement } from "react";
import { api } from "@/api/client";
import type { ClosedUploadsPayload } from "@/api/types";
import type { Call } from "@/behaviors/useActionRunner";
import { useDialogs } from "@/components/DialogHost";
import { PlusGlyph } from "@/components/glyphs/PlusGlyph";
import type { MenuEntry } from "@/components/Menu";
import { formattedByteSize } from "@/domain/numbers";
import { shortcutText } from "@/domain/shortcutText";
import { countedNoun } from "@/domain/statisticsFormat";

interface AddMediaMenuProps {
  readonly call: Call;
  readonly onUploadFiles: () => void;
  readonly onUploadFolder: () => void;
  readonly onOpenFromServer: () => void;
  readonly onOpenMenu: (target: HTMLElement, entries: readonly MenuEntry[]) => void;
}

/**
 * Adds images and videos, and deletes the uploaded files no task has open, whose size is read as the menu opens.
 */
export function AddMediaMenu({ call, onUploadFiles, onUploadFolder, onOpenFromServer, onOpenMenu }: AddMediaMenuProps): ReactElement {
  const dialogs = useDialogs();

  const deleteClosedUploads = async (closed: ClosedUploadsPayload) => {
    const files = countedNoun(closed.file_count, "uploaded file");
    const undoNote = closed.is_closing_undoable ? " Closing them can no longer be undone." : "";
    const isConfirmed = await dialogs.confirm({
      title: "Delete Closed Uploads",
      message:
        `Delete the ${files} that ${closed.file_count === 1 ? "is" : "are"} not open ` +
        `(${formattedByteSize(closed.size_bytes)}) from the server? ` +
        `Their findings are deleted with them.${undoNote} Files on your computer are not touched.`,
      confirmLabel: "Delete",
      isDanger: true,
    });
    if (isConfirmed) void call(() => api.deleteClosedUploads());
  };

  const closedUploadsEntry = (closed: ClosedUploadsPayload | null): MenuEntry => {
    if (closed === null) {
      return {
        label: <span title="The uploaded files could not be read">Delete Closed Uploads…</span>,
        isDisabled: true,
      };
    }
    if (closed.file_count === 0) {
      return { label: <span title="No uploaded file is closed">Delete Closed Uploads…</span>, isDisabled: true };
    }
    return {
      label: (
        <span title="Delete the uploaded files that no task has open, with their findings">
          Delete Closed Uploads ({formattedByteSize(closed.size_bytes)})…
        </span>
      ),
      onSelect: () => void deleteClosedUploads(closed),
    };
  };

  const openMenu = async (target: HTMLElement) => {
    const closed = await api.closedUploads().catch(() => null);
    onOpenMenu(target, [
      {
        label: <span title="Upload images and videos from this computer">Upload Files…</span>,
        onSelect: onUploadFiles,
      },
      {
        label: <span title="Upload a folder from this computer">Upload Folder…</span>,
        onSelect: onUploadFolder,
      },
      {
        label: <span title={`Open files already on the server (${shortcutText("O")})`}>Open from Server…</span>,
        shortcut: shortcutText("O"),
        onSelect: onOpenFromServer,
      },
      { isSeparator: true, label: "" },
      closedUploadsEntry(closed),
    ]);
  };

  return (
    <button
      className="section-action"
      aria-haspopup="menu"
      title="Add images and videos"
      aria-label="Add media"
      onClick={(event) => void openMenu(event.currentTarget)}
    >
      <PlusGlyph />
    </button>
  );
}
