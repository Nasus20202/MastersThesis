# Thesis instructions

Follow the [repository rules](../AGENTS.md) and the [PG checklist](README.md).

- Write academic prose, headings and captions in Polish, except for the English
  abstract. Use English for source comments, variables, filenames and labels.
  Use lowercase kebab-case for paths and label names, with `chap:`, `sec:`,
  `fig:`, `tab:`, `eq:` or `app:` prefixes. Keep citation keys stable.
- Keep formatting in `layout/`, assembly in `main.typ` and prose in the chapter
  and front matter files. Preserve the original Moja PG PDF. Do not add a logo.
- Wrap tables and illustrations in labelled figures. Put appendices after
  the lists in `#appendices[...]`, each with its own level-one heading.
- Trace every empirical claim to a reviewed study or source. Distinguish
  development from held-out results. Never promote candidate summaries to
  verified citations or invent missing text, results or references.
- Build with `make thesis` from the repository root. Inspect affected pages,
  cross-references and the bibliography. Test layout changes with representative
  content outside the thesis; do not commit sample data or generated PDFs.
- Check A4 portrait, 10 pt justified body text, 1.5-line spacing, mirrored
  margins and continuous footer numbering. The title counts as page 1 without
  a visible number. The Polish abstract starts on page 3 in PG's example.
