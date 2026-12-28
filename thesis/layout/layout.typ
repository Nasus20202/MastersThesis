#let section(title, outlined: false) = heading(
  level: 1, numbering: none, outlined: outlined, title,
)

#let figure-list(kind, title) = context {
  let target = figure.where(kind: kind)
  if query(target).len() > 0 {
    section(title, outlined: true)
    outline(target: target, title: none)
  }
}

#let appendices(body) = {
  counter(heading).update(0)
  set heading(numbering: (..n) => [Dodatek #numbering("A.1", ..n)], supplement: none)
  body
}

#let thesis(body) = {
  set page(
    paper: "a4",
    margin: (inside: 35mm, outside: 25mm, y: 25mm),
    numbering: "1",
    number-align: center + bottom,
  )
  // Leading is the gap between text boxes. Target 1.5 times Arial's
  // 11.5 pt single-line pitch, not an additional 1.5 em of whitespace.
  set text(
    lang: "pl", font: sys.inputs.at("font", default: ("Arial", "Liberation Sans")), size: 10pt,
    top-edge: 0.905em, bottom-edge: -0.212em,
  )
  set par(
    justify: true, first-line-indent: (amount: 12.5mm, all: true),
    leading: 0.608em, spacing: 0.608em,
  )

  set heading(numbering: "1.1.")
  show heading: set par(first-line-indent: 0pt, justify: false)
  show heading: set text(hyphenate: false, size: 10pt)
  show heading.where(level: 1): set text(size: 12pt)
  show heading.where(level: 1): it => {
    pagebreak(weak: true)
    upper(it)
  }
  show heading.where(level: 2): set text(style: "italic")
  show heading.where(level: 3): set text(style: "italic", weight: "regular")
  show outline: set par(first-line-indent: 0pt, justify: false)
  show outline.entry.where(level: 1): it => {
    if it.element.func() == heading { upper(it) } else { it }
  }
  show bibliography: set par(first-line-indent: 0pt)

  show figure: set par(first-line-indent: 0pt, justify: false)
  show figure.caption: set text(size: 9pt)
  show figure.where(kind: image): set figure(supplement: [Rysunek])
  show figure.where(kind: table): set figure(supplement: [Tabela])
  show figure.where(kind: table): set figure.caption(position: top)
  show figure.where(kind: raw): set figure(supplement: [Listing])
  show figure.where(kind: raw): set figure.caption(position: top)
  set math.equation(numbering: "(1)")
  body
}
