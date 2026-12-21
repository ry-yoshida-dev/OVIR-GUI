import { type ReactElement, type ReactNode, useLayoutEffect, useRef, useState } from "react";
import { placeAtAnchor } from "@/domain/viewportPlacement";
import { InfoGlyph } from "./glyphs/InfoGlyph";
import "./InfoTip.css";

interface InfoTipProps {
  readonly label: string;
  readonly children: ReactNode;
}

const EDGE_MARGIN = 8;

export function InfoTip({ label, children }: InfoTipProps): ReactElement {
  const [isOpen, setIsOpen] = useState(false);
  const [position, setPosition] = useState({ left: 0, top: 0 });
  const button = useRef<HTMLButtonElement>(null);
  const bubble = useRef<HTMLDivElement>(null);

  useLayoutEffect(() => {
    if (!isOpen || button.current === null || bubble.current === null) return;
    setPosition(
      placeAtAnchor(button.current.getBoundingClientRect(), bubble.current.getBoundingClientRect(), EDGE_MARGIN),
    );
  }, [isOpen]);

  return (
    <>
      <button
        ref={button}
        className={`info-tip${isOpen ? " open" : ""}`}
        aria-label={label}
        aria-expanded={isOpen}
        onMouseEnter={() => setIsOpen(true)}
        onMouseLeave={() => setIsOpen(false)}
        onFocus={() => setIsOpen(true)}
        onBlur={() => setIsOpen(false)}
        onClick={(event) => {
          event.stopPropagation();
          setIsOpen((wasOpen) => !wasOpen);
        }}
      >
        <InfoGlyph />
      </button>
      {isOpen && (
        <div ref={bubble} className="info-bubble" role="tooltip" style={position}>
          {children}
        </div>
      )}
    </>
  );
}
