export interface GalleryLayout {
  readonly columnCount: number;
  readonly tileHeight: number;
  // From the top of one row of tiles to the top of the next.
  readonly rowPitch: number;
}

// The grid itself is laid out by `.gallery-grid` and `.gallery-tile`, whose sizes these repeat.
const SMALLEST_TILE_WIDTH = 168;
const GAP = 10;
const TILE_ASPECT = 4 / 3;

/**
 * How the tiles of a gallery fall into rows on a grid of the given width.
 */
export function galleryLayoutOf(gridWidth: number): GalleryLayout {
  const columnCount = Math.max(1, Math.floor((gridWidth + GAP) / (SMALLEST_TILE_WIDTH + GAP)));
  const tileWidth = Math.max(SMALLEST_TILE_WIDTH, (gridWidth - GAP * (columnCount - 1)) / columnCount);
  const tileHeight = tileWidth / TILE_ASPECT;
  return { columnCount, tileHeight, rowPitch: tileHeight + GAP };
}

export function galleryRowCountOf(tileCount: number, { columnCount }: GalleryLayout): number {
  return Math.ceil(tileCount / columnCount);
}

/**
 * Height of a grid holding the given number of rows, without a gap after the last.
 */
export function galleryGridHeightOf(rowCount: number, { rowPitch }: GalleryLayout): number {
  return Math.max(0, rowCount * rowPitch - GAP);
}
