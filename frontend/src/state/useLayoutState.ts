import { useStoredState } from "@/behaviors/useStoredState";
import { arrayOf, type FieldGuards, isNumber, isString } from "@/domain/guards";
import type { MediaSectionName } from "@/domain/mediaGroups";
import { clamp } from "@/domain/numbers";

export interface Layout {
  readonly sidebarWidth: number;
  readonly rightWidth: number;
  readonly profileHeight: number;
  readonly reviewHeight: number;
  readonly videoResultsHeight: number;
  readonly collapsedSections: readonly string[];
}

export type LayoutDimension = Exclude<keyof Layout, "collapsedSections">;

export type SectionName =
  | "model"
  | "classes"
  | "media"
  | MediaSectionName
  | "models"
  | "results"
  | "review"
  | "image-results"
  | "video-results";

interface DimensionLimits {
  readonly minimum: number;
  readonly maximum: number;
  readonly isGrowingAgainstDrag: boolean;
}

export interface LayoutState {
  readonly layout: Layout;
  readonly isCollapsed: (section: SectionName) => boolean;
  readonly toggleSection: (section: SectionName) => void;
  /** What the splitter resizing the dimension needs. */
  readonly splitterOf: (dimension: LayoutDimension) => PaneSplitter;
}

export interface PaneSplitter {
  readonly size: number;
  readonly minimum: number;
  readonly maximum: number;
  readonly onResize: (delta: number) => void;
}

const DEFAULT_LAYOUT: Layout = {
  sidebarWidth: 330,
  rightWidth: 560,
  profileHeight: 160,
  reviewHeight: 360,
  videoResultsHeight: 300,
  collapsedSections: [],
};

const LAYOUT_FIELDS: FieldGuards<Layout> = {
  sidebarWidth: isNumber,
  rightWidth: isNumber,
  profileHeight: isNumber,
  reviewHeight: isNumber,
  videoResultsHeight: isNumber,
  collapsedSections: arrayOf(isString),
};

const DIMENSION_LIMITS: Record<LayoutDimension, DimensionLimits> = {
  sidebarWidth: { minimum: 240, maximum: 640, isGrowingAgainstDrag: false },
  rightWidth: { minimum: 340, maximum: 1100, isGrowingAgainstDrag: true },
  profileHeight: { minimum: 90, maximum: 600, isGrowingAgainstDrag: false },
  reviewHeight: { minimum: 90, maximum: 800, isGrowingAgainstDrag: false },
  videoResultsHeight: {
    minimum: 120,
    maximum: 900,
    isGrowingAgainstDrag: true,
  },
};

/**
 * Keeps the pane sizes and the collapsed sections, remembered across sessions.
 */
export function useLayoutState(): LayoutState {
  const [layout, setLayout] = useStoredState<Layout>(
    "ovir-gui.layout",
    DEFAULT_LAYOUT,
    LAYOUT_FIELDS,
  );
  const resize = (dimension: LayoutDimension, delta: number) => {
    const limits = DIMENSION_LIMITS[dimension];
    setLayout((current) => ({
      ...current,
      [dimension]: clamp(
        current[dimension] + (limits.isGrowingAgainstDrag ? -delta : delta),
        limits.minimum,
        limits.maximum,
      ),
    }));
  };
  return {
    layout,
    isCollapsed: (section) => layout.collapsedSections.includes(section),
    toggleSection: (section) =>
      setLayout((current) => ({
        ...current,
        collapsedSections: current.collapsedSections.includes(section)
          ? current.collapsedSections.filter((entry) => entry !== section)
          : [...current.collapsedSections, section],
      })),
    splitterOf: (dimension) => ({
      size: layout[dimension],
      minimum: DIMENSION_LIMITS[dimension].minimum,
      maximum: DIMENSION_LIMITS[dimension].maximum,
      onResize: (delta) => resize(dimension, delta),
    }),
  };
}
