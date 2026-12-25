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

function rank(line, query, whole) {
  if (line.trim() === query) return 0;
  let partial = false;
  let segments;
  for (let at = line.indexOf(query); at >= 0; at = line.indexOf(query, at + 1)) {
    const end = at + query.length;
    if (!wordEnd.test(line.slice(0, at)) && !wordStart.test(line.slice(end)))
      return 1;
    if (whole || partial) continue;
    // Don't match just the base of a vowel, nukta or conjunct cluster.
    segments ??= graphemes.segment(line);
    partial = segments.containing(at).index === at &&
      (end === line.length || segments.containing(end).index === end);
  }
  return partial ? 2 : -1;
}

export function searchLines(pages, query, { mode = "nfc", whole = false } = {}) {
  const needle = key(query.trim(), mode);
  if (!needle) return [];
  const buckets = [[], [], []];
  pages.forEach(({ text }, i) => {
    for (const t of text.split("\n")) {
      const score = rank(key(t, mode), needle, whole);
      if (score >= 0) buckets[score].push({ i, t });
    }
  });
  return buckets.flat();
}

export function formatSearchCount(count) {
  if (count === 0) return "No matching lines.";
  return count === 1 ? "1 matching line" : `${count} matching lines`;
}
