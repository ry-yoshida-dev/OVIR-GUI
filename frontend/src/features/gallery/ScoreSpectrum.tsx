import type { ReactNode } from "react";
import type { RankedScore } from "@/api/types";
import { clamp } from "@/domain/numbers";

interface ScoreSpectrumProps {
  readonly scores: readonly RankedScore[];
  readonly colorOf: (className: string) => string;
}

export function ScoreSpectrum({ scores, colorOf }: ScoreSpectrumProps): ReactNode {
  if (scores.length === 0) return null;
  return (
    <div className="score-spectrum" aria-hidden="true">
      {scores.map((score, rank) => (
        <span
          key={score.class_name}
          className={rank === 0 ? "score-spectrum-bar leader" : "score-spectrum-bar"}
          style={{
            height: `${clamp(score.score, 0, 1) * 100}%`,
            background: colorOf(score.class_name),
          }}
        />
      ))}
    </div>
  );
}
