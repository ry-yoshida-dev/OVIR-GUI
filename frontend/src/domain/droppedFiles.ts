export interface DroppedFile {
  readonly file: File;
  readonly name: string;
}

export interface DroppedSelection {
  readonly files: readonly DroppedFile[];
  /** Names of the files and folders the browser could not read. */
  readonly unreadableNames: readonly string[];
}

/** Collected files and unreadable names, filled while the dropped folders are read. */
interface Collection {
  readonly files: DroppedFile[];
  readonly unreadableNames: string[];
}

type NameTest = (name: string) => boolean;

function suffixTest(suffixes: readonly string[]): NameTest {
  const lowered = suffixes.map((suffix) => suffix.toLowerCase());
  return (name) => {
    const loweredName = name.toLowerCase();
    return lowered.some((suffix) => loweredName.endsWith(suffix));
  };
}

function readEntries(
  reader: FileSystemDirectoryReader,
): Promise<FileSystemEntry[]> {
  return new Promise((resolve, reject) => reader.readEntries(resolve, reject));
}

function fileOf(entry: FileSystemFileEntry): Promise<File> {
  return new Promise((resolve, reject) => entry.file(resolve, reject));
}

async function collect(
  entry: FileSystemEntry,
  prefix: string,
  isWanted: NameTest,
  selection: Collection,
): Promise<void> {
  if (entry.isFile) {
    if (isWanted(entry.name) && !entry.name.startsWith(".")) {
      const name = `${prefix}${entry.name}`;
      try {
        selection.files.push({ file: await fileOf(entry as FileSystemFileEntry), name });
      } catch {
        selection.unreadableNames.push(name);
      }
    }
    return;
  }
  if (!entry.isDirectory || entry.name.startsWith(".")) return;
  const reader = (entry as FileSystemDirectoryEntry).createReader();
  for (;;) {
    let entries: FileSystemEntry[];
    try {
      entries = await readEntries(reader);
    } catch {
      selection.unreadableNames.push(`${prefix}${entry.name}`);
      break;
    }
    if (entries.length === 0) break;
    for (const child of entries) {
      await collect(child, `${prefix}${entry.name}/`, isWanted, selection);
    }
  }
}

async function filesOf(
  transfer: DataTransfer,
  isWanted: NameTest,
): Promise<DroppedSelection> {
  const entries = [...transfer.items]
    .filter((item) => item.kind === "file")
    .map((item) => item.webkitGetAsEntry())
    .filter((entry): entry is FileSystemEntry => entry !== null);
  if (entries.length === 0) {
    return {
      files: [...transfer.files]
        .filter((file) => isWanted(file.name))
        .map((file) => ({ file, name: file.name })),
      unreadableNames: [],
    };
  }
  const selection: Collection = { files: [], unreadableNames: [] };
  for (const entry of entries) {
    await collect(entry, "", isWanted, selection);
  }
  return selection;
}

/** Dropped files ending in one of `suffixes`, lower-case suffixes with their dot sent by the server. */
export function droppedFilesOf(transfer: DataTransfer, suffixes: readonly string[]): Promise<DroppedSelection> {
  return filesOf(transfer, suffixTest(suffixes));
}

/** Says which files were left out, or null when none was. */
export function unreadableNoteOf({ unreadableNames }: DroppedSelection): string | null {
  const [first, ...others] = unreadableNames;
  if (first === undefined) return null;
  return `Cannot read ${first}${others.length === 0 ? "" : ` and ${others.length} more`}; left out.`;
}

function filesOfList(list: FileList | null, isWanted: NameTest): readonly DroppedFile[] {
  return [...(list ?? [])]
    .filter((file) => isWanted(file.name))
    .map((file) => ({ file, name: file.webkitRelativePath || file.name }));
}

/** Picked files ending in one of `suffixes`, lower-case suffixes with their dot sent by the server. */
export function pickedFilesOf(list: FileList | null, suffixes: readonly string[]): readonly DroppedFile[] {
  return filesOfList(list, suffixTest(suffixes));
}

/** Whether a path ends in one of `suffixes`, lower-case suffixes with their dot sent by the server. */
export function hasSuffixIn(path: string, suffixes: readonly string[]): boolean {
  return suffixTest(suffixes)(path);
}

export function hasFiles(transfer: DataTransfer | null): boolean {
  return transfer !== null && [...transfer.types].includes("Files");
}
