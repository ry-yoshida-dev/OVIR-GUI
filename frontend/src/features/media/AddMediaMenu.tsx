import type { ReactElement } from "react";
import { api } from "@/api/client";
import type { ClosedUploadsPayload, MissingFilesPayload } from "@/api/types";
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
  readonly onOpenMenu: (target: HTMLElement, entries: readonly MenuEntry[], completed?: Promise<readonly MenuEntry[]>) => void;
}

/**
 * Adds images and videos, and deletes the uploaded files no task has open and the findings on files that no longer
 * exist, which can be chosen once their sizes are read.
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

  const deleteMissingFileResults = async (missing: MissingFilesPayload) => {
    const otherCount = missing.folder_count - missing.folders.length;
    const isConfirmed = await dialogs.confirm({
      title: "Delete Findings of Missing Files",
      message:
        `Delete the findings on ${countedNoun(missing.file_count, "file")} that no longer ` +
        `${missing.file_count === 1 ? "exists" : "exist"} (${formattedByteSize(missing.size_bytes)})? ` +
        `This cannot be undone.\n\nThe files were in:\n${missing.folders.join("\n")}` +
        `${otherCount > 0 ? `\nand ${countedNoun(otherCount, "other folder")}` : ""}\n\n` +
        "Files on a drive that is not connected now are missing too. Connect it first to keep their findings.",
      confirmLabel: "Delete",
      isDanger: true,
    });
    if (isConfirmed) void call(() => api.deleteMissingFileResults(missing.serial));
  };

  const missingFilesEntry = (missing: MissingFilesPayload | null): MenuEntry => {
    if (missing === null || missing.file_count === 0) {
      const reason = missing === null ? "The saved findings could not be read" : "Every file with findings exists";
      return { label: <span title={reason}>Delete Findings of Missing Files…</span>, isDisabled: true };
    }
    return {
      label: (
        <span title="Delete the findings on files that were moved, renamed or deleted">
          Delete Findings of Missing Files ({formattedByteSize(missing.size_bytes)})…
        </span>
      ),
      onSelect: () => void deleteMissingFileResults(missing),
    };
  };

  const entriesWith = (closedUploads: MenuEntry, missingFiles: MenuEntry): MenuEntry[] => [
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
    closedUploads,
    missingFiles,
  ];

  const completeEntries = async (): Promise<MenuEntry[]> => {
    const [closed, missing] = await Promise.all([
      api.closedUploads().catch(() => null),
      api.missingFiles().catch(() => null),
    ]);
    return entriesWith(closedUploadsEntry(closed), missingFilesEntry(missing));
  };

  const openMenu = (target: HTMLElement) =>
    onOpenMenu(
      target,
      entriesWith(
        { label: <span title="Looking for closed uploads…">Delete Closed Uploads…</span>, isDisabled: true },
        { label: <span title="Looking for missing files…">Delete Findings of Missing Files…</span>, isDisabled: true },
      ),
      completeEntries(),
    );

  return (
    <button
      className="section-action"
      aria-haspopup="menu"
      title="Add images and videos"
      aria-label="Add media"
      onClick={(event) => openMenu(event.currentTarget)}
    >
      <PlusGlyph />
    </button>
  );
}
