import { readFileSync } from "node:fs";
import { pathToFileURL } from "node:url";
import { searchLines } from "../web/src/search.js";

function fixture(name) {
  return JSON.parse(readFileSync(new URL(`../fixtures/search/${name}.json`, import.meta.url), "utf8"));
}
export const queries = fixture("queries");
export const lines = fixture("pages").flatMap(({ id, lines }) =>
  lines.map((text, i) => ({ text, id: `${id}:${i + 1}` })),
);

// One candidate per source line keeps repeated lines independently addressable.
export function score(mode) {
  let first = 0, relevant = 0, negatives = 0;
  const tp = new Set(), fp = new Set();
  for (const { q, hits, miss } of queries) {
    const found = searchLines(lines, q, { mode, whole: true }).map(({ i }) => lines[i].id);
    first += Number(hits.includes(found[0]));
    relevant += hits.length;
    negatives += miss.length;
    for (const id of found) {
      if (hits.includes(id)) tp.add(q + ":" + id);
      else if (miss.includes(id)) fp.add(q + ":" + id);
      else throw Error(`Unexpected match for ${q} at ${id}`);
    }
  }
  return {first, relevant, negatives, tp, fp};
}

if (import.meta.url === pathToFileURL(process.argv[1]).href) {
  let previous;
  for (const mode of ["raw", "nfc", "digits"]) {
    const s = score(mode);
    const added = (field) => previous
      ? [...s[field]].filter((id) => !previous[field].has(id)).length
      : null;
    console.log(mode, {
      precisionAt1: [s.first, queries.length],
      recall: [s.tp.size, s.relevant],
      nearMissFPR: [s.fp.size, s.negatives],
      newHits: added("tp"),
      newFalsePositives: added("fp"),
    });
    previous = s;
  }
}

if (process.argv.includes("--ocr")) {
  for (const kind of ["ocr", "enhanced"]) {
    const pages = fixture("pages").map(({ id }) => ({
      id,
      text: readFileSync(new URL(`../exports/search/${id}.${kind}.txt`, import.meta.url), "utf8"),
    }));
    let relevant = 0, recovered = 0, extra = 0;
    for (const { q, hits } of queries) {
      const expected = new Set(hits.map((id) => id.split(":")[0]));
      const found = new Set(searchLines(pages, q, {mode:"digits", whole:true}).map(({i}) => pages[i].id));
      relevant += expected.size;
      for (const id of found) {
        if (expected.has(id)) recovered++;
        else extra++;
      }
    }
    console.log(kind, { pageRecall: [recovered, relevant], extraPages: extra });
  }
}
