import React from "react";

interface Props {
  content: string;
}

const NUMERIC_CELL_RE = /^[~≈+\-−]?[₹\d.,\s/%×x\-–—]+[gkmcl%]?$/i;

function isTableSeparator(line: string): boolean {
  const trimmed = line.trim();
  if (!trimmed.includes("|")) return false;
  const cells = splitTableRow(trimmed);
  return cells.length > 0 && cells.every((c) => /^:?-{2,}:?$/.test(c.trim()));
}

function splitTableRow(line: string): string[] {
  let raw = line.trim();
  if (raw.startsWith("|")) raw = raw.slice(1);
  if (raw.endsWith("|")) raw = raw.slice(0, -1);
  return raw.split("|").map((c) => c.trim());
}

/**
 * Pure-React inline parser supporting **bold**, *italic*, and `code`.
 * Zero dangerouslySetInnerHTML (100% XSS-safe).
 */
function renderInline(text: string, keyPrefix: string, accentBold = false): React.ReactNode[] {
  const nodes: React.ReactNode[] = [];
  const pattern = /(\*\*[^*]+\*\*|`[^`]+`|\*[^*\n]+\*)/g;
  let lastIndex = 0;
  let match: RegExpExecArray | null;
  let partIdx = 0;

  while ((match = pattern.exec(text)) !== null) {
    if (match.index > lastIndex) {
      nodes.push(text.slice(lastIndex, match.index));
    }
    const token = match[0];
    const key = `${keyPrefix}-${partIdx++}`;
    if (token.startsWith("**") && token.endsWith("**")) {
      nodes.push(
        <strong
          key={key}
          className={accentBold ? "font-semibold text-ember" : "font-semibold text-ink"}
        >
          {token.slice(2, -2)}
        </strong>
      );
    } else if (token.startsWith("`") && token.endsWith("`")) {
      nodes.push(
        <code
          key={key}
          className="rounded bg-surface px-1.5 py-0.5 font-mono text-[11px] text-champagne"
        >
          {token.slice(1, -1)}
        </code>
      );
    } else if (token.startsWith("*") && token.endsWith("*")) {
      nodes.push(
        <em key={key} className="italic text-ink-muted">
          {token.slice(1, -1)}
        </em>
      );
    }
    lastIndex = match.index + token.length;
  }

  if (lastIndex < text.length) {
    nodes.push(text.slice(lastIndex));
  }
  return nodes;
}

type Block =
  | { type: "table"; headers: string[]; rows: string[][] }
  | { type: "heading"; text: string }
  | { type: "ul"; items: string[] }
  | { type: "ol"; items: string[] }
  | { type: "footnote"; text: string }
  | { type: "paragraph"; text: string };

function parseBlocks(markdown: string): Block[] {
  const lines = markdown.replace(/\r\n/g, "\n").split("\n");
  const blocks: Block[] = [];
  let i = 0;

  while (i < lines.length) {
    const trimmed = lines[i].trim();
    if (!trimmed) {
      i += 1;
      continue;
    }

    // Pipe table: header row + separator row + 0+ body rows
    if (trimmed.includes("|") && i + 1 < lines.length && isTableSeparator(lines[i + 1])) {
      const headers = splitTableRow(trimmed);
      i += 2;
      const rows: string[][] = [];
      while (i < lines.length && lines[i].trim().includes("|") && lines[i].trim() !== "") {
        rows.push(splitTableRow(lines[i]));
        i += 1;
      }
      blocks.push({ type: "table", headers, rows });
      continue;
    }

    // Markdown heading (# ... / ## ... / ### ...)
    const mdHeading = trimmed.match(/^#{1,4}\s+(.+)$/);
    if (mdHeading) {
      blocks.push({ type: "heading", text: mdHeading[1].trim() });
      i += 1;
      continue;
    }

    // Standalone bold line treated as a clean section heading (e.g., **Three practical notes**)
    if (/^\*\*[^*]+\*\*$/.test(trimmed)) {
      blocks.push({ type: "heading", text: trimmed.slice(2, -2).trim() });
      i += 1;
      continue;
    }

    // Bullet list
    if (/^[-•*]\s+/.test(trimmed)) {
      const items: string[] = [];
      while (i < lines.length && /^[-•*]\s+/.test(lines[i].trim())) {
        items.push(lines[i].trim().replace(/^[-•*]\s+/, ""));
        i += 1;
      }
      blocks.push({ type: "ul", items });
      continue;
    }

    // Numbered list
    if (/^\d+\.\s+/.test(trimmed)) {
      const items: string[] = [];
      while (i < lines.length && /^\d+\.\s+/.test(lines[i].trim())) {
        items.push(lines[i].trim().replace(/^\d+\.\s+/, ""));
        i += 1;
      }
      blocks.push({ type: "ol", items });
      continue;
    }

    // Paragraph (gather contiguous non-special lines)
    const paraLines: string[] = [];
    while (i < lines.length) {
      const cur = lines[i].trim();
      if (!cur) break;
      if (paraLines.length > 0) {
        if (
          /^#{1,4}\s+/.test(cur) ||
          /^\*\*[^*]+\*\*$/.test(cur) ||
          /^[-•*]\s+/.test(cur) ||
          /^\d+\.\s+/.test(cur) ||
          (cur.includes("|") && i + 1 < lines.length && isTableSeparator(lines[i + 1]))
        ) {
          break;
        }
      }
      paraLines.push(cur);
      i += 1;
    }
    const joined = paraLines.join(" ").trim();
    if (/^\*[^*][\s\S]*\*$/.test(joined)) {
      blocks.push({ type: "footnote", text: joined.slice(1, -1).trim() });
    } else {
      blocks.push({ type: "paragraph", text: joined });
    }
  }

  return blocks;
}

export const SimpleMarkdown: React.FC<Props> = ({ content }) => {
  const blocks = parseBlocks(content);
  let sawFirstParagraph = false;

  return (
    <div className="space-y-3.5 text-[13px] leading-relaxed text-ink">
      {blocks.map((block, idx) => {
        const key = `blk-${idx}`;

        if (block.type === "table") {
          return (
            <div
              key={key}
              className="overflow-x-auto rounded-lg border border-hairline bg-canvas/70"
            >
              <table className="w-full min-w-[440px] border-collapse text-left text-xs">
                <thead>
                  <tr className="border-b border-hairline bg-surface">
                    {block.headers.map((h, hi) => (
                      <th
                        key={`${key}-h-${hi}`}
                        className={`px-3 py-2 text-[10px] font-semibold uppercase tracking-wider text-ink-muted ${
                          hi === 0 ? "text-left" : "text-right"
                        }`}
                      >
                        {renderInline(h, `${key}-th-${hi}`)}
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody className="divide-y divide-hairline">
                  {block.rows.map((row, ri) => (
                    <tr key={`${key}-r-${ri}`} className="transition-colors hover:bg-surface/45">
                      {row.map((cell, ci) => {
                        const plain = cell.replace(/\*\*/g, "").trim();
                        const isNumeric = ci > 0 && NUMERIC_CELL_RE.test(plain);
                        const hasHighlight = /\*\*[^*]+\*\*/.test(cell);
                        return (
                          <td
                            key={`${key}-r-${ri}-c-${ci}`}
                            className={`px-3 py-2 align-top ${
                              ci === 0
                                ? "font-medium text-ink"
                                : isNumeric
                                ? "text-right tabular-nums text-ink"
                                : "text-right tabular-nums text-ink-muted"
                            } ${hasHighlight ? "bg-ember/[0.06]" : ""}`}
                          >
                            {renderInline(cell, `${key}-td-${ri}-${ci}`, true)}
                          </td>
                        );
                      })}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          );
        }

        if (block.type === "heading") {
          return (
            <h4
              key={key}
              className="pt-1 text-[13px] font-semibold tracking-tight text-ink"
            >
              {renderInline(block.text, key)}
            </h4>
          );
        }

        if (block.type === "ul") {
          return (
            <ul key={key} className="space-y-1.5 pl-0.5">
              {block.items.map((item, ii) => (
                <li key={`${key}-li-${ii}`} className="flex items-start gap-2.5 text-xs leading-relaxed text-ink">
                  <span
                    className="mt-[7px] h-1.5 w-1.5 shrink-0 rounded-full bg-ember/75"
                    aria-hidden="true"
                  />
                  <span>{renderInline(item, `${key}-li-${ii}`)}</span>
                </li>
              ))}
            </ul>
          );
        }

        if (block.type === "ol") {
          return (
            <ol key={key} className="space-y-1.5 pl-0.5">
              {block.items.map((item, ii) => (
                <li key={`${key}-ol-${ii}`} className="flex items-start gap-2.5 text-xs leading-relaxed text-ink">
                  <span className="mt-0.5 w-4 shrink-0 text-[11px] font-semibold text-ember tabular-nums">
                    {ii + 1}.
                  </span>
                  <span>{renderInline(item, `${key}-ol-${ii}`)}</span>
                </li>
              ))}
            </ol>
          );
        }

        if (block.type === "footnote") {
          return (
            <p
              key={key}
              className="border-t border-hairline pt-2.5 text-[11px] italic leading-relaxed text-ink-muted"
            >
              {renderInline(block.text, key)}
            </p>
          );
        }

        // First paragraph acts as a calm ember-accented verdict callout
        if (!sawFirstParagraph) {
          sawFirstParagraph = true;
          return (
            <div
              key={key}
              className="rounded-r-lg border-l-2 border-ember bg-surface/65 px-3.5 py-2.5 text-[13px] leading-relaxed text-ink"
            >
              {renderInline(block.text, key)}
            </div>
          );
        }

        return (
          <p key={key} className="text-xs leading-relaxed text-ink">
            {renderInline(block.text, key)}
          </p>
        );
      })}
    </div>
  );
};
