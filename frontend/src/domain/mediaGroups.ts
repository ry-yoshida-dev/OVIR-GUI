import type { MediaEntry, MediaKindValue } from "@/api/types";

export type MediaSectionName = "image-media" | "video-media";

export interface MediaGroup {
  readonly kind: MediaKindValue;
  readonly label: string;
  readonly section: MediaSectionName;
  readonly entries: readonly MediaEntry[];
}

const GROUP_ORDER: { kind: MediaKindValue; label: string; section: MediaSectionName }[] = [
  { kind: "image", label: "Images", section: "image-media" },
  { kind: "video", label: "Videos", section: "video-media" },
];

export function groupMedia(media: readonly MediaEntry[]): MediaGroup[] {
  return GROUP_ORDER.map(({ kind, label, section }) => ({
    kind,
    label,
    section,
    entries: media.filter((entry) => entry.kind === kind),
  })).filter((group) => group.entries.length > 0);
}

export function orderMedia(media: readonly MediaEntry[]): MediaEntry[] {
  return groupMedia(media).flatMap((group) => group.entries);
}
