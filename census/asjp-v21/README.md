# Census: ASJP v21 lists that come from other public datasets

This census searches the source citations of the wordlists of the ASJP Database v21 (lexibank/asjp v21.1, 11,540 lists) for other public datasets. Its steps are to match the bibliography, check every match, confirm the other witness, compare language identities, and check a sample of forms. The search looks for ten sets of markers, chosen in advance, in the bibliographic records linked to the lists. A list whose record the markers miss is not counted, so the counts below are what this search identified.

## Relation types

| Code | Meaning | Counted |
|---|---|---|
| R1 | Taken from another public dataset | yes |
| R2 | Digitised from the same printed source as another public dataset (the match does not show the route of copying) | yes |
| R2x | From another part of a printed work that another public dataset digitised | reported apart |
| R3 | From a printed source with no other public digital witness found | reported apart |

## Results (first pass by DeepSeek-V4-Pro, 4 November 2026; reviewed by the author, 29 November 2026)

| Group | Relation | Other witness (pinned) | Lists | With another source as well | Glottocode found in the other witness |
|---|---|---|---|---|---|
| NorthEuraLex | R1 | lexibank/northeuralex v4.1 | 105 | 0 | 102 of 105 |
| Intercontinental Dictionary Series | R1 | lexibank/ids v4.4 | 97 | 8 | 88 of 93 |
| Austronesian Basic Vocabulary Database | R1 | lexibank/abvd v0.3 | 77 | 0 | 75 of 77 |
| World Loanword Database | R1 | lexibank/wold v4.2 | 19 | 1 | 18 of 19 |
| Wiktionary | R1 | none (wiki pages) | 39 | 1 | |
| Koelle (1854), *Polyglotta Africana* | R2 | lexibank/polyglottaafricana v2.2 | 194 | 0 | 183 of 194 |
| Liu et al. (2007) | R2 | lexibank/liusinitic v1.4 | 9 | 0 | 0 of 9 (see below) |
| Beijing University (1964) | R2 | lexibank/beidasinitic v5.1 | 2 | 0 | 0 of 2 (see below) |
| Grierson, *Linguistic Survey of India* | R2x | lexibank/lsi v1.1 | 29 | 2 | 8 of 29 |
| West African Language Data Sheets | R3 | none found | 81 | 0 | |

In all, the search identified 337 lists as R1 and 205 as R2: 542 lists, or 4.7 per cent of the database. Ten R1 lists also cite another source (the column "With another source as well"), so they were taken in part or in whole from the dataset.

- **Checks**: the patterns matched 655 lists. Three were excluded: they cite the new Linguistic Survey of India (2002 and 2003), not Grierson. Twelve lists cite a further source besides the group's source. Each exception and its reason is in `checks.yaml`.
- **Grierson**: the lists cite the specimen volumes (1903 to 1922). lexibank/lsi digitises the Comparative Vocabulary of 1928, so the two share the survey but not the volume.
- **Chinese varieties**: ASJP gives these lists language-level Glottocodes (for example `mand1415`, Mandarin Chinese), and Lexibank gives dialect-level ones (`beij1234`, Beijing Mandarin). Exact matching therefore finds none. The case `cases/liu2007` maps the nine varieties by hand.
- **Pointers**: 291 entries name a language page of the other witness. In 35 the page leads to a language with another Glottocode: 17 differ only in Glottolog level (a language and its dialect), 5 in the identity that the two datasets give the same data, 4 lists have no Glottocode, and 2 identifiers are missing from the pinned version. Seven are URLs that lead to another language: three NorthEuraLex URLs (Kalmyk to Veps, Russian to Romanian, Tatar to Tamil), one IDS URL that names Hittite (208) for Kunza (308), and three ABVD URLs that name a related language with a nearby identifier (1267 for 1263 and 1264; 877 for 875). Apart from these, one WOLD entry has the title of another vocabulary. These eight slips change no count, but they show that source statements are themselves transmitted text with variants.
- **Forms**: `spotcheck/` compares six lists that cite NorthEuraLex, one from each of six families, with the NorthEuraLex forms. The published ASJP conventions alone (preset `asjpcode-forward`) reproduce 465 of 560 loci (83.0 per cent). Most of the rest are regular choices of the transcriber, such as aspiration in Georgian written `h~`.

## Files

| File | Content |
|---|---|
| `census.yaml` | Groups, patterns, relation types, other witnesses and pointers |
| `checks.yaml` | Exceptions found when every match was checked |
| `lists.csv` | One row per matched list (generated) |
| `summary.csv` | One row per group (generated) |
| `spotcheck/case.yaml` | The check of forms against NorthEuraLex |

Run `langstemma census census/asjp-v21` and `langstemma check census/asjp-v21/spotcheck`.
