# Writing the thesis

## Build the PDF

Install [Typst](https://typst.app/open-source/) and Arial. From the repository
root, run `make thesis` and open `thesis/thesis.pdf`. To rebuild automatically
as you write, run `typst watch thesis/main.typ thesis/thesis.pdf`.

The [GitHub build](../.github/workflows/thesis.yaml) uses Liberation Sans for
preview. Run `make thesis THESIS_FONT="Liberation Sans"` to reproduce that
preview locally. Check the final page breaks with Arial before submitting.

## Where to write

- [Chapters](chapters/) contain the Polish text. [main.typ](main.typ) sets the reading order.
- [Front matter](frontmatter/) contains the Moja PG title page, both abstracts and the list of abbreviations.
- [Bibliography](bibliography.bib) contains the sources you cite. Use `@key` in the text and Typst will number the references.

Use a label instead of typing a section number. The reference stays correct
if you move the section:

```typst
Sposób oceny opisano w @sec:metrics.

== Metryki oceny <sec:metrics>
```

Use `#figure(..., caption: [...])` for both illustrations and tables. Typst
places the caption below an illustration and above a table, then adds the
entry to the corresponding list.

## Before submission

Confirm the applicable rules with [WETI](https://eti.pg.edu.pl/studenci/dyplomy).
[PG order 43/2026](https://cdn.files.pg.edu.pl/zie/Strona%20polska/Studenci/5.%20Regulaminy/Regulamin%20procesu%20dyplomowania_01.10.2026.pdf)
applies to diploma processes starting on or after 1 October 2026, not simply
to documents submitted after that date. For earlier processes consult
[PG order 45/2024](https://cdn.files.pg.edu.pl/main/DZJ/Jako%C5%9B%C4%87%20kszta%C5%82cenia/akty%20prawne/Zarz%C4%85dzenia/2024%202025/ZR%2045-2024%20w%20sprawie%20wprowadzenia%20wytycznych%20dla%20autor%C3%B3w%20prac%20dyplomowych.pdf).

- Check the title page, page numbers and table of contents. Refer to every figure and table in the text.
- Include keywords with both abstracts. Confirm the length with WETI: the 2026 rules say 300 words **combined**, but the example says 300 **each**.
- Verify citations against the original works and disclose generated content as PG requires. The 2026 guidance recommends at least 30 publications excluding websites, including 10 in foreign languages.
- If the 2026 rules apply, submit a copy named `PDM_<student-number>.pdf`.
