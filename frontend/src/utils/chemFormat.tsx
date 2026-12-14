import React from 'react';

/**
 * Renders chemical formulas and structural fragments with proper HTML subscripts.
 * Example: "C9H8O4" -> C₉H₈O₄, "CH3-C(=O)-" -> CH₃-C(=O)-, "CDCl3" -> CDCl₃
 */
export const ChemText: React.FC<{ text: string; className?: string }> = ({ text, className }) => {
  // Match element symbol or closing paren followed by digits (e.g. C9, H8, CH3, (CH3)2, CDCl3, D2O)
  const parts: React.ReactNode[] = [];
  const regex = /([A-Za-z)\]])(\d+)/g;
  let lastIndex = 0;
  let match: RegExpExecArray | null;
  let key = 0;

  while ((match = regex.exec(text)) !== null) {
    const start = match.index;
    const prefix = match[1];
    const digits = match[2];
    // Avoid subscripting things like "CASE-01" or "H-1" or "L4"
    if (start > lastIndex) {
      parts.push(text.slice(lastIndex, start));
    }
    const prevChar = start > 0 ? text[start - 1] : '';
    const isCodeLike = prefix === 'L' && prevChar === '';
    if (isCodeLike) {
      parts.push(prefix + digits);
    } else {
      parts.push(prefix);
      parts.push(
        <sub key={key++} className="text-[0.74em] leading-none align-baseline relative top-[0.22em]">
          {digits}
        </sub>
      );
    }
    lastIndex = regex.lastIndex;
  }

  if (lastIndex < text.length) {
    parts.push(text.slice(lastIndex));
  }

  return <span className={className}>{parts}</span>;
};
