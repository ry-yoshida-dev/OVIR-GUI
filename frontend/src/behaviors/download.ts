/**
 * Has the browser save what the address answers, under the given name or the one the server gives.
 */
export function downloadFrom(url: string, fileName = ""): void {
  const anchor = document.createElement("a");
  anchor.href = url;
  anchor.download = fileName;
  anchor.click();
}

export function downloadBlob(blob: Blob, fileName: string): void {
  const url = URL.createObjectURL(blob);
  downloadFrom(url, fileName);
  URL.revokeObjectURL(url);
}
