#import "layout/layout.typ": thesis, section, figure-list, appendices

#set document(
  title: [Porównanie metod optymalizacji i dostosowania dużych modeli językowych pracujących w warunkach lokalnych],
  author: "Krzysztof Nasuta",
)
#show: thesis

#page(margin: 0pt, numbering: none)[
  #image("frontmatter/title-page.pdf", width: 100%, height: 100%, fit: "contain")
]
// The PG example starts the Polish abstract on page 3.
#page(numbering: none)[]

#section[Streszczenie]
#include "frontmatter/abstract-pl.typ"
#section[Abstract]
#text(lang: "en")[#include "frontmatter/abstract-en.typ"]
#section[Spis treści]
#outline(title: none)
#section(outlined: true)[Wykaz ważniejszych oznaczeń i skrótów]
#include "frontmatter/abbreviations.typ"

#include "chapters/01-introduction.typ"
#include "chapters/02-theoretical-background.typ"
#include "chapters/03-related-work.typ"
#include "chapters/04-methodology-and-environment.typ"
#include "chapters/05-adaptation-methods.typ"
#include "chapters/06-results-and-analysis.typ"
#include "chapters/07-conclusions.typ"

#section(outlined: true)[Wykaz literatury]
#bibliography("bibliography.bib", style: "layout/pg.csl", title: none)
#figure-list(image)[Wykaz rysunków]
#figure-list(table)[Wykaz tabel]
#figure-list(raw)[Wykaz listingów]
