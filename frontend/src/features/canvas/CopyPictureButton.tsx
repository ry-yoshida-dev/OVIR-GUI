import { type ReactElement, type RefObject, useEffect, useState } from "react";
import { copyAnnotatedSnapshot, type ShownPicture } from "@/domain/annotatedSnapshot";
import { CheckGlyph } from "@/components/glyphs/CheckGlyph";
import { CopyGlyph } from "@/components/glyphs/CopyGlyph";

interface CopyPictureButtonProps {
  readonly shownPictureRef: RefObject<ShownPicture | null>;
  readonly isDisabled: boolean;
}

type CopyState =
  | { readonly kind: "idle" }
  | { readonly kind: "copying" }
  | { readonly kind: "copied" }
  | { readonly kind: "failed"; readonly reason: string };

const NOTE_MILLISECONDS = 1600;

/**
 * Copies the picture in the viewer with its findings drawn, at full size.
 */
export function CopyPictureButton({ shownPictureRef, isDisabled }: CopyPictureButtonProps): ReactElement {
  const [state, setState] = useState<CopyState>({ kind: "idle" });

  useEffect(() => {
    if (state.kind !== "copied" && state.kind !== "failed") return;
    const timer = window.setTimeout(() => setState({ kind: "idle" }), NOTE_MILLISECONDS);
    return () => window.clearTimeout(timer);
  }, [state]);

  const copy = () => {
    const picture = shownPictureRef.current;
    if (picture === null) {
      setState({ kind: "failed", reason: "The picture is not shown yet" });
      return;
    }
    setState({ kind: "copying" });
    copyAnnotatedSnapshot(picture).then(
      () => setState({ kind: "copied" }),
      (error: unknown) => setState({ kind: "failed", reason: error instanceof Error ? error.message : String(error) }),
    );
  };

  return (
    <button
      className="sheet-button"
      disabled={isDisabled || state.kind === "copying"}
      title={
        state.kind === "failed"
          ? `Could not copy: ${state.reason}`
          : "Copy the picture with its findings drawn, at full size"
      }
      onClick={copy}
    >
      {state.kind === "copied" ? <CheckGlyph /> : <CopyGlyph />}
      {state.kind === "copied" ? "Copied" : state.kind === "failed" ? "Failed" : "Copy"}
    </button>
  );
}
