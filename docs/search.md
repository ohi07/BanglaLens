# Bengali search checks

Try searching for `কো` on the [reader page](../fixtures/search/pages.json). Lines 5 and 6 look alike but use different Unicode sequences. The two exact lines should appear first. The default partial search also finds `কোল`. Select **Whole words** to exclude it. Neither setting should match `কাল`.

BanglaLens compares lowercase NFC keys and keeps the visible OCR lines unchanged in the text view, clipboard, TXT and JSON text. The structured fields and summary still use normalized values. Search sees only the lines remaining after masking. These rules apply to the web app. PDF viewers provide their own search.

- Exact lines and whole words come first. With digit matching enabled, equivalent digits follow, then partial matches. Page order breaks ties. Each line takes the label of its strongest match and highlights all matching spans.
- **Close match** explains why the result appeared. For example, `কো` occurs inside `কোল`, and `123` can match `১২৩` with digit matching on. Canonically equivalent vowel spellings still count as exact matches.
- Partial matches must start and end at grapheme boundaries. Letters, combining marks, digits, underscores and join controls continue a word. The Bengali danda acts as punctuation.
- **Match ০–৯ and 0–9** lets a search for `425` find `৪২৫`. Keep it off when script differences matter, especially for identifiers. Turn on **Whole words** to exclude `৪২৫০`.
- There is no edit distance or global removal of vowels, dots, markers or join controls. Tests include split vowel signs, nukta, chandrabindu, anusvara, visarga, conjuncts, broken clusters, ZWJ and ZWNJ. Use a modern browser with Intl.Segmenter.

## Words one mark apart

[dalawhatumus](https://github.com/orgs/community/discussions/216424#discussioncomment-20765480) suggested testing words whose meanings change with a single mark. The search tests check both directions with and without whole words and digit matching. The chandrabindu stays significant.

| Without chandrabindu | With chandrabindu |
| --- | --- |
| হাস (laugh) | হাঁস (duck) |
| বাধা (obstacle) | বাঁধা (tied) |
| কাটা (cut) | কাঁটা (thorn) |

## Reproduce

After [native setup](../README.md#native-setup), run from the repository root with the virtual environment and TESSDATA_PREFIX active.

```sh
npm --prefix web test
node scripts/search-benchmark.mjs
python -m scripts.ocr_fixtures
node scripts/search-benchmark.mjs --ocr
```

The first two commands require only Node 24. The Python command renders four fictional pages into `exports/search/`, alongside UTF-8 references and OCR transcripts with enhancement off and on. The table uses the built-in invoice. The noisy page uses a brightness gradient, Gaussian noise and seed 42. Redaction is disabled only in this measurement on synthetic inputs. Never add a real document or personal data to the fixtures.

## Search on reference text

The [query labels](../fixtures/search/queries.json) identify lines by page name and one-based line number. All three comparisons use whole words, case-insensitive matching and identical ranking. The relevance labels deliberately include cross-script digit matches to measure what the optional setting recovers.

| Comparison | Precision@1 | Line recall | Near-miss false positives | Added hits | Added false positives |
| --- | ---: | ---: | ---: | ---: | ---: |
| Raw | 14/17 | 15/25 | 0/27 | — | — |
| NFC | 17/17 | 22/25 | 0/27 | 7 | 0 |
| NFC and equivalent digits | 17/17 | 25/25 | 0/27 | 3 | 0 |

Precision@1 counts queries whose first result is relevant. Empty results count as misses. Recall counts retrieved query–line pairs. The false-positive rate uses the 27 explicitly labeled near misses. Any unlisted hit fails the benchmark. The last two columns compare each row to the preceding row.

## OCR and retrieval on rendered pages

Local reference run with Tesseract 5.5.0, the project's pinned Bengali model and Node 24.24.0. Results can vary with fonts, OCR versions and rendering libraries.

| Page | CER | WER | Enhanced CER | Enhanced WER |
| --- | ---: | ---: | ---: | ---: |
| Reader | 1.75% | 7.14% | 1.75% | 7.14% |
| Noisy scan | 156.67% | 280.00% | 5.00% | 20.00% |
| Invoice with table | 0.00% | 0.00% | 0.00% | 0.00% |
| Mixed scripts | 7.89% | 16.67% | 6.58% | 16.67% |

Character and word error rates use edit distance after NFC and whitespace normalization. Characters are Unicode code points. Insertions can push errors above 100% when OCR turns noise into extra words.

Whole-word search with digit equivalence retrieved 10/18 expected query–page pairs on unenhanced OCR and 16/18 with enhancement. Neither run returned an extra page. We count a page once per query because OCR may change line breaks. A hit elsewhere on a page can hide a missed occurrence. For example, the reader lost the nasal mark in `চাঁদ`, and the mixed page read `425।` as `4251`. These four pages are regression examples. Accuracy on real documents remains unmeasured.

## Which matches changed?

Digit equivalence recovered exactly three pairs after NFC. The query `425` found `রসিদ ৪২৫।`, `Book 25` found `বই Book ২৫`, and `A৭` found `কোড A7`. Whole words now excludes numeric fragments inside decimals, grouped amounts, percentages, dates and hyphenated IDs. For example, search for the full `১,২০০.০০` or switch off Whole words to find `২০০`. Lines remain separate, so a word split across two lines still needs separate searches.

## Count matching lines

Search the built-in Invoice for `0`. The total counts matching lines across all pages. In this example `300` has two highlighted zeros but contributes one line.

![Five matching lines on the sample invoice](search-count.png)

## Check highlight positions

![Decomposed Bengali followed by punctuation and the word next](../fixtures/search/span.png)

The [controlled example](../fixtures/search/span.json) uses three code units for কো. NFC reduces that to two. The UI maps each normalized grapheme boundary back to the original line before highlighting. The half-open UTF-16 spans are [0, 3) for কো and [5, 9) for next. Each page's `regions` array follows visible lines in order. Each region has a start, an exclusive end and a pixel box [left, top, right, bottom]. An engine that returns one box per line can only highlight the full line in the preview. Masked words have no regions.

The [browser check](../scripts/check_browser.py) runs a live invoice and replays fixed OCR for the example to verify both boxes even if the installed OCR engine composes the characters. Thanks to [Pranav Kashyap](https://github.com/orgs/community/discussions/216424#discussioncomment-20732046) for the example.

[RAVIxTREME](https://github.com/orgs/community/discussions/216424#discussioncomment-20765121) suggested checking the clipboard alongside exports. In Chromium, the test selects each highlighted word and copies it with the keyboard. Searching for `\u0995\u09cb` must copy the original `\u0995\u09c7\u09be`. It repeats both searches with digit matching off, on and off again in the same document, checks **Copy page text**, then reads the downloaded TXT and JSON back. NFC stays enabled throughout. The test uses a fictional document and overwrites the browser clipboard.

[trippiez](https://github.com/orgs/community/discussions/216424#discussioncomment-20747733) suggested switching digit matching off, on and off again without reopening the document. The browser test keeps the query `123` fixed. It checks that `Invoice ১২৩` appears only in the middle step, `Invoice 123` always matches and `Invoice 124` never does. It then compares both TXT and JSON downloads with the original lines, including the original digits.

## Additional scan checks

Run `python -m scripts.scan_checks` for the synthetic cases. On a 4° tilted invoice, enhancement corrected the angle by −4° and reduced CER from 20.92% to 0% and WER from 30% to 0%. The faded invoice and split lines had zero transcription errors in both modes. Preserving the line break counts as correct transcription even though search cannot join the fragments.

For a separate check, download [BengaliAI's public screenshot](https://github.com/BengaliAI/bbocr/blob/HEAD/tests/page.png) as page.png. The script verifies its checksum and uses only the paragraph at pixels (0, 143) to (675, 258). No screenshot is bundled.

```sh
python -m scripts.scan_checks --public-page page.png
node scripts/check-public.mjs
```

Whole-word search found 0 of 10 selected terms without enhancement and 4 of 10 with it (আলাপ, নাটক, পৃথিবীর, গবেষক). This small, low-resolution screenshot exposes an OCR limitation. It measures presence of selected words, not overall accuracy, and is excluded from the synthetic benchmark.

## Add a case

Add a fictional line to [pages.json](../fixtures/search/pages.json) and label both positive and similar negative examples in queries.json. Keep existing line numbers stable. If you change the invoice, update its renderer in backend/sample.py. Run both benchmarks, check what changed and update the expected counts in web/test/search.test.js after reviewing each new hit.

The test design draws on [sahilrajput29’s suggestions in GitHub Community](https://github.com/orgs/community/discussions/216424#discussioncomment-20727842).
