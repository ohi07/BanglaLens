import { readFileSync } from "node:fs";
import { searchLines } from "../web/src/search.js";

// Manually selected visible words from the public crop, before inspecting OCR.
const probes = ["ক্লাসরুম", "আলাপ", "নাটক", "ভাষায়", "পৃথিবীর", "গবেষক", "রেকর্ডিং", "Distribution", "Speech", "Recognition"];
for (const mode of [0, 1]) {
  const text = readFileSync(`exports/search/public-${mode}.txt`, "utf8");
  const misses = probes.filter((q) => !searchLines([{ text }], q, { whole: true }).length);
  console.log({ enhanced: Boolean(mode), found: probes.length - misses.length, misses });
}
