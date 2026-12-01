# Typology of variants: the codebook of the apparatus

This file defines every code used in the critical apparatus of
`langstemma` (`cases/<case>/apparatus/apparatus.csv`) and in the review
workbook. The codes are defined in `src/langstemma/apparatus/schema.py`.
The review workbook explains the same codes in its sheet "代码" (Chinese)
or "Codes" (English), from `src/langstemma/apparatus/codebook.py`. Tests
check that this file, the two tables and the schema cover the same codes.

## 1. What a row records

The apparatus has one row for each locus of each collation. A locus is
one concept in one doculect. A collation is one edge of the stemma: an
upstream layer, a downstream layer, and a scribe model that states the
regular changes between them.

| Column | Content |
|---|---|
| `upstream` | The reading of the upstream layer. |
| `expected` | The upstream reading after the scribe model: what the downstream should read if the scribe made only the regular changes. |
| `downstream` | The reading of the downstream layer. |
| `precode`, `flags`, `rules` | What the program found (section 5). |
| `type` | The kind of difference (section 2). |
| `level`, `greg`, `cause`, `reversible`, `weight` | Five facets of the difference (section 3). Each type has defaults; a coder may change them row by row. |
| `departs` | Which side departs from the printed source, where the locus was checked against it (section 4). |
| `prior_type` | For a row revised in the second pass: the type of the first pass. |
| `archetype_reading`, `archetype_page` | The reading of the printed source, and its page. The page is the expected one until the source has been checked; `p. 32; to check` marks a row that still needs the check. |
| `rationale` | The coder's reasons. |
| `status` | Where the row stands in the coding and review (section 6). |

The type describes the difference between the two readings. The `departs`
column says which witness carries it. The two are kept apart because a
difference of one kind (for example a typing error) can sit on either
side of an edge.

## 2. Types

Defaults are given as level, greg, cause, reversible, weight.

| Code | Name | Defaults |
|---|---|---|
| `NONE` | no variant | (none) |
| `TD` | tone deletion | form, substantive, design, no, polygenetic |
| `TS` | tone sandhi lost | form, substantive, design, no, polygenetic |
| `SM` | segment merger | form, substantive, design, no, polygenetic |
| `RE` | re-expansion | form, substantive, design, no, polygenetic |
| `SG` | segmentation | form, accidental, choice, yes, unknown |
| `NT` | notation | form, accidental, choice, yes, unknown |
| `CV` | transcriber habit | form, accidental, habit, yes, conjunctive |
| `EN` | encoding | form, accidental, error, yes, unknown |
| `IN` | inconsistency between layers | form, substantive, unknown, unknown, unknown |
| `LX` | different word | meaning, substantive, choice, n.a., unknown |
| `SL` | choice among synonyms | meaning, substantive, choice, n.a., unknown |
| `MO` | added or dropped affix | meaning, substantive, choice, n.a., unknown |
| `MP` | misplacement | meaning, substantive, error, yes, conjunctive |
| `OM` | omission | meaning, substantive, unknown, n.a., unknown |
| `AD` | addition | meaning, substantive, unknown, n.a., unknown |
| `TY` | typing error | form, substantive, error, yes, separative |
| `EM` | emendation | form, substantive, choice, yes, polygenetic |
| `UL` | loss in an upstream layer | form, substantive, design, no, polygenetic |
| `ID` | language identity | identity, substantive, unknown, yes, unknown |
| `AT` | attribution | paratext, substantive, unknown, yes, unknown |
| `LC` | licence | paratext, substantive, unknown, n.a., unknown |
| `PV` | statement of source | paratext, substantive, unknown, yes, unknown |

### Designed changes

These follow from the transcription scheme itself. Any scribe who used
the scheme would make them, so they are never evidence of descent.

- **`NONE`, no variant.** The downstream reading equals the expected
  reading.
- **`TD`, tone deletion.** The scheme drops tone. ASJP code has no tone
  marks: Beijing 红 x u ŋ ³⁵ is written `xuN`.
- **`TS`, tone sandhi lost.** The scheme keeps the citation tone and drops
  the sandhi value. liusinitic's Segments give Beijing 这里 tʂɤ⁵¹⁻⁵³ as
  ⁵¹ only.
- **`SM`, segment merger.** The scheme writes two or more upstream
  segments with one symbol, so their contrast is lost downstream. ASJP
  code writes both ʂ and ɕ as `S`. liusinitic's Segments drop the r of
  erhua (Beijing 根 kər⁵⁵ becomes k ə).
- **`RE`, re-expansion.** A coarse notation is expanded into a finer one
  by an orthography profile. The segments look precise but do not come
  from the source: ASJP `na` becomes BIPA n ɐ.

### Differences of writing

- **`SG`, segmentation.** The readings differ only in spaces or syllable
  boundaries.
- **`NT`, notation.** The same sound is written another way, with no
  change of content. Beijing 黑 is `ei` in A and `3i` in B; liusinitic
  writes the book's underline under a tone value as `*`. The book writes
  the open central vowel with ᴀ, a Sinological letter that the IPA has
  never adopted (the IPA writes this vowel ⟨a⟩ or ⟨ä⟩); liusinitic's
  Segments write it a̠ and ASJP code writes it `a`, and both are notation.
  liusinitic's Form writes it ɑ, the open back vowel, in four Beijing
  forms: that changes the vowel recorded, so those rows are `TY`.
- **`CV`, transcriber habit.** A regular way of writing that one
  transcriber uses and the published scheme does not state. It recurs, so
  it can be written as a rule. The ASJP transcriber writes Beijing [ɑ] as
  `a` (`scribes/qibin-ran.yaml`). liusinitic's digitisation writes the
  book's Guilin ɤŋ as ɤn in all 11 forms that have it; there the change
  alters the sound, so the coder sets greg to substantive.
- **`EN`, encoding.** A difference of character encoding or Unicode
  normalisation, or a character split into its parts.
- **`IN`, inconsistency between layers.** Two layers of one witness do not
  correspond, and nothing shows which is right. Meixian 鱼 is n̩ in
  liusinitic's Form and n n̩ in its Segments.

### Differences of words and meaning

- **`LX`, different word.** The witnesses give different words for the
  concept. For Jixi BELLY the book and A have 肚子; B has `vi`, probably
  胃.
- **`SL`, choice among synonyms.** One witness gives several synonyms, or
  another of the synonyms that its source lists.
- **`MO`, added or dropped affix.** One reading has an affix or morpheme
  that the other lacks (子, 头, 个, 见); the root is the same. The book
  and A give Beijing 舌; B gives 舌头 (`So th3u`).
- **`MP`, misplacement.** The downstream reading belongs to another
  concept: the equivalent of a slip from one line to another. The flag
  `MP:<concept>:adjacent` marks concepts that are neighbours in the
  downstream list. B's Jixi BITE `Chie7` is the reading of EAT (items 55
  and 56).
- **`OM`, omission.** The upstream has a form at the locus; the downstream
  does not.
- **`AD`, addition.** The downstream has a form at the locus; the upstream
  does not.

### Errors and corrections

- **`TY`, typing error.** A slip in copying one form: a wrong, missing or
  extra symbol. The book prints Meixian 肝 kon³³; A has lon³³. Where the
  same change recurs in one morpheme only (Loudi 见 in HEAR and SEE), the
  coder keeps `TY` and sets the cause to unknown.
- **`EM`, emendation.** A later witness or layer changes a reading of its
  source because it takes that reading for an error or an inconsistency.
  The type says nothing about whether the change is right. It may correct
  the printed source (Beijing 肚子: the book prints an aspirated 子, A
  copies it, B writes `ci`), restore the source after an earlier layer
  lost it (Guilin 风: A's Form has fɤn, its Segments restore f ɤ ŋ as the
  book prints), or replace a reading with one the source does not have
  (Wenzhou 黄昏). Any careful transcriber may make such a change, so the
  default weight is polygenetic.
- **`UL`, loss in an upstream layer.** The upstream layer that the
  collation uses has itself lost information that the downstream keeps.
  liusinitic's Segments drop the r of erhua; ASJP keeps it (`Ciaur`).

### Identity and paratext

- **`ID`, language identity.** The witnesses assign the list to different
  languages or doculects. ASJP gives Guilin as `mand1415` (Mandarin);
  liusinitic gives `guil1241` (Guilin Pinghua).
- **`AT`, attribution.** The authors or the source are credited
  differently, or not at all.
- **`LC`, licence.** The terms of use differ.
- **`PV`, statement of source.** The statement of where the data come from
  differs or is missing. ASJP v19 writes the authors and title of the book
  as question marks.

## 3. Facets

| Facet | Values |
|---|---|
| `level` | `form` (the written form or sound), `meaning` (the word or concept), `identity` (the language or doculect), `paratext` (credits, licence, statement of source) |
| `greg` | `substantive` (the change alters the sound or word recorded), `accidental` (only the way of writing changes); after Greg's distinction |
| `cause` | `design` (the scheme makes it), `habit` (one transcriber's regular way), `error` (an unintended slip), `choice` (a deliberate decision), `unknown` |
| `reversible` | `yes` (the upstream reading can be recovered from the downstream), `no`, `n.a.` (as for a different word), `unknown` |
| `weight` | `polygenetic` (scribes may produce it independently; no evidence of descent), `conjunctive` (shared by two witnesses, it points to a common source), `separative` (present in one witness and absent from another, it shows that the second was not copied from the first, unless the second had another source or removed it independently), `unknown`. Section 5 says how weight differs from cause and from what the scheme reproduces |

## 4. Which side departs from the source (`departs`)

Where a locus has been checked against the printed source, the coder
records which reading departs from it.

| Value | Meaning |
|---|---|
| `upstream` | The upstream reading departs; the downstream agrees with the source. |
| `downstream` | The downstream reading departs; the upstream agrees with the source. |
| `both` | Both readings depart from the source. |
| (empty) | The locus has not been checked. |

Some edges are measured through a stand-in. In the liu2007 case,
liusinitic's Segments stand in for the book on the edge from the book to
ASJP (`measured_through` in `stemma/stemma.yaml`). A row on that edge
marked `upstream` records a fault of the stand-in, and so does a row of
type `UL`, checked or not. Neither counts as a variant of ASJP. `langstemma stemma` leaves
such rows out of the edge's variants and counts them apart as
`stand_in_departures`. The same faults are recorded where
they belong, on the edge from the book to liusinitic
(collation `archetype-liusinitic`).

## 5. Pre-codes and flags

The program assigns a pre-code to every row. The coder does not change it.

| Pre-code | Meaning | Default type |
|---|---|---|
| `identical` | The scheme alone reproduces the downstream reading, with no loss. | `NONE` |
| `designed` | The scheme alone reproduces it, with losses shown in the flags. | first of `TD`, `TS`, `SM`, `RE`, `NT` in the flags |
| `habit` | The transcriber's conventions are needed to reproduce it. | `CV` |
| `misplaced` | The downstream reading equals the expected reading of another concept of the same doculect. | `MP` |
| `affix` | One reading has all the words of the other and at least one more. | `MO` |
| `residual` | Not reproduced; similarity at least 0.5. | left to the coder |
| `different-word` | Not reproduced; similarity below 0.5. | `LX` |
| `layer` | Two layers of one witness do not correspond. | `IN` |
| `upstream-missing` | Only the downstream has the locus. | `AD` |

| Flag | Meaning |
|---|---|
| `TD` | tone deleted |
| `TS`, `NT`, `SM` (no detail) | types of the text rules that applied |
| `SM:x>Y(z)` | segment x written Y, merged with z |
| `RE` | re-expanded by an orthography profile |
| `CV` | a convention of the transcriber applied |
| `MP:<concept>[:adjacent]` | the reading of that concept; `adjacent` if the two are neighbours in the downstream list |
| `SG` | the readings are equal without spaces |
| `SL` | the two sides have different numbers of readings |

### Reproduced, caused, weighed

Three judgements are kept apart, and they can disagree on one row.

1. **Reproduced** (the pre-code). A locus counts as *explained* when at
   least one downstream reading equals one expected reading, after
   Unicode, spaces and boundary marks are normalised. `langstemma check`
   also counts the loci where the expected and the actual readings are
   the same set.
2. **Cause** (the facet `cause`). Why the difference arose. It starts
   from the default of the type and is the coder's judgement. The scribe
   model reproduces B's reading of Beijing 那 'that' and 大 'big' from
   A's, yet the check against the book shows that A's readings are
   typing errors (`TY`).
3. **Weight** (the facet `weight`). What the difference shows about
   descent, and for which hypothesis. A change that any copyist with the
   same rules would make (cause `design`) is weak evidence. A feature
   that a later layer keeps and a candidate exemplar has lost argues
   against copying from that exemplar, unless the copyist had another
   source. For this reason six `UL` rows of the main case are coded
   `separative` although their cause is `design`: A's Segments lost by
   rule what B keeps.

Automatic rows keep the default facets of their type. The default weight
of `CV`, `conjunctive`, says that a shared habit points to the same
transcriber; it does not show that one list was copied from another.
Version 0.1 does not check these defaults row by row (208 rows of the
main case are pre-coded `habit` with type `CV`); version 0.2 will.

## 6. Statuses and order of authority

| Status | Meaning |
|---|---|
| `auto` | Coded by the program; reviewed by sampling. |
| `pending` | Waiting for a first pass. |
| `first-pass` | Coded by the coder, with reasons; waiting for review. |
| `revised` | First pass revised after the check against the printed source (`second-pass.yaml`); waiting for review. `prior_type` keeps the first-pass type. |
| `reviewed` | The reviewer accepted the code. |
| `changed` | The reviewer changed the code. |
| `query` | To be discussed. |

When the apparatus is rebuilt, the layers are applied in this order, each
over the one before: automatic codes, the first pass
(`first-pass.yaml`), the second pass (`second-pass.yaml`), and the
review log (`review-log.csv`). The first pass is never edited after the
fact, so the number of codes that the check against the source changed
can always be counted.

## 7. Review decisions

| Decision | Meaning |
|---|---|
| `accept` | The reviewer agrees with the code. |
| `change` | The reviewer gives the new values in the `new_*` columns. A new type without facets takes the defaults of that type. |
| `query` | The row needs discussion; the reviewer writes the question in `note`. |

## 8. Choosing between close codes

- **`TY` or `CV`.** A single slip is `TY`. A change that recurs in many
  forms of one doculect, across morphemes, is `CV`, and can be written as
  a rule.
- **`EM` or `IN`.** Both describe a later layer that differs from an
  earlier one. Use `EM` when the earlier reading is evidently wrong or
  inconsistent, or when the source shows which layer is right. Use `IN`
  when nothing shows why the layers differ.
- **`UL` or `departs: upstream`.** `UL` is a designed loss in the upstream
  layer (the scheme of that layer drops something). `departs: upstream`
  records any departure of the upstream from the source, whatever its
  type.
- **`MO`, `LX` or `SL`.** Same root with an added or dropped morpheme:
  `MO`. Another word: `LX`. Several synonyms, or another synonym from the
  source's list: `SL`.
- **`MP`.** Use it only when the downstream reading matches another
  concept of the same doculect. Neighbours in the list make a slip of
  line more likely; a homophone (Wenzhou 圆 and 全) can explain a
  misplacement between distant items.
