/**
 * Has the browser save what the address answers, under the given name or the one the server gives.
 */
export function downloadFrom(url: string, fileName = ""): void {
  const anchor = document.createElement("a");
  anchor.href = url;
  anchor.download = fileName;
  anchor.click();
}

// Firefox and Safari read the address after the click returns, so it is released only once they surely have.
const BLOB_RELEASE_DELAY_MILLISECONDS = 60_000;

/**
 * Has the browser save data under the given name.
 */
export function downloadBlob(blob: Blob, fileName: string): void {
  const url = URL.createObjectURL(blob);
  downloadFrom(url, fileName);
  window.setTimeout(() => URL.revokeObjectURL(url), BLOB_RELEASE_DELAY_MILLISECONDS);
}
