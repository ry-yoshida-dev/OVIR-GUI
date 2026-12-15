const NICE_STEPS = [1, 2, 5];

/**
 * Round axis values from 0 to the first one at or above the largest count, about as many as asked for and never
 * closer than one.
 */
export function countTicksOf(largest: number, targetCount: number): number[] {
  const top = Math.max(1, largest);
  const rough = top / targetCount;
  let magnitude = 1;
  while (magnitude * 10 <= rough) magnitude *= 10;
  const step = (NICE_STEPS.find((candidate) => candidate * magnitude >= rough) ?? 10) * magnitude;
  const stepCount = Math.ceil(top / step);
  return Array.from({ length: stepCount + 1 }, (_, index) => index * step);
}
