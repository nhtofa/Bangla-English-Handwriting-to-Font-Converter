# Duplex Script Starter

`starter.ttf` is a static, renamed derivative of **Noto Sans Bengali** by the Noto Project Authors. Its outlines and shaping rules are distributed under the [SIL Open Font License 1.1](./OFL.txt). Original copyright and design credits are retained in the font. The supplied license notice credits the authors in 2022; the upstream font's own copyright record says 2025. Both notices are preserved verbatim. Exports retain the complete license and attribution in their name tables.

## Public inputs and reproducibility

Google Fonts [`ofl/notosansbengali` at `659809eda7ec80537c26fcc286990c183a71dab0`](https://github.com/google/fonts/tree/659809eda7ec80537c26fcc286990c183a71dab0/ofl/notosansbengali):

| File | SHA-256 |
| --- | --- |
| `NotoSansBengali[wdth,wght].ttf` (upstream) | `dcd42978094e584a849c84a51450eeac40c8826057d566ea6d4b9627a403a05a` |
| `OFL.txt` (upstream; unmodified) | `754f0e221aa7d5a915489f3bf1f20fe53ddc35ab2834a4d91656d78f9622de70` |
| `starter.ttf` (static output) | `513d6075175fecba7278ca7dc134fb69f9495ac8aeb4045a3cbf634d78b79bc0` |
| `targets.json` (selector output) | `96a813e0ca367dcfb660162fbbbf2f1ffe33b673533a4da6bf2ce1d2b89746cc` |

From the repository root, run `python scripts/build_starter.py` with `fonttools==4.69.1` and `uharfbuzz==0.57.0`. It fetches exactly the two public files via HTTPS, verifies their hashes, pins `wdth=100,wght=400`, preserves the source timestamp, renames the instance, embeds the license and builds the selector. No handwriting samples or other inputs are used. The web runtime does not access Google Fonts. To test, use `python qa/engine_test.py` in the same environment with Pillow (FreeType + RAQM) and Node on PATH.

## Editing contract

`import {buildTTF} from './engine.mjs'` (from `web/`). `buildTTF(templateBytes, familyName, edits)` synchronously returns a new `Uint8Array`; input bytes are not modified. Supply this bundled `starter.ttf`, not an arbitrary uploaded font. Each edit is `{id, contours}` where `id` is a unique nonzero glyph index and each contour is an array of finite `[x,y]` points in image coordinates (y down). Contours are implicitly closed; outer rings have positive shoelace area, holes negative. Rings must describe actual filled outlines, not pen centerlines. Keep rings simple and holes inside their outer ring. The engine fits both axes to the original glyph bounds independently; this preserves bearings, anchor coordinates and alignment with neighboring glyphs, but may stretch a differently proportioned trace. The starter's composite references use translation only. Replacing a component also changes every glyph that references it, by design.

Supply at least one edit. A ring needs three points and nonzero area at font resolution; a glyph can have at most 32,767 contours and 65,535 points, subject also to the TrueType limits of composites that use it. Use a distinct new family (trimmed, 1–80 UTF-16 code units, letters or digits required, no controls or donor name “Noto”). Errors are thrown synchronously with a human-readable message.

The static font has **730 glyphs and 444 mapped Unicode code points**. The selector offers **201 distinct glyph IDs**: 94 printable English/ASCII characters and 107 Bengali entries, including 14 conjuncts. Each entry shapes to exactly one glyph in HarfBuzz when automatic dotted-circle insertion is disabled. Labels for combining marks add `◌` for display only. Split vowels and multi-glyph conjuncts are not offered as a single editable slot; normal typing still uses the complete preserved shaping tables. Contextual forms, other aliases and unsampled glyphs keep their original routing.
