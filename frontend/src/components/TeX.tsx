import type { ReactElement } from "react";
import katex from "katex";
import "katex/dist/katex.min.css";
import "./TeX.css";

interface TeXProps {
  readonly expression: string;
}

/**
 * Inline formula typeset from a TeX expression written in the code.
 */
export function TeX({ expression }: TeXProps): ReactElement {
  return (
    <span
      className="tex"
      dangerouslySetInnerHTML={{ __html: katex.renderToString(expression, { throwOnError: false, output: "html" }) }}
    />
  );
}
