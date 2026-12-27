import assert from "node:assert/strict";
import test from "node:test";
import { formatSearchCount, searchLines } from "../src/search.js";
import { lines, queries, score } from "../../scripts/search-benchmark.mjs";

const find = (text, query, options) =>
  searchLines([{ text }], query, options).map((hit) => hit.t);

test("canonical vowel variants work both ways without rewriting hits", () => {
  for (const [a, b] of [["কো", "কে\u09be"], ["কৌ", "কে\u09d7"]]) {
    assert.deepEqual(find(a, b), [a]);
    assert.deepEqual(find(b, a), [b]);
  }
});

test("exact lines and words precede partial matches across pages", () => {
  const pages = [{ text: "কাল\nকালো\nকোল\nকো।" }, { text: "কো\nকে\u09be" }];
  assert.deepEqual(searchLines(pages, "কো"), [
    { i: 1, t: "কো" }, { i: 1, t: "কে\u09be" },
    { i: 0, t: "কো।" }, { i: 0, t: "কোল" },
  ]);
  assert.deepEqual(searchLines(pages, "   "), []);
  assert.deepEqual(find("কোল", "কো", { whole: true }), []);
});

test("short queries cannot split marks, vowels or conjuncts", () => {
  for (const [base, marked] of [
    ["ড", "ড়"], ["ঢ", "ঢ়"], ["য", "য়"], ["র", "রং"],
    ["চা", "চাঁদ"], ["দু", "দুঃখ"], ["ক", "কো"],
    ["ক", "ক্ষ"], ["জ", "জ্ঞ"], ["ত", "ত্ত"],
  ]) assert.deepEqual(find(marked, base), []);
});

test("broken clusters and join controls remain distinct", () => {
  for (const [a, b] of [["ক","ষ"], ["জ","ঞ"], ["ত","ত"]]) {
    const joined = a + "্" + b;
    for (const gap of ["", " ", "্ ", "্\u200d", "্\u200c"]) {
      const other = a + gap + b;
      assert.deepEqual(find(joined, other), []);
      assert.deepEqual(find(other, joined), []);
      assert.deepEqual(find(other, other), [other]);
    }
  }
});

test("literal punctuation, English case, digit options and word boundaries", () => {
  assert.deepEqual(find("Book ২৫।", "book 25"), []);
  assert.deepEqual(find("Book ২৫।", "BOOK 25", {mode:"digits", whole:true}), ["Book ২৫।"]);
  assert.deepEqual(find("২৫০", "25", {mode:"digits", whole:true}), []);
  assert.deepEqual(find("X [a.*] Y", "[a.*]"), ["X [a.*] Y"]);
  assert.deepEqual(find("BOOK book\nBooks", " book ", {whole:true}), ["BOOK book"]);
  assert.deepEqual(find("০১২৩৪৫৬৭৮৯", "0123456789", { mode:"digits" }), ["০১২৩৪৫৬৭৮৯"]);
});

test("all labeled lines and near misses are checked in every mode", () => {
  const ids = new Set(lines.map(({id}) => id));
  assert.equal(ids.size, lines.length);
  for (const { hits, miss } of queries) {
    for (const id of [...hits, ...miss]) assert.ok(ids.has(id), id);
    assert.ok(hits.every((id) => !miss.includes(id)));
  }
  for (const [mode, expected] of [["raw",15],["nfc",22],["digits",25]]) {
    const result = score(mode);
    assert.equal(result.tp.size, expected);
    assert.equal(result.fp.size, 0);
    if (mode !== "raw") assert.equal(result.first, queries.length);
  }
});

test("NFC spans stay in the original text and point to the correct OCR boxes", async () => {
  const { readFileSync } = await import("node:fs");
  const page = JSON.parse(readFileSync(new URL("../../fixtures/search/span.json", import.meta.url)));
  assert.equal(page.text.normalize("NFC").indexOf("next"), 4);
  for (const { q, span, region } of page.queries) {
    const [hit] = searchLines([page], q, { details: true });
    assert.deepEqual(hit.spans, [span]);
    assert.deepEqual(hit.boxes, [page.regions[0][region].box]);
    assert.equal(hit.t.slice(...span).normalize("NFC"), q);
  }
  const [hit] = searchLines([{text:"🙂 কে\u09be কো"}], "কো", {details:true});
  assert.deepEqual(hit.spans, [[3,6],[7,9]]);
});

test("whole numbers respect ordinals, dates, IDs, percentages and decimals", () => {
  const opts = {mode:"digits", whole:true};
  for (const [raw, full, fragment] of [
    ["০.৫", "0.5", "5"], ["৫০%", "50%", "50"], ["১ম","1ম","1"],
    ["২য়","2য়","2"], ["২৫/১২/২০২৬","25/12/2026","12"],
    ["BL-১০৪২","bl-1042","1042"], ["১,২০০.০০","1,200.00","200"],
  ]) {
    assert.deepEqual(find(raw, full, opts), [raw]);
    assert.deepEqual(find(raw, fragment, opts), []);
  }
  assert.deepEqual(find("৪২৫।", "425", opts), ["৪২৫।"]);
  assert.deepEqual(find("বিশ্ববি-\nদ্যালয়", "বিশ্ববিদ্যালয়", opts), []);
});

test("formatSearchCount handles zero, singular, and plural results", () => {
  assert.equal(formatSearchCount(0), "No matching lines.");
  assert.equal(formatSearchCount(1), "1 matching line");
  assert.equal(formatSearchCount(5), "5 matching lines");
});

test("count each matching line once across pages", () => {
  const hits = searchLines([{ text: "কো কো\nকাল" }, { text: "কো" }], "কো", { details: true });
  assert.equal(formatSearchCount(hits.length), "2 matching lines");
  assert.equal(hits.find(hit => hit.i === 0).spans.length, 2);
});

test("a single Bengali mark can change meaning in either direction", () => {
  for (const pair of [["হাস", "হাঁস"], ["বাধা", "বাঁধা"], ["কাটা", "কাঁটা"]]) {
    for (const q of pair) {
      for (const mode of ["nfc", "digits"]) {
        for (const whole of [false, true]) {
          assert.deepEqual(find(pair.join("\n"), q, { mode, whole }), [q]);
        }
      }
    }
  }
});

test("canonical equivalents are exact and substrings are labelled", () => {
  const hits = searchLines([{ text: "কোল\nকো।\nকে\u09be" }], "কো", { details: true });
  assert.deepEqual(hits.map(h => h.label), ["Exact line", "Whole word", "Close match · partial"]);
});

test("literal words precede equivalent digits and partial hits across pages", () => {
  const pages = [{ text: "১২৩৪\n১২৩\nInvoice ১২৩" }, { text: "1234\n১২৩ 123\n123" }];
  const hits = searchLines(pages, "123", { mode: "digits", details: true });
  assert.deepEqual(hits.map(h => h.t), ["123", "১২৩ 123", "১২৩", "Invoice ১২৩", "1234", "১২৩৪"]);
  assert.equal(hits[1].label, "Whole word");
  assert.equal(hits[1].spans.length, 2);
  assert.equal(hits[2].label, "Close match · equivalent digits");
  assert.equal(hits[5].label, "Close match · partial with equivalent digits");
  assert.deepEqual(searchLines(pages, "১২৩", { mode: "digits", whole: true }).map(h => h.t),
    ["১২৩", "Invoice ১২৩", "১২৩ 123", "123"]);
});
