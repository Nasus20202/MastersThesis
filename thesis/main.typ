// Based on examples/pg-official at KanarekLife/pg-thesis-typst v1.0.1.
// Keep lib.typ, src/ and LICENSE from the matching upstream release together.
// renovate: datasource=github-releases depName=KanarekLife/pg-thesis-typst
#import "pg-thesis-typst-1.0.1/lib.typ": *

#show: thesis.with(
  kind: "master",
  title-pl: [Porównanie metod optymalizacji i dostosowania dużych modeli językowych pracujących w warunkach lokalnych],
  title-en: [Comparison of Optimization and Adaptation Methods for Large Language Models in Local Environment],
  authors: ("Krzysztof Nasuta",),
  title-page: image("pdf/strona-tytulowa.pdf"),

  abstract-pl: include "abstract-pl.typ",
  abstract-en: include "abstract-en.typ",
  abbreviations: (
    ([LLM], [Large Language Model]),
    ([LoRA], [Low-Rank Adaptation]),
    ([QAT], [Quantization-Aware Training]),
    ([RAG], [Retrieval-Augmented Generation]),
  ),
  bibliography: bibliography("bibliography.bib"),
)

#include "chapters/01-wstep.typ"
#include "chapters/02-podstawy-teoretyczne.typ"
#include "chapters/03-przeglad-literatury.typ"
#include "chapters/04-metodologia-i-srodowisko.typ"
#include "chapters/05-porownanie-metod-adaptacji-modeli-jezykowych.typ"
#include "chapters/06-wyniki-i-analiza.typ"
#include "chapters/07-podsumowanie.typ"
