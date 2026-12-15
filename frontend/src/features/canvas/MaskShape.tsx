import { useMemo } from "react";
import { polygonPathOf } from "@/domain/polygonPath";

interface MaskShapeProps {
  readonly polygons: readonly (readonly number[])[];
  readonly color: string;
  readonly opacity: number;
  readonly isRejected: boolean;
  readonly isHighlighted?: boolean;
  readonly isOutlineOnly?: boolean;
  readonly lineWidth: number;
  readonly onClick?: () => void;
}

/**
 * Outline of a finding's mask over the picture.
 */
export function MaskShape({
  polygons,
  color,
  opacity,
  isRejected,
  isHighlighted = false,
  isOutlineOnly = false,
  lineWidth,
  onClick,
}: MaskShapeProps) {
  const path = useMemo(() => polygonPathOf(polygons), [polygons]);
  if (path === "") return null;
  return (
    <g
      opacity={isRejected ? 0.5 : 1}
      onPointerDown={(event) => {
        if (onClick !== undefined && event.button === 0 && !event.shiftKey) {
          event.stopPropagation();
          onClick();
        }
      }}
      style={{ cursor: onClick === undefined ? undefined : "pointer" }}
    >
      {isHighlighted && (
        <path d={path} fill="none" stroke="#ffffff" strokeWidth={lineWidth + 3} vectorEffect="non-scaling-stroke" />
      )}
      <path
        d={path}
        fill={isOutlineOnly ? "none" : color}
        fillOpacity={isHighlighted ? Math.min(0.85, opacity + 0.2) : opacity}
        fillRule="evenodd"
        stroke={color}
        strokeWidth={isHighlighted ? lineWidth + 1 : lineWidth}
        strokeDasharray={isRejected ? "6 4" : isOutlineOnly ? "2 3" : undefined}
        vectorEffect="non-scaling-stroke"
        pointerEvents={onClick === undefined ? "none" : "visiblePainted"}
      />
    </g>
  );
}
