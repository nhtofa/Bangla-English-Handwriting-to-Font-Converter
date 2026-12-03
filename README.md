# Bangla English Handwriting to Font Converter

Draw **ক** and **A** in your own hand, then type with both in the same font. Lipi Lab turns individual letter drawings or cropped images into an installable **TrueType (.ttf)** file. Your handwriting stays in your browser.

**[Open the font studio →](https://nhtofa.github.io/Bangla-English-Handwriting-to-Font-Converter/studio.html)**　·　[Try the finished Bengali specimen](https://nhtofa.github.io/Bangla-English-Handwriting-to-Font-Converter/#specimen)　·　[বাংলা নির্দেশিকা](docs/বাংলা.md)

![From pen to type. The Bengali word কলম, meaning pen, set in Boichitro Notebook Hand 2.](docs/images/cover.png)

## Make your first font

1. **Choose a glyph.** In the [studio](https://nhtofa.github.io/Bangla-English-Handwriting-to-Font-Converter/studio.html), select **Bangla → ক**. Draw it with a finger, pen or mouse, or import a tightly cropped PNG, JPEG or WebP. Keep the whole letter and its dots; leave out ruled lines and neighboring letters.
2. **Save it, then add another.** Select **Save glyph**. Switch to **English → A**, draw or import it, and save again. You can export after just one saved letter; you don’t have to fill the alphabet.
3. **Name, export and type.** Give the family a distinct name, such as `Riverbank Hand`. Select **Download .ttf**, then type `কাগজ · A page` in the preview. Export before closing or reloading the tab; the studio does not keep a project history.

**What changes when you draw a letter?** Most letters you skip keep their starter shapes. Some share parts: draw **অ** and leave **আ** alone, and **আ** will use your handwritten **অ**. In contrast, **ক্ষ** has its own drawing slot; editing **ক** does not redraw it.

The selector offers **107 Bangla targets** (including 14 conjuncts) and **94 English/ASCII targets**. The font keeps the starter’s rules for joining letters and positioning marks, including forms the editor does not list. The studio edits individual glyphs; it isn’t whole-page OCR or a Bengali keyboard.

<details>
<summary>See the workbench with a saved letter</summary>

![Font Studio after drawing and saving a sample A: the pad, saved glyph, family name and TTF download are visible.](docs/images/studio.png)

</details>

## Prefer a ready-made Bengali font?

**[Download the offline specimen kit (.zip)](https://nhtofa.github.io/Bangla-English-Handwriting-to-Font-Converter/Boichitro-Notebook-Hand-2.zip)** · [Download just the sample font (.ttf)](https://nhtofa.github.io/Bangla-English-Handwriting-to-Font-Converter/BoichitroNotebookHand2-Regular.ttf)

Extract the ZIP and open **`Try-the-font.html`**. Type `স্রোত`, `পৃথক` or `সমুদ্র` to see **Boichitro Notebook Hand 2** without installing anything or connecting to the internet. This kit is a finished **Bengali** specimen; it is not the bilingual studio starter.

The sample combines direct handwriting traces, reused pen shapes and modeled forms. The Bengali numerals are estimates, not traced examples of the writer’s digits. [Compare the two font versions](Before-and-after.png) or [read the glyph provenance](Font-notes.txt). No original notebook photograph or crops are included.

### Install a downloaded TTF

- **Windows:** Right-click the `.ttf` → **Install** (on Windows 11 this may be under **Show more options**). Reopen Word or your writing app and select the family name you exported, or **Boichitro Notebook Hand 2** for the sample.
- **macOS:** Double-click the `.ttf`, install it with **Font Book**, then choose that family in your app. Use a Unicode Bengali keyboard for Bangla text; switching fonts does not convert legacy Bijoy/ANSI text.

## Run the studio locally

The website is static; it doesn't need a build, an account or an API key. In a clone of this repository:

```sh
python3 -m http.server 8000 --bind 127.0.0.1
```

Open **<http://127.0.0.1:8000/studio.html>**. On Windows, use `py -m http.server 8000 --bind 127.0.0.1`. Serve the studio over HTTP rather than double-clicking `studio.html`; it loads local JavaScript modules and a font template. The separate offline specimen HTML works by double-clicking.

| For readers and contributors | Where to look |
| --- | --- |
| Bangla walk-through | [বাংলায় ফন্ট বানানোর নিয়ম](docs/বাংলা.md) |
| Why the interface and README are designed this way | [Design notes: GitHub Docs, W3C WAI, WCAG and Bengali shaping](docs/design.md) |
| Starter font, editable glyphs and upstream attribution | [Studio font sources](web/font/SOURCES.md) |
| Check the drawing, download and rendered font | [Browser and font acceptance checks](qa/README.md) |
| Problem with the editor or a particular letter? | [Report an issue](https://github.com/nhtofa/Bangla-English-Handwriting-to-Font-Converter/issues). Include the Unicode text and browser; you don’t need to share private handwriting. |

**Font licensing:** Both font lines are based on Noto Sans Bengali under the SIL Open Font License 1.1. Share the [studio license](web/font/OFL.txt) with fonts you export, and the [specimen license](OFL.txt) with Boichitro Notebook Hand 2.
