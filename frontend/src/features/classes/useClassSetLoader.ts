import { api, attempt } from "@/api/client";
import type { ClassEntry, ClassSetState } from "@/api/types";
import { useDialogs } from "@/components/DialogHost";
import { countedNoun } from "@/domain/statisticsFormat";

/** Loads replacing the edited classes, each telling whether it was done. */
export interface ClassSetLoader {
  readonly loadSet: (name: string) => Promise<boolean>;
  readonly loadFile: (file: File) => Promise<boolean>;
}

function drawingCountOf(classes: readonly ClassEntry[]): number {
  return classes.reduce((count, entry) => count + entry.drawings.length, 0);
}

/**
 * Loads class sets, asking first when that discards unsaved classes or drawings on the pictures: a drawing stays only
 * while its class does.
 */
export function useClassSetLoader(
  classSet: ClassSetState,
  classes: readonly ClassEntry[],
  onError: (message: string) => void,
): ClassSetLoader {
  const dialogs = useDialogs();

  const confirmLoss = async (title: string, question: string, drawingLoss: string | null): Promise<boolean> => {
    const unsaved = classSet.name === "" ? "The current classes are not saved." : `The edits to '${classSet.name}' are not saved.`;
    const losses = [...(classSet.is_unsaved ? [unsaved] : []), ...(drawingLoss === null ? [] : [drawingLoss])];
    if (losses.length === 0) return true;
    return dialogs.confirm({
      title,
      message: [question, ...losses].join("\n\n"),
      confirmLabel: "Discard and Load",
      isDanger: true,
    });
  };

  const loadSet = async (name: string): Promise<boolean> => {
    let lostCount = drawingCountOf(classes);
    if (lostCount > 0) {
      const isListed = await attempt(async () => {
        const { entries } = await api.classSets();
        const keptNames = new Set(entries.find((entry) => entry.name === name)?.class_names);
        lostCount = drawingCountOf(classes.filter((entry) => !keptNames.has(entry.name)));
      }, onError);
      if (!isListed) return false;
    }
    const drawingLoss =
      lostCount === 0 ? null : `${countedNoun(lostCount, "drawing")} of classes the set does not hold will be deleted.`;
    if (!(await confirmLoss("Load Class Set", `Load the class set '${name}'?`, drawingLoss))) return false;
    return attempt(() => api.loadClassSet(name), onError);
  };

  const loadFile = async (file: File): Promise<boolean> => {
    // Which classes the file holds is known only to the server, once it is loaded.
    const count = drawingCountOf(classes);
    const drawingLoss =
      count === 0 ? null : `Of the ${countedNoun(count, "drawing")} on the pictures, those of classes the file does not hold will be deleted.`;
    if (!(await confirmLoss("Open Class File", `Load the classes of '${file.name}'?`, drawingLoss))) return false;
    return attempt(() => api.loadClassFile(file), onError);
  };

  return { loadSet, loadFile };
}
