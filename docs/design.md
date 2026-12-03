# Why the studio works this way

The README and website have two starting points: make your own bilingual font, or type with the already finished Bengali specimen. The two use different font files. These are the references behind that choice and the controls around it.

| Published guidance | How we applied it |
| --- | --- |
| [GitHub Docs: About the repository README file](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/about-readmes) | Answer *what does this do?* and *how do I start?* before installation details. Use relative links for repository guides and artwork; link directly to the running studio for visitors who do not want to clone anything. |
| [W3C WAI: Writing for Web Accessibility](https://www.w3.org/WAI/tips/writing/) | Use descriptive links and labels, short headings and plain instructions. Tell people to import **one glyph**, not a page. Give the README illustration an alternative description. |
| [W3C WAI: Designing for Web Accessibility](https://www.w3.org/WAI/tips/designing/) | Pair the paper-and-ink palette with readable text, visible keyboard focus, native controls and feedback in words, not color alone. Keep a file-input route for people who do not want to draw on a screen. |
| [WCAG 2.2, Understanding 2.5.8: Target Size (Minimum)](https://www.w3.org/WAI/WCAG22/Understanding/target-size-minimum.html) | The criterion specifies **24 × 24 CSS pixels**, with exceptions such as spacing and inline text. The studio aims for larger controls, generally 44 px or taller, for fingers and pens. That is a design target, not a WCAG certification. |
| [Microsoft Typography: Developing OpenType Fonts for Bengali Script](https://learn.microsoft.com/en-us/typography/script-development/bengali) | A word can select reordered marks, contextual forms and conjuncts rather than the standalone alphabet shapes. Keep the starter's layout tables, offer selected whole conjuncts, and test newly typed words rather than just a row of letters. |

**Privacy:** Drawing, tracing and font assembly happen in the browser. Only the site's own static files are fetched; no handwriting or preview text needs to be uploaded. The public specimen artwork is rendered from a font, not scanned from a notebook.

[Project README](../README.md) · [বাংলা নির্দেশিকা](বাংলা.md)
