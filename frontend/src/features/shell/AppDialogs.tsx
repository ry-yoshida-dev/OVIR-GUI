import type { ReactNode } from "react";
import { api, errorMessage } from "@/api/client";
import type { ExportChoice, MediaKindValue, PictureFindings, WorkspaceState } from "@/api/types";
import { downloadBlob } from "@/behaviors/download";
import { reportError, takeOrigin } from "@/behaviors/errorReports";
import type { Call, RunAction } from "@/behaviors/useActionRunner";
import { listedPictures, type TableRow } from "@/domain/resultTable";
import { RenderErrorBoundary } from "@/components/RenderErrorBoundary";
import { ClassSetDialog } from "@/features/classes/ClassSetDialog";
import { ClassTextDialog } from "@/features/classes/ClassTextDialog";
import { ExportDialog } from "@/features/export/ExportDialog";
import { ReferenceDialog } from "@/features/classes/ReferenceDialog";
import { ServerBrowserDialog } from "@/features/file-browser/ServerBrowserDialog";
import { ShortcutsDialog } from "./ShortcutsDialog";

export type AppDialog =
  | { readonly kind: "browse" }
  | { readonly kind: "export"; readonly media: MediaKindValue }
  | { readonly kind: "class-sets" }
  | { readonly kind: "class-text" }
  | { readonly kind: "reference"; readonly classIndex: number }
  | { readonly kind: "shortcuts" };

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
}: AppDialogsProps): ReactNode {
  const listedPayloadOf = (media: MediaKindValue): readonly PictureFindings[] | null =>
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

  const dialogElementOf = (opened: AppDialog): ReactNode => {
    switch (opened.kind) {
      case "browse":
        return (
          <ServerBrowserDialog
            mode="media"
            title="Open Images and Videos from the Server"
            acceptedSuffixes={state.accepted_suffixes}
            onChoose={(paths) => {
              onClose();
              void call(() => api.openPaths(paths));
            }}
            onClose={onClose}
          />
        );
      case "export": {
        const { media } = opened;
        const exportRows = media === "image" ? imageExportRows : videoExportRows;
        return (
          <ExportDialog
            media={media}
            exportRows={exportRows}
            listedPictureCount={media === "image" ? listedPictures(imageListedRows.filter((row) => !row.isFileChanged)).length : null}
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
            classes={state.classes}
            version={classSetsVersion}
            onReport={onReport}
            onClose={onClose}
          />
        );
      case "class-text":
        return <ClassTextDialog classes={state.classes} onClose={onClose} />;
      case "reference": {
        const referenceClass = state.classes[opened.classIndex];
        if (referenceClass === undefined) return null;
        return (
          <ReferenceDialog
            classIndex={opened.classIndex}
            classEntry={referenceClass}
            hasShownPicture={state.current !== null}
            imageSuffixes={state.image_suffixes}
            onClose={onClose}
          />
        );
      }
      case "shortcuts":
        return <ShortcutsDialog onClose={onClose} />;
      default: {
        const unknown: never = opened;
        throw new TypeError(`Unknown dialog: ${JSON.stringify(unknown)}`);
      }
    }
  };

  if (dialog === null) return null;
  return (
    <RenderErrorBoundary key={dialog.kind} subject="This window" dialog={{ title: titleOf(dialog), onClose }}>
      {dialogElementOf(dialog)}
    </RenderErrorBoundary>
  );
}

/** Title of the window shown in place of a dialog that failed to render. */
function titleOf(dialog: AppDialog): string {
  switch (dialog.kind) {
    case "browse":
      return "Open Images and Videos from the Server";
    case "export":
      return dialog.media === "image" ? "Export Images" : "Export Videos";
    case "class-sets":
      return "Class Sets";
    case "class-text":
      return "Edit Classes as Text";
    case "reference":
      return "Image Prompts";
    case "shortcuts":
      return "Keyboard Shortcuts";
    default: {
      const unknown: never = dialog;
      throw new TypeError(`Unknown dialog: ${JSON.stringify(unknown)}`);
    }
  }
}
