import { type ReactNode, useEffect, useEffectEvent, useId, useRef } from "react";
import { useFocusScope } from "@/behaviors/useFocusScope";
import "./Dialog.css";

const openDialogs: string[] = [];

export function isAnyDialogOpen(): boolean {
  return openDialogs.length > 0;
}

interface DialogProps {
  readonly title: ReactNode;
  readonly onClose: () => void;
  readonly children: ReactNode;
  readonly footer?: ReactNode;
  readonly width?: number | string;
  readonly height?: number | string;
  readonly className?: string;
}

/**
 * Window over the page, which keeps the keyboard focus while it is open and closes with Escape or a press beside it.
 */
export function Dialog({ title, onClose, children, footer, width, height, className }: DialogProps) {
  const id = useId();
  const titleId = `${id}-title`;
  const element = useRef<HTMLDivElement>(null);
  const keepFocusInside = useFocusScope(element);
  useEffect(() => {
    openDialogs.push(id);
    return () => {
      openDialogs.splice(openDialogs.indexOf(id), 1);
    };
  }, [id]);
  const close = useEffectEvent(() => onClose());
  useEffect(() => {
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape" && openDialogs[openDialogs.length - 1] === id) {
        event.stopPropagation();
        close();
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [id]);

  return (
    <div
      className="overlay"
      onMouseDown={(event) => {
        if (event.target === event.currentTarget) onClose();
      }}
      onDragEnter={(event) => event.stopPropagation()}
      onDragOver={(event) => {
        event.stopPropagation();
        event.preventDefault();
        event.dataTransfer.dropEffect = "none";
      }}
      onDrop={(event) => {
        event.stopPropagation();
        event.preventDefault();
      }}
    >
      <div
        className={className === undefined ? "dialog" : `dialog ${className}`}
        ref={element}
        style={{ width, height }}
        role="dialog"
        aria-modal="true"
        aria-labelledby={titleId}
        tabIndex={-1}
        onKeyDown={keepFocusInside}
      >
        <div className="dialog-header">
          <span id={titleId} className="grow">
            {title}
          </span>
          <button className="ghost icon" onClick={onClose} title="Close" aria-label="Close">
            ✕
          </button>
        </div>
        <div className="dialog-body" style={{ flex: height === undefined ? undefined : 1 }}>
          {children}
        </div>
        {footer !== undefined && <div className="dialog-footer">{footer}</div>}
      </div>
    </div>
  );
}
