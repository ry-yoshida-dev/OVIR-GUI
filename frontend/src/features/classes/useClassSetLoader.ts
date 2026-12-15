import { api, attempt } from "@/api/client";
import type { ClassSetState } from "@/api/types";
import { useDialogs } from "@/components/DialogHost";

/**
 * Loads a class set by name, asking first when that discards unsaved classes, and tells whether it was loaded.
 */
export function useClassSetLoader(
  classSet: ClassSetState,
  onError: (message: string) => void,
): (name: string) => Promise<boolean> {
  const dialogs = useDialogs();
  return async (name) => {
    if (classSet.is_unsaved) {
      const discarded = classSet.name === "" ? "the current unsaved classes" : `the unsaved edits to '${classSet.name}'`;
      const isConfirmed = await dialogs.confirm({
        title: "Load Class Set",
        message: `Load the class set '${name}' and discard ${discarded}?`,
        confirmLabel: "Discard and Load",
        isDanger: true,
      });
      if (!isConfirmed) return false;
    }
    return attempt(() => api.loadClassSet(name), onError);
  };
}
