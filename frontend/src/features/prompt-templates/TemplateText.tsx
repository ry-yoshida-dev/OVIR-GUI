import type { ReactElement } from "react";
import { wordsOf } from "@/domain/textTemplate";

interface TemplateTextProps {
  readonly template: string;
}

/**
 * A template read as a sentence, with a fixed mark where the prompt goes.
 */
export function TemplateText({ template }: TemplateTextProps): ReactElement {
  const { before, after } = wordsOf(template);
  return (
    <span className="template-text">
      {before}
      <span className="template-slot">prompt</span>
      {after}
    </span>
  );
}
