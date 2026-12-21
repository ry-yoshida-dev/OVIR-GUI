import type { ReactElement } from "react";
import type { MediaUpload } from "./useMediaUpload";

interface MediaFilePickersProps {
  readonly upload: MediaUpload;
}

/** Hidden pickers of files and of a folder whose choice the media upload sends. */
export function MediaFilePickers({ upload }: MediaFilePickersProps): ReactElement {
  const { attachFileInput, attachFolderInput, acceptedTypes, uploadChosen } = upload;
  return (
    <>
      <input
        ref={attachFileInput}
        type="file"
        accept={acceptedTypes}
        multiple
        hidden
        onChange={uploadChosen}
      />
      <input
        ref={attachFolderInput}
        type="file"
        multiple
        hidden
        {...{ webkitdirectory: "" }}
        onChange={uploadChosen}
      />
    </>
  );
}
