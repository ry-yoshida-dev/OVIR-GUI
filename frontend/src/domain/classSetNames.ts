/**
 * Whether two class set names name the same saved file: the server trims them, and the file system may ignore case.
 */
export function isSameClassSetName(first: string, second: string): boolean {
  return first.trim().toLowerCase() === second.trim().toLowerCase();
}
