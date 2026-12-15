/**
 * SVG path of closed polygons, each given as x and y of its points in turn.
 */
export function polygonPathOf(polygons: readonly (readonly number[])[]): string {
  return polygons
    .map((flat) => {
      const points: string[] = [];
      for (let index = 0; index + 1 < flat.length; index += 2) points.push(`${flat[index]},${flat[index + 1]}`);
      return points.length > 0 ? `M${points.join("L")}Z` : "";
    })
    .join("");
}
