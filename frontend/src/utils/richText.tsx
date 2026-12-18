import React from 'react';

/**
 * Minimal, injection-safe rendering of the Markdown the tutor (LLM or rule engine) emits:
 * **bold**, `code` and "#"-headings. Everything else stays plain text with its line breaks
 * (the container keeps whitespace-pre-wrap). No HTML is ever interpreted.
 *
 * Chemical subscripts are deliberately not applied: replies may contain SMILES
 * (e.g. c1ccccc1), where "c1" is a ring label, not a count.
 */
const INLINE = /(\*\*[^*\n]+\*\*|`[^`\n]+`)/g;

function inline(text: string, keyBase: string): React.ReactNode[] {
  return text.split(INLINE).map((part, i) => {
    if (part.startsWith('**') && part.endsWith('**') && part.length > 4) {
      return (
        <strong key={`${keyBase}-${i}`} className="font-semibold text-white">
          {part.slice(2, -2)}
        </strong>
      );
    }
    if (part.startsWith('`') && part.endsWith('`') && part.length > 2) {
      return (
        <code key={`${keyBase}-${i}`} className="rounded bg-slate-950/70 px-1 py-px font-mono text-[0.92em] text-cyan-200">
          {part.slice(1, -1)}
        </code>
      );
    }
    return part;
  });
}

export const RichText: React.FC<{ text: string }> = ({ text }) => {
  const lines = text.split('\n');
  return (
    <>
      {lines.map((line, i) => {
        const heading = /^#{1,6}\s+(.*)$/.exec(line);
        const body = heading ? (
          <strong className="font-semibold text-white">{inline(heading[1], `h${i}`)}</strong>
        ) : (
          inline(line, `l${i}`)
        );
        return (
          <React.Fragment key={i}>
            {body}
            {i < lines.length - 1 && '\n'}
          </React.Fragment>
        );
      })}
    </>
  );
};
