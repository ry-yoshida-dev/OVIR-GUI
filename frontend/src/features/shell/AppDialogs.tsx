import { api, errorMessage } from "@/api/client";
import type { ExportChoice, MediaKindValue, PictureFindings, WorkspaceState } from "@/api/types";
import { downloadBlob } from "@/behaviors/download";
import { reportError, takeOrigin } from "@/behaviors/errorReports";
import type { Call, RunAction } from "@/behaviors/useActionRunner";
import { listedPictures, type TableRow } from "@/domain/resultTable";
import { ClassSetDialog } from "@/features/classes/ClassSetDialog";
import { ClassTextDialog } from "@/features/classes/ClassTextDialog";
import { ExportDialog } from "@/features/export/ExportDialog";
import { ShortcutsDialog } from "./ShortcutsDialog";
import { ReferenceDialog } from "@/features/classes/ReferenceDialog";
import { ServerBrowserDialog } from "@/features/file-browser/ServerBrowserDialog";

export type AppDialog =
  | { kind: "browse" }
  | { kind: "export"; media: MediaKindValue }
  | { kind: "class-sets" }
  | { kind: "class-text" }
  | { kind: "reference"; classIndex: number }
  | { kind: "shortcuts" };

interface AppDialogsProps {
  readonly dialog: AppDialog | null;
  readonly state: WorkspaceState;
  readonly classSetsVersion: number;
  readonly imageExportRows: readonly TableRow[];
  readonly imageListedRows: readonly TableRow[];
  readonly videoExportRows: readonly TableRow[];
  readonly isLabelConfidenceShown: boolean;
  readonly call: Call;
  readonly runAction: RunAction;
  readonly onReport: (text: string) => void;
  readonly onClose: () => void;
}

/**
 * The dialog opened from the panes, if any, with the actions it runs.
 */
export function AppDialogs({
  dialog,
  state,
  classSetsVersion,
  imageExportRows,
  imageListedRows,
  videoExportRows,
  isLabelConfidenceShown,
  call,
  runAction,
  onReport,
  onClose,
}: AppDialogsProps) {
  const listedPayloadOf = (media: MediaKindValue): PictureFindings[] | null =>
    media === "image" ? listedPictures(imageListedRows) : null;

  const exportResults = (media: MediaKindValue, choice: ExportChoice): Promise<boolean> => {
    return runAction(() =>
      api.exportResults({
        ...choice,
        media,
        listed_findings: listedPayloadOf(media),
        is_label_confidence_shown: isLabelConfidenceShown,
      }),
    );
  };

  const saveCsv = async (rows: readonly TableRow[]) => {
    const origin = takeOrigin();
    try {
      const blob = await api.tableCsv(
        rows.flatMap((row) =>
          row.kind === "finding"
            ? [{ path: row.path, frame: row.frame, index: row.finding.index }]
            : [],
        ),
      );
      downloadBlob(blob, "findings.csv");
    } catch (error) {
      reportError(errorMessage(error), origin);
    }
  };

  switch (dialog?.kind) {
    case "browse":
      return (
        <ServerBrowserDialog
          mode="media"
          title="Open Images and Videos from the Server"
          onChoose={(paths) => {
            onClose();
            void call(() => api.openPaths(paths));
          }}
          onClose={onClose}
        />
      );
    case "export": {
      const { media } = dialog;
      const exportRows = media === "image" ? imageExportRows : videoExportRows;
      return (
        <ExportDialog
          media={media}
          exportRows={exportRows}
          listedPictureCount={media === "image" ? listedPictures(imageListedRows).length : null}
          onExport={(choice) => exportResults(media, choice)}
          onLoadPreview={(choice) =>
            api.exportPreview({ ...choice, media, listed_findings: listedPayloadOf(media) })
          }
          onInferAll={() => void runAction((isSkippingApproved) => api.runAll(isSkippingApproved))}
          onDownloadCsv={() => void saveCsv(exportRows)}
          onClose={onClose}
        />
      );
    }
    case "class-sets":
      return (
        <ClassSetDialog
          classSet={state.class_set}
          version={classSetsVersion}
          onReport={onReport}
          onClose={onClose}
        />
      );
    case "class-text":
      return <ClassTextDialog classes={state.classes} onClose={onClose} />;
    case "reference": {
      const referenceClass = state.classes[dialog.classIndex];
      if (referenceClass === undefined) return null;
      return (
        <ReferenceDialog
          classIndex={dialog.classIndex}
          classEntry={referenceClass}
          hasShownPicture={state.current !== null}
          onClose={onClose}
        />
      );
    }
    case "shortcuts":
      return <ShortcutsDialog onClose={onClose} />;
    case undefined:
      return null;
  }
}
