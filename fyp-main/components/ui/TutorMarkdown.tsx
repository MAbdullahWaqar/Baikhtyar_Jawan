"use client";

import ReactMarkdown from "react-markdown";

/**
 * Renders tutor answers. react-markdown does not draw tables on its own, and the
 * tutor often answers with one, so tables are detected here and drawn as real tables.
 */
type Block = { type: "md"; text: string } | { type: "table"; head: string[]; rows: string[][] };

const isRow = (line: string) => /^\s*\|.*\|\s*$/.test(line);
const isSeparator = (line: string) => /^\s*\|?\s*:?-{2,}:?\s*(\|\s*:?-{2,}:?\s*)*\|?\s*$/.test(line);
const cells = (line: string) =>
  line.trim().replace(/^\|/, "").replace(/\|$/, "").split("|").map((c) => c.trim());

function toBlocks(text: string): Block[] {
  const lines = text.split("\n");
  const blocks: Block[] = [];
  let buffer: string[] = [];
  const flush = () => {
    if (buffer.length) {
      blocks.push({ type: "md", text: buffer.join("\n") });
      buffer = [];
    }
  };
  for (let i = 0; i < lines.length; i++) {
    if (isRow(lines[i]) && i + 1 < lines.length && isSeparator(lines[i + 1])) {
      flush();
      const head = cells(lines[i]);
      const rows: string[][] = [];
      i += 2;
      while (i < lines.length && isRow(lines[i])) {
        rows.push(cells(lines[i]));
        i++;
      }
      i--;
      blocks.push({ type: "table", head, rows });
    } else {
      buffer.push(lines[i]);
    }
  }
  flush();
  return blocks;
}

const inline = { p: ({ children }: { children?: React.ReactNode }) => <>{children}</> };

export default function TutorMarkdown({ children, className = "" }: { children: string; className?: string }) {
  return (
    <div className={`tutor-prose ${className}`}>
      {toBlocks(children).map((block, i) =>
        block.type === "md" ? (
          <ReactMarkdown key={i}>{block.text}</ReactMarkdown>
        ) : (
          <div key={i} className="overflow-x-auto">
            <table>
              <thead>
                <tr>
                  {block.head.map((h, j) => (
                    <th key={j}><ReactMarkdown components={inline}>{h}</ReactMarkdown></th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {block.rows.map((row, r) => (
                  <tr key={r}>
                    {row.map((c, j) => (
                      <td key={j}><ReactMarkdown components={inline}>{c}</ReactMarkdown></td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )
      )}
    </div>
  );
}
