import { createContext, Fragment, type ReactElement, type ReactNode, useCallback, useContext, useMemo, useState } from "react";
import { isConvertingText } from "@/behaviors/textConversion";
import { Dialog } from "./Dialog";

interface ConfirmOptions {
  readonly title: string;
  readonly message: ReactNode;
  readonly confirmLabel?: string;
  readonly cancelLabel?: string;
  readonly isDanger?: boolean;
}

interface PromptOptions {
  readonly title: string;
  readonly label: string;
  readonly initialValue?: string;
  readonly confirmLabel?: string;
  readonly hint?: ReactNode;
}

interface Dialogs {
  readonly confirm: (options: ConfirmOptions) => Promise<boolean>;
  readonly prompt: (options: PromptOptions) => Promise<string | null>;
  /** Shows a dialog of its own, which calls `done` once with its answer. */
  readonly show: <T>(render: (done: (value: T) => void) => ReactNode) => Promise<T>;
}

/** A dialog waiting to be shown; `id` remounts it, so two dialogs of one kind in a row do not share state. */
type PendingDialog = { readonly id: number } & (
  | { readonly kind: "confirm"; readonly options: ConfirmOptions; readonly resolve: (value: boolean) => void }
  | { readonly kind: "prompt"; readonly options: PromptOptions; readonly resolve: (value: string | null) => void }
  | { readonly kind: "custom"; readonly element: ReactNode }
);

let nextDialogId = 0;

const DialogContext = createContext<Dialogs | null>(null);

export function useDialogs(): Dialogs {
  const dialogs = useContext(DialogContext);
  if (dialogs === null) throw new Error("useDialogs needs a DialogHost");
  return dialogs;
}

interface PromptDialogProps {
  readonly options: PromptOptions;
  readonly onDone: (value: string | null) => void;
}

function PromptDialog({ options, onDone }: PromptDialogProps): ReactElement {
  const [value, setValue] = useState(options.initialValue ?? "");
  return (
    <Dialog
      title={options.title}
      onClose={() => onDone(null)}
      width={420}
      footer={
        <>
          <button onClick={() => onDone(null)}>Cancel</button>
          <button className="primary" disabled={value.trim() === ""} onClick={() => onDone(value.trim())}>
            {options.confirmLabel ?? "OK"}
          </button>
        </>
      }
    >
      <label style={{ flexDirection: "column", alignItems: "stretch" }}>
        <span className="muted">{options.label}</span>
        <input
          type="text"
          autoFocus
          value={value}
          onChange={(event) => setValue(event.target.value)}
          onKeyDown={(event) => {
            if (event.key !== "Enter" || isConvertingText(event)) return;
            // Kept from also pressing the button that gets the focus once this dialog closes.
            event.preventDefault();
            if (value.trim() !== "") onDone(value.trim());
          }}
        />
      </label>
      {options.hint !== undefined && <div className="hint">{options.hint}</div>}
    </Dialog>
  );
}

interface DialogHostProps {
  readonly children: ReactNode;
}

/**
 * Shows the confirmation, prompt and custom dialogs asked for with `useDialogs` under its children, one at a time.
 */
export function DialogHost({ children }: DialogHostProps): ReactElement {
  // Dialogs asked for while another one is open wait their turn, so no caller is left without an answer.
  const [queue, setQueue] = useState<readonly PendingDialog[]>([]);

  const enqueue = useCallback((dialog: PendingDialog) => setQueue((current) => [...current, dialog]), []);
  const dismiss = useCallback(
    (dialog: PendingDialog) => setQueue((current) => current.filter((entry) => entry !== dialog)),
    [],
  );
  const confirm = useCallback(
    (options: ConfirmOptions) =>
      new Promise<boolean>((resolve) => enqueue({ id: nextDialogId++, kind: "confirm", options, resolve })),
    [enqueue],
  );
  const prompt = useCallback(
    (options: PromptOptions) =>
      new Promise<string | null>((resolve) => enqueue({ id: nextDialogId++, kind: "prompt", options, resolve })),
    [enqueue],
  );
  const show = useCallback(
    <T,>(render: (done: (value: T) => void) => ReactNode) =>
      new Promise<T>((resolve) => {
        const dialog: PendingDialog = {
          id: nextDialogId++,
          kind: "custom",
          element: render((value: T) => {
            dismiss(dialog);
            resolve(value);
          }),
        };
        enqueue(dialog);
      }),
    [enqueue, dismiss],
  );
  const dialogs = useMemo(() => ({ confirm, prompt, show }), [confirm, prompt, show]);

  const pending = queue[0];
  let element: ReactNode = null;
  if (pending?.kind === "confirm") {
    const done = (value: boolean) => {
      dismiss(pending);
      pending.resolve(value);
    };
    element = (
      <Dialog
        title={pending.options.title}
        onClose={() => done(false)}
        width={440}
        footer={
          <>
            <button autoFocus={pending.options.isDanger === true} onClick={() => done(false)}>
              {pending.options.cancelLabel ?? "Cancel"}
            </button>
            <button
              className={pending.options.isDanger ? "primary danger" : "primary"}
              autoFocus={pending.options.isDanger !== true}
              onClick={() => done(true)}
            >
              {pending.options.confirmLabel ?? "OK"}
            </button>
          </>
        }
      >
        <div style={{ whiteSpace: "pre-wrap" }}>{pending.options.message}</div>
      </Dialog>
    );
  } else if (pending?.kind === "custom") {
    element = pending.element;
  } else if (pending?.kind === "prompt") {
    element = (
      <PromptDialog
        options={pending.options}
        onDone={(value) => {
          dismiss(pending);
          pending.resolve(value);
        }}
      />
    );
  }

  return (
    <DialogContext.Provider value={dialogs}>
      {children}
      {pending !== undefined && <Fragment key={pending.id}>{element}</Fragment>}
    </DialogContext.Provider>
  );
}
