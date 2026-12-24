import type { ReactElement } from "react";
import { api } from "@/api/client";
import type { ExportSummary } from "@/api/types";

interface LastExportLinkProps {
  readonly lastExport: ExportSummary;
}

/**
 * Downloads the files of the last export, beside the Export button that wrote them.
 */
export function LastExportLink({ lastExport }: LastExportLinkProps): ReactElement {
  return (
    <a
      className="last-export-link"
      href={api.exportDownloadUrl}
      title={`Download ${lastExport.output_directory} as a ZIP file`}
    >
      Download last export
    </a>
  );
}
