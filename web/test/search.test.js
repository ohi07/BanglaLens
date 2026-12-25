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

test("formatSearchCount handles zero, singular, and plural results", () => {
  assert.equal(formatSearchCount(0), "No matching lines.");
  assert.equal(formatSearchCount(1), "1 matching line");
  assert.equal(formatSearchCount(5), "5 matching lines");
});
