// Search keys are disposable. Always return the original, already masked line.
function key(text, mode) {
  const lower = text.toLowerCase();
  if (mode === "raw") return lower;
  const nfc = lower.normalize("NFC");
  return mode === "digits"
    ? nfc.replace(/[০-৯]/gu, (digit) => String(digit.charCodeAt(0) - 0x09e6))
    : nfc;
}

const wordEnd = /[\p{L}\p{M}\p{N}_\u200c\u200d]$/u;
const wordStart = /^[\p{L}\p{M}\p{N}_\u200c\u200d]/u;
const graphemes = new Intl.Segmenter("bn", { granularity: "grapheme" });

// UTF-16 offsets are line-local, just like String.slice and DOM text ranges.
function boundaries(raw, mode) {
  const offsets = new Map([[0, 0]]);
  let position = 0;
  for (const { segment, index } of graphemes.segment(raw)) {
    position += key(segment, mode).length;
    offsets.set(position, index + segment.length);
  }
  return offsets;
}

function isWhole(left, needle, right) {
  if (wordEnd.test(left) || wordStart.test(right)) return false;
  // A period or slash between numbers belongs to a decimal or date.
  if (/^\p{Nd}/u.test(needle) && /\p{Nd}[.,/:-]$/u.test(left)) return false;
  if (/\p{Nd}$/u.test(needle) && /^(?:[.,/:-]\p{Nd}|[%٪])/u.test(right))
    return false;
  // Keep identifiers such as BL-1042 together.
  if (/[\p{L}\p{N}]-$/u.test(left) || /^-[\p{L}\p{N}]/u.test(right)) return false;
  return true;
}

export function searchLines(pages, query, { mode = "nfc", whole = false, details = false } = {}) {
  const needle = key(query.trim(), mode);
  if (!needle) return [];
  const buckets = [[], [], []];
  pages.forEach(({ text, regions }, i) => {
    text.split("\n").forEach((t, row) => {
      const line = key(t, mode);
      let at = line.indexOf(needle);
      if (at < 0) return;
      const offsets = boundaries(t, mode);
      const spans = [];
      let score = line.trim() === needle ? 0 : 2;
      while (at >= 0) {
        const end = at + needle.length;
        const token = isWhole(line.slice(0, at), needle, line.slice(end));
        if (offsets.has(at) && offsets.has(end) && (token || !whole)) {
          if (token) score = Math.min(score, 1);
          spans.push([offsets.get(at), offsets.get(end)]);
          at = line.indexOf(needle, end);
        } else {
          at = line.indexOf(needle, at + 1);
        }
      }
      if (!spans.length) return;
      const hit = { i, t };
      if (details) {
        const boxes = (regions?.[row] ?? [])
          .filter(({ start, end }) => spans.some(([a, b]) => start < b && end > a))
          .map(({ box }) => box);
        Object.assign(hit, { row, spans, boxes });
      }
      buckets[score].push(hit);
    });
  });
  return buckets.flat();
}

export function formatSearchCount(count) {
  if (count === 0) return "No matching lines.";
  return count === 1 ? "1 matching line" : `${count} matching lines`;
}
