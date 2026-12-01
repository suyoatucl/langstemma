# langstemma

**Textual criticism for reused language datasets.**

Wordlists for low-resource languages are copied from one dataset to another, and each copy can change them. This repository offers a way to trace those changes. It contains a method, a toolkit and two case studies, which this README describes in separate parts:

1. **A method** (Part 1). The method treats the copies of a language dataset as a textual tradition: each copy is a witness, each difference between copies is a variant, and the relations between copies form a stemma. It consists of a protocol of twelve steps (section 1.3) and a typology of variants (section 1.5 and [`docs/typology.md`](docs/typology.md)).
2. **A toolkit** (Part 2). `langstemma` is a Python package with a command line. It carries out the steps of the protocol that follow fixed rules, such as downloading data, comparing readings and computing measures. For the steps that need human judgement, it writes spreadsheets for a person to fill in and reads the answers back.
3. **Two case studies** (Parts 3 and 4). The main case (Part 3) applies the method and the toolkit to a printed collection of Chinese dialect vocabulary, Liu, Wang and Bai (2007), and to two digital copies of it: the Lexibank dataset `liusinitic` (version 1.4) and the lists of the same varieties in the ASJP Database (versions 19 and 21.1). A downstream check (Part 4) follows the ASJP list of Wobé, a Kru language of Côte d'Ivoire, into a dataset on Hugging Face that presents it as a small lexicon for machine translation work.

A short paper on the method is in preparation.

## What is where

| Part | Content | Location |
|---|---|---|
| Method | The protocol and the division of work between the toolkit, an AI agent and a human researcher (section 1.3); the typology of variants (section 1.5) | Part 1 of this README; full definitions of every code in [`docs/typology.md`](docs/typology.md) |
| Toolkit | The Python package `langstemma`, its ready-made scribe models ("presets", section 2.4) and its tests | Source code in `src/langstemma/`; tests in `tests/`; package metadata in `pyproject.toml` |
| Case studies | For each case: the definition of the case, the rules of each conversion, the table of variants (with the record of its review in the main case), the readings checked in the printed book (main case only), the audit of credits and licences, the measures, the stemma and the tables of a report | `cases/liu2007/` (Part 3) and `cases/wobe/` (Part 4); section 2.5 lists the files of a case folder |
| Census | A search of the source citations of the wordlists in the ASJP Database (version 21) for lists copied from other public datasets, or digitised from a printed source that another public dataset also digitised (section 5.1) | `census/asjp-v21/` |
| Licences and citation | The licence of every path ("Data, licences and ethics") and the citation metadata ("Citation") | `REUSE.toml`, `LICENSE`, `LICENSES/`, `CITATION.cff`, `.zenodo.json` |
| Input data | The datasets that the case studies compare are not stored in this repository. `witnesses/manifest.yaml` lists each dataset with its source and licence; `witnesses/manifest.lock.yaml` records the exact revision, download address and SHA-256 checksum of every file; `langstemma fetch` downloads the files into the folder `cache/` (section 2.2) | `witnesses/manifest.yaml`, `witnesses/manifest.lock.yaml` |

Section 2.5 lists every file and says how it was made.

> **Status: version 0.1.0, an early release.** The toolkit can download its input files at fixed versions and check them; read CLDF datasets, ASJP list files, general tables, and tables of readings that a person has checked in a printed source; match readings across datasets; apply scribe models; pre-code every difference and write the table of variants (the critical apparatus); export and import a review workbook; list loci to check in a printed source; compute measures of loss and visibility; build and draw the stemma; and write the tables of a case report. The rest of the report module (an HTML case report, a data statement and the transformation history of section 1.8) and a third case study (section 5.2) are planned for version 0.2.

---

## Part 1. The method

### 1.1 The problem

A printed vocabulary is digitised, merged into a large comparative database, converted to another transcription system, and copied again into datasets for machine translation or model evaluation. Each step can change the data.

Some changes are designed. The ASJP code, for example, drops tone and merges some sounds on purpose, because it serves large-scale comparison of word similarity. Other changes are accidents: a form copied into the wrong row, a co-author left out, a variety given another name. The documentation of a copy often does not say which kind of change took place, or that any change took place at all.

Textual criticism has long dealt with the same problem for manuscripts and printed texts. It offers working concepts (witness, variant, apparatus, stemma) and tested habits of reasoning: errors that two copies share are evidence that one descends from the other or that both descend from a common copy, and changes that any copyist would make are weak evidence. The method applies these concepts and habits to language datasets. Its aim differs from that of classical textual criticism: the method traces what each copy lost, and at which step of copying the loss occurred. It does not try to reconstruct an original text.

### 1.2 Terms

| Term | Meaning | Example |
|---|---|---|
| Work | A source that is copied, usually a printed book or an online database | Liu, Wang and Bai (2007) |
| Edition | One published form of a work | The 1964 and 1995 editions of *Hanyu fangyan cihui*, a dictionary of Chinese dialect words |
| Witness | A versioned copy of a work | Lexibank's `liusinitic`, version 1.4 |
| Layer | One column or version of the readings inside a witness | The Value, Form and Segments columns of a CLDF dataset |
| Locus | The unit of comparison; for wordlists, one variety and one concept | (Beijing, WATER) |
| Reading | The form or forms that a layer gives at a locus | Beijing WATER: `ʂ u e i ²¹³` in liusinitic's Segments column, `Suei` in ASJP code |
| Edge | A derivation from one layer or witness to another | ASJP's Form column → ASJP's Segments column |
| Scribe model | The explicit rules that an edge applies | IPA → ASJP code, plus one transcriber's conventions |
| Convention | A regular habit of one transcriber, written as a rule of a scribe model | ASJP's transcriber writes Beijing [ɑ] as `a` |
| Collation | One comparison along one edge: the upstream readings, put through the scribe model, against the downstream readings | `liusinitic-asjp` in `cases/liu2007/case.yaml` |
| Variant | A difference at a locus that the scribe model does not explain | A form copied into a neighbouring row |
| Pre-code | The class that the toolkit gives each locus before any person codes it | `designed`, `habit`, `misplaced`, `residual` |
| Archetype | The printed source at the root of a tradition, as far as it has been checked | The readings of a sample of loci, checked in the printed book |
| Stand-in | A digital layer used in place of a printed source that has not been checked at every locus | liusinitic's Segments, used for the book on the edge from the book to ASJP |
| Apparatus | The table of variants, their classification and the evidence | `cases/liu2007/apparatus/apparatus.csv` |
| Stemma | The graph of witnesses and edges, with the evidence for each edge | `cases/liu2007/stemma/stemma.json` and `stemma.svg` |
| Paratext | Titles, credits, licences and statements of source | A dataset's `sources.bib` file, or its dataset card |

Layers matter because a dataset can change its own data. A CLDF dataset may record tone sandhi in its Form column and drop it in its Segments column. The method treats such a change as an edge inside the witness and measures it like any other edge.

### 1.3 Workflow and division of labour

Three parties take part. The table below states, for each step, what each party does.

- **The toolkit** does every step that fixed rules can decide: it downloads the input files at the versions recorded in the lock file (`witnesses/manifest.lock.yaml`), matches readings across witnesses, applies scribe models, assigns pre-codes, computes measures and draws the stemma. Its outputs follow from the input files and the files in the case folder, so anyone can reproduce them.
- **An AI agent** does the first pass of the work that needs judgement. It drafts scribe models and transcriber conventions, codes the variants that the scribe models leave, revises its coding when new evidence arrives, and drafts the stemma hypotheses and the audit of credits and licences (`cases/<case>/paratext/visibility.yaml`). Each draft states its reasons. In this study the agent was DeepSeek-V4-Pro, an open-source model running locally via Ollama. As this was a single-researcher study, this arrangement was adopted; in scenarios involving multiple researchers, it is recommended that the role of the first-pass coder be undertaken by an independent human coder.
- **A human researcher** does the second pass of the work, and then makes every decision. After independently completing the same tasks as in the first pass, the researcher reviews the first-pass coding results, sets the scope, reads the printed sources, accepts or rejects each transcriber convention, reviews every code that the toolkit did not assign and a sample of those it did, and decides on the hypotheses about descent.

| Step | Toolkit | AI agent (first pass) | Human researcher (second pass and final decision) |
|---|---|---|---|
| P0 Ethics and licences | Lists the licence of each witness (`langstemma witnesses`) | Lists licences and conditions of access | Work independently on the same tasks as in the first pass; decides whether the tradition can be studied |
| P1 Define the tradition | Counts reuse in a large database (`langstemma census`) | Searches catalogues and dataset cards; drafts the list of witnesses | Work independently on the same tasks as in the first pass; fixes the scope |
| P2 Register witnesses | Records the revision and checksum of every input file, downloads the files and checks them (`pin`, `fetch`, `verify`) | Drafts the manifest (`witnesses/manifest.yaml`) | Work independently on the same tasks as in the first pass; approves the manifest |
| P3 Identify layers | Reads the layers of each witness | Drafts the case file (`cases/<case>/case.yaml`): its layers and edges | Work independently on the same tasks as in the first pass; reviews the case file |
| P4 Align | Matches readings across witnesses by variety and by Concepticon concept identifier; reports readings that match nothing | Drafts the concept crosswalk, a table for concepts that two witnesses identify differently | Work independently on the same tasks as in the first pass; reviews the crosswalk |
| P5 Model the scribes | Applies presets and rules; proposes conventions from differences that recur (`check --induce`) | Writes text rules and candidate conventions, with evidence | Work independently on the same tasks as in the first pass; accepts or rejects each convention in the review workbook |
| P6 Project and collate | Puts every upstream reading through the scribe model, compares the result with the downstream reading, and assigns pre-codes (`check`, `apparatus`) | | |
| P7 Code the apparatus | Codes the loci that a scribe model explains | Codes every other locus, with reasons | Work independently on the same tasks as in the first pass; reviews every hand-coded row and a sample of the automatic rows: about one in ten from each combination of collation, variety and pre-code (`review export`, `review import`); revises after new evidence (second pass) |
| P8 Check the archetype | Lists the loci to check, with their pages, in a workbook; copies the readings back into the apparatus (`archetype export`, `archetype import`) | States why each locus needs checking | Reads the printed source; records readings and pages |
| P9 Build the stemma | Measures each edge; counts how often two layers agree; finds whether each variant was already in an earlier version; draws the graph (`stemma`) | Drafts the stemma and the hypotheses, with evidence | Work independently on the same tasks as in the first pass; Decides on the hypotheses |
| P10 Measure | Computes the measures of section 1.7 (`metrics`) | Drafts the audit of credits and licences | Work independently on the same tasks as in the first pass; reviews the audit |
| P11 Report | Writes the tables of a case report (`report`) and the drawing of the stemma; an HTML report is planned |  | Writes the report |

**Steps that a case skips.** A case may skip a step that cannot be done, and its case file says why. In the Wobé case (Part 4), the printed source could not be consulted, so P8 is skipped, and the stemma draws the edge from the printed source as declared only.

**How decisions are recorded.** Every row of the apparatus has a status: `auto` (coded by the toolkit), `first-pass` (coded by the agent), `revised` (recoded by the agent after the check against the printed source), `reviewed` or `changed` (decided by the human), or `query`. When the toolkit rebuilds the apparatus, codes from four sources apply in a fixed order, each over the one before: the toolkit's automatic codes; the first pass (`apparatus/first-pass.yaml`); the second pass (`apparatus/second-pass.yaml`); and the review log (`apparatus/review-log.csv`). The first pass is never edited afterwards, and a revised row keeps its first-pass type in the column `prior_type`, so the effect of each source can be counted. The human reviews in a spreadsheet, the review workbook (`langstemma review export`): grey columns show the evidence, white columns take the decisions, and `langstemma review import` writes each change to the review log with the reviewer's name and the date.

### 1.4 Scribe models

A scribe model states, as rules, what a conversion does. Most models work on BIPA segments. BIPA is the broad IPA defined by the CLTS catalogue (Anderson et al. 2018), so each segment comes with phonetic features. Rules can name symbols (`ʂ → S`) or features (every retroflex or alveolo-palatal sibilant fricative → `S`). Rules written with features apply across language families.

The rules of a model run in five stages, in this order:

1. **Graphemes**: raw strings to segments, with orthography profiles (Moran and Cysouw 2018).
2. **Mapping**: segments to a target code, with tables or feature predicates.
3. **Rewriting**: ordered rules with context, written `a -> b / X _ Y`.
4. **Suprasegmentals**: tone, length and stress, for example removing tone or converting tone letters to digits.
5. **Format**: spacing and joining of syllables and words.

Some conversions work on the whole written string, before it is split into segments, for example the removal of tone sandhi, or a dataset editor's own normalisation of symbols. A **text scribe** states such a conversion as an ordered list of rules on the string. Each rule may name the type of variant it produces (section 1.5), so that the pre-coding can report what the conversion changed. Scribe models can be chained, so that the output of one model is the input of the next.

Every model has a **loss profile**. Given the segments that occur in the upstream layer, the loss profile lists the distinctions that the model merges, such as *y* and *i*, or *ʂ*, *ɕ* and *ʃ*. These merges define designed loss.

Human transcribers add conventions of their own. The toolkit aligns projected and actual readings segment by segment and counts the correspondences. A correspondence that recurs for one transcriber and one variety becomes a candidate convention. After review, accepted conventions are written into a conventions file of the case, for example `cases/liu2007/scribes/qibin-ran.yaml`. Correspondences that occur once or twice stay in the apparatus as variants.

### 1.5 Collation and classification

For each edge, the toolkit puts the upstream reading through the scribe model, compares the result (the expected reading) with the downstream reading, and assigns a pre-code: identical; designed loss; transcriber convention; misplaced form; added or dropped affix; different word; inconsistency between layers; missing locus; or a residual difference that a coder must classify. A form that equals the expected form of another concept in the same variety is flagged as misplaced, with a further flag when the two concepts are neighbours in the downstream list.

Each variant then receives a type and five facets:

| Facet | Values |
|---|---|
| Type | Tone deletion; lost tone sandhi; segment merger; re-expansion; segmentation; notation; transcriber habit; encoding; inconsistency between layers; loss in an upstream layer; different word; choice among synonyms; added or dropped affix; misplacement; omission; addition; typing error; emendation; language identity; attribution; licence; statement of source |
| Level | Form, meaning, identity, paratext |
| Greg | Substantive (the change alters the sound or word recorded) or accidental (only the way of writing changes), after Greg (1950) |
| Cause | Design, habit, error, choice, unknown |
| Reversibility | Reversible, irreversible, not applicable |
| Weight as evidence of descent | Polygenetic (no weight), conjunctive, separative, unknown |

Where a locus has been checked against the printed source, each variant also records, in the column `departs`, which reading departs from the source: the upstream reading, the downstream reading, or both. The type says what kind of difference it is; `departs` says which witness carries it. [`docs/typology.md`](docs/typology.md) defines every code and gives guidance on codes that are easy to confuse.

Three judgements are kept apart. A locus is **explained** when the scribe model reproduces at least one downstream reading, after Unicode, spaces and boundary marks are normalised; `langstemma check` also counts the stricter case, where the expected and the actual readings are the same set. The facet **cause** records why a difference arose. The facet **weight** records what the difference shows about descent, and for which hypothesis. The three can disagree on one row. The scribe model reproduces B's reading of Beijing 那 'that' from A's, yet the book shows that A's reading is a typing error. Automatic rows keep the default facets of their type (`docs/typology.md`, section 5).

Classical copying errors have counterparts in tables. An eye-skip becomes a form copied into a neighbouring row; dittography becomes a duplicated row; haplography becomes a missing row; contamination becomes a merge of several sources.

### 1.6 Stemma

The stemma is a graph. Its nodes are works, editions, witnesses, layers and lost intermediate copies. Its edges carry the scribe model, the kind of evidence, the measured loss and any change of licence or credit.

Each edge rests on declared evidence (metadata and documentation), inferred evidence (shared variants), or both. Designed changes are weak evidence of descent, because any copy made with the same rules would show them. Maas (1958) states the test for separative evidence: if witness X has an error that a copyist could not easily remove, and witness Y lacks it, then Y was not copied from X, unless Y's copyist had another source or corrected the error independently. A feature that a later layer keeps and a candidate exemplar has lost by design is evidence of the same kind.

The researcher writes the nodes, the edges and the status of each hypothesis in the stemma file. The toolkit measures each edge; it does not search for a tree. An edge of kind `comparison` records a comparison that is not a step of copying, such as a stand-in compared with a later version of a witness. It is drawn grey and dashed, without an arrowhead.

A printed source is often checked only at a sample of loci. An edge from the printed source to a later witness is then measured through a stand-in, another digital witness used in place of the source. Differences that the stand-in introduced itself are counted apart from the variants of the later witness. Drawings follow the conventions of OpenStemmata: lost copies in grey, contamination as dashed lines, uncertain edges in grey.

### 1.7 Measures

| Measure | Definition |
|---|---|
| Lost contrasts | Concept pairs that differ upstream and become identical downstream, split by cause |
| Merged oppositions | Segment sets that a scribe model merges, weighted by their frequency upstream |
| Recoverability | The share of downstream readings with only one possible upstream source |
| Pseudo-precision | The share of re-expanded segments that pass validation but differ from the upstream segment |
| Visibility | Whether downstream documentation states the transcription system, what it does not encode, the upstream witness and version, the printed source with all its authors, a consistent licence, and the conversions applied |
| Fidelity of credit | Authors kept, out of the authors of the source |

These measures describe datasets. They are not meant to rank them.

### 1.8 Paratext

The toolkit reads titles, credits, licences and statements of source from CLDF metadata, bibliographies, README files and dataset cards, and compares them along each edge. A short *transformation history* for each edge (what was converted, what was lost, and where the upstream copy is) is planned. It is meant for dataset cards and for the Responsible AI fields of Croissant, a metadata format for machine-learning datasets.

---

## Part 2. The toolkit

### 2.1 Installation

`langstemma` needs Python 3.10 or later and `git`. Graphviz is optional; without it, `langstemma stemma` writes the stemma as a DOT file only. matplotlib is optional too; without it, `langstemma report` writes its tables but no figure. To install it, add `figures` to the extras (`pip install -e ".[dev,figures]"`).

```bash
python -m venv .venv
. .venv/bin/activate
pip install -e ".[dev]"
```

### 2.2 Commands

In the table, `CASE` is a case folder such as `cases/liu2007`, and `DIR` is a census folder such as `census/asjp-v21`. Run every command from the root of the repository.

| Command | What it does |
|---|---|
| `langstemma witnesses` | List the works, witnesses and reference catalogues in `witnesses/manifest.yaml`, with their versions and licences |
| `langstemma pin` | Resolve the revision of every input file, download the files and write `witnesses/manifest.lock.yaml`; needed only when a version changes |
| `langstemma fetch` | Download the files recorded in the lock file into `cache/` and check their checksums |
| `langstemma verify` | Check the files in `cache/` against the lock file, without network access |
| `langstemma check CASE` | Report, for each collation, how many loci the scribe model explains (at least one reading reproduced) and at how many the expected and actual readings are the same set. `--no-conventions` uses the published scheme alone; `--accepted-only` uses only accepted conventions; `--induce N` lists candidate conventions that occur at least N times |
| `langstemma explain CASE --collation C --doculect D --gloss G` | Show, segment by segment, how one locus was put through the scribe model |
| `langstemma apparatus CASE` | Pre-code every locus, apply the first and second pass and the review log, and write `apparatus/apparatus.csv` |
| `langstemma review export CASE` | Write the review workbook (`apparatus/review-workbook.xlsx`; `--lang en` writes an English one). It refuses to overwrite an existing file unless `--force` is given |
| `langstemma review import CASE FILE --reviewer NAME` | Write the reviewer's decisions to `apparatus/review-log.csv`, and the decisions on conventions to the conventions files, each with the reviewer's name (required) and the date. Importing the same workbook again changes nothing |
| `langstemma review translate CASE FILE OUT` | Write an English copy of a filled Chinese review workbook; the reviewer's entries stay unchanged |
| `langstemma archetype export CASE` | List the loci to check in the printed source, with their pages, in `archetype/sample.xlsx` (`--lang en` writes an English one, `archetype/sample-en.xlsx`). Loci already checked keep their readings, and the reasons and row ids recorded when they were listed |
| `langstemma archetype import CASE FILE --reviewer NAME` | Read the checked readings back into `archetype/sample.csv`, each with the name of the person who checked it (required) and the date. It reads workbooks in either language |
| `langstemma alignment CASE` | Write a table of loci by layers, with reading classes: letters that group the layers whose readings agree once the scribe models are applied (TSV and NEXUS) |
| `langstemma metrics CASE` | Compute the measures of section 1.7 into `metrics/` |
| `langstemma stemma CASE` | Measure each edge, count how often two layers agree, find where each variant arose, and draw the stemma into `stemma/` |
| `langstemma report CASE [CASE ...]` | Write the tables of a case report into `report/`, as CSV and Markdown: the rows of the apparatus on each edge of the stemma, counted by cause; an excerpt of the apparatus, for the loci listed under `report` in the case file; and the audit of credits and licences. When matplotlib is installed, it also draws the first table as a figure (`variant-types.svg`, `.png`): one bar per edge, split by cause, for the edges listed under `report.figure` in the case file. With several cases, `--out DIR` also writes tables and a figure that join them |
| `langstemma census DIR` | Count the lists of a database that come from other public datasets |

### 2.3 Applying the toolkit to a new tradition

`cases/liu2007/case.yaml` is a commented example of every file named below.

1. Declare the works and witnesses in `witnesses/manifest.yaml`, then run `langstemma pin` and `langstemma fetch`.
2. Create a case folder with a `case.yaml`: the sources and their layers, a table of the variety identifiers that the witnesses share, an optional concept crosswalk, and one collation per edge with its scribe model.
3. Run `langstemma check` to see what the scribe models explain, and `langstemma check --induce 2` to see candidate conventions of a transcriber. Write the conventions you keep into a YAML file in the case's `scribes/` folder, and name that file in the scribe model of the collation.
4. Run `langstemma apparatus`. Code the rows that it leaves with the status `pending` in `apparatus/first-pass.yaml`, each with a type and reasons.
5. Run `langstemma archetype export` (with `--lang en` for an English workbook), check the listed loci in the printed source, enter the readings in the workbook, and run `langstemma archetype import`. Record the changes of coding that the check brings in `apparatus/second-pass.yaml`. If the printed source cannot be consulted, skip this step and say so in the case file, as `cases/wobe/case.yaml` does.
6. Run `langstemma review export`, let the reviewer fill in the workbook, and run `langstemma review import`.
7. Write the stemma specification (`stemma/stemma.yaml`) and the audit of credits and licences (`paratext/visibility.yaml`), and run `langstemma metrics` and `langstemma stemma`.
8. List the loci for the excerpt of the apparatus under `report` in the case file, and run `langstemma report`.

### 2.4 Presets

A preset is a ready-made scribe model that ships with the toolkit (`src/langstemma/scribes/presets/`).

| Preset | Direction | Basis |
|---|---|---|
| `asjpcode-forward` | IPA → ASJP code | ASJP's published conventions, tested on data |
| `asjpcode-reexpand` | ASJP code → BIPA | The orthography profile of the Lexibank ASJP dataset, at a fixed version |
| `bipa-normalise` | Raw IPA → BIPA | CLTS |
| `tone-strip` | BIPA → BIPA without tones | CLTS |
| `tone-letters-to-digits`, `tone-digits-to-letters` | Chao tone letters ↔ superscript digits | Built in |
| `tone-sandhi-citation`, `tone-sandhi-surface` | Tones written as citation value and sandhi value (³⁴¹⁻³³) → one of the two | Built in |
| `soundclass-sca`, `-dolgo`, `-asjp`, `-cv`, `-art` | IPA → sound classes | CLTS (the same classes as LingPy) |
| `lepsius` | Lepsius-style notation → BIPA | Planned with the Koelle case (section 5.2) |

The forward ASJP preset was written for this toolkit. The pilot of section 5.3, on 549 entries from nine Chinese varieties, showed that the `asjpcode` transcription system of CLTS serves only the reverse direction (ASJP code to IPA), and that the ASJP sound classes in LingPy differ from the code that ASJP transcribers write.

### 2.5 Files, and how each was made

The two tables below list the files of the repository and of a case folder. The last column says how each file was made:

- **Written by the author**: initially written by the author. "Reviewed by the AI agent" means that DeepSeek-V4-Pro, the AI agent of section 1.3, reviewed and modified the file with the author’s consent.
- **Written by the AI agent**: written by DeepSeek-V4-Pro, the AI agent of section 1.3, and not generated by `langstemma`. "Reviewed by the author" means that the author, the human researcher of section 1.3, reviewed and modified the file.
- **Generated**: written by the `langstemma` command named in brackets, from the input data and the other files. Running the command again rebuilds the file.
- **Generated, with the author's entries**: written by `langstemma`, and holding decisions or readings that the author entered in a workbook.

| Path | Content | How it was made |
|---|---|---|
| `README.md` | This description of the method, the toolkit and the case studies | Written by the author |
| `docs/typology.md` | Definitions of every type and facet of variant | Written by the AI agent; reviewed by the author |
| `src/langstemma/` | The toolkit, with its presets (sections 2.4 and 2.6) | Written by the author; reviewed by the AI agent |
| `tests/` | The tests (section 2.7) | Written by the AI agent |
| `pyproject.toml` | Package metadata | Written by the AI agent; reviewed by the author |
| `CITATION.cff`, `.zenodo.json` | Citation metadata | Written by the author |
| `REUSE.toml` | The licence of every path | Written by the AI agent |
| `.gitignore`, `.gitattributes` | Settings for git | Written by the AI agent |
| `LICENSE`, `LICENSES/` | The texts of the Apache-2.0 and CC BY 4.0 licences | Standard texts |
| `witnesses/manifest.yaml` | The works and witnesses, with their sources and licences | Written by the author; reviewed by the AI agent |
| `witnesses/manifest.lock.yaml` | The revision, address and checksum of every input file | Generated (`pin`) |
| `cases/liu2007/`, `cases/wobe/` | The two case studies | See the next table |
| `census/asjp-v21/census.yaml` | The definition of the census | Written by the author; reviewed by the AI agent |
| `census/asjp-v21/checks.yaml` | The reason for each exception | Written by the author; reviewed by the AI agent |
| `census/asjp-v21/lists.csv`, `summary.csv` | The results of the census | Generated (`census`) |
| `census/asjp-v21/spotcheck/case.yaml` | A case file that compares the forms of six lists | Written by the AI agent |
| `census/asjp-v21/README.md` | The method and results of the census | Written by the author; reviewed by the AI agent |
| `pilot/README.md`, `pilot/n2_pilot_collation.py` | The pilot of section 5.3: its description and its script | Written by the AI agent |
| `pilot/*.csv` | The tables of the pilot | Generated by the pilot script, not by `langstemma` |

| Path in `cases/<case>/` | Content | How it was made |
|---|---|---|
| `case.yaml` | The sources and their layers, the varieties, the concept crosswalk, the collations and the options of the report | Written by the AI agent (first pass) and the author (second pass); reviewed by the author |
| `scribes/*.yaml` | Conventions of a transcriber; text rules of dataset editors | Written by the AI agent (first pass) and the author (second pass); reviewed by the author. `review import` writes the author's decision on each convention into the file |
| `apparatus/apparatus.csv` | The critical apparatus | Generated (`apparatus`) |
| `apparatus/first-pass.yaml` | The first pass of coding, with reasons | Written by the AI agent (first pass) and the author (second pass); reviewed by the author in the review workbook |
| `apparatus/second-pass.yaml` | Revisions after new evidence, and rows coded later | Written by the AI agent (first pass) and the author (second pass); reviewed by the author in the review workbook |
| `apparatus/review-workbook-en.xlsx` | The review workbook, as the author filled it in; its sheet names, instructions and codes are in English | Generated (`review export`, `review translate`), with the author's entries |
| `apparatus/review-log.csv` | Every change made in review, with the reviewer's name and the date | Generated (`review import`), from the author's entries |
| `apparatus/alignment.tsv`, `alignment-classes.tsv`, `alignment-classes.nex` | Loci by layers, with reading classes | Generated (`alignment`) |
| `archetype/sample.csv` | The loci checked in the printed source, with the readings and pages found there | Generated (`archetype export`, `archetype import`), with the author's entries |
| `archetype/sample-en.xlsx` | The same list as an English workbook | Generated (`archetype export --lang en`) |
| `paratext/visibility.yaml` | The audit of credits, licences and statements of source | Written by the AI agent; reviewed by the author |
| `metrics/` | The measures of section 1.7 | Generated (`metrics`) |
| `stemma/stemma.yaml` | The nodes and edges of the stemma, and the hypotheses | Written by the AI agent (first pass) and the author (second pass); reviewed by the author |
| `stemma/stemma.json`, `stemma.dot`, `stemma.svg`, `stemma.png`, `agreement.csv`, `variant-origins.csv` | The measured stemma and its drawing | Generated (`stemma`) |
| `report/` | The tables of a case report, as CSV and Markdown, and the figure of variant types | Generated (`report`) |

The Wobé case has no `scribes/` or `archetype/` folder and no files of coding or review: its scribe models are identities, every row of its apparatus is automatic, and its printed source was not consulted.

### 2.6 Package layout

```
src/langstemma/
  manifest/               manifest, lock file, pin, fetch, verify
  model.py, sounds.py     core entities; phonetic features from CLTS
  case.py                 case files and the sources they read
  adapters/               readers: CLDF, ASJP lists, tables, archetype samples
  align/                  loci and pairwise alignment
  scribes/                rule engine, text and sound-class scribes, presets,
                          orthography profiles, induced conventions
  collate/                projection, comparison and pre-coding
  apparatus/              apparatus rows, passes of coding, review log,
                          review workbook, codebook, archetype sample,
                          alignment table
  census/                 census of reused sources
  metrics/                measures of loss and visibility
  stemma/                 the stemma, its measures and its drawing
  report/                 tables and the figure of a case report
  paratext/               planned; the audit of credits and licences
                          is written by hand and read by metrics/
```

### 2.7 Tests

Run `pytest` from the root of the repository. Tests that need the real data or the CLTS catalogue run only after `langstemma fetch` has filled `cache/`; the other tests use small synthetic cases.

---

## Part 3. Case study 1: Liu, Wang and Bai (2007)

### 3.1 The tradition

Liu, Wang and Bai (2007) is a printed collection of core vocabulary from Chinese dialects. Two digital witnesses copy it. Below, **A** and **B** name them:

- **A: Lexibank's `liusinitic`** (version 1.4), a CLDF dataset with 19 varieties. Its Form column follows the notation of the book, with tone values and sandhi; its Segments column gives BIPA segments with citation tones only.
- **B: the ASJP Database**, with nine lists of the same varieties, all made by one transcriber. B is used in two CLDF releases of Lexibank's `asjp` dataset: release 19 (2020), with 40 items per list, and release 21.1 (2026), which carries version 21 of the database (2025). Below, "version 19" and "version 21.1" name these releases. Version 21.1 extends four lists: counted on the items that A also has, Beijing has 75, Jixi 86, Suzhou and Wenzhou 100 each, and the other five lists 40.

The case covers the nine varieties that both witnesses share. The book is in copyright. The author of this repository, the human researcher of section 1.3, checked readings against the book; the repository records only page references and short readings.

### 3.2 Collations

| Collation (in `cases/liu2007/case.yaml`) | Upstream → downstream | Scribe model |
|---|---|---|
| `liusinitic-asjp` | A's Segments → B's Form (version 21.1) | `asjpcode-forward`, with the conventions of B's transcriber |
| `liusinitic-asjp-v19` | A's Segments → B's list file, version 19 (counts only; not in the apparatus) | The same |
| `liusinitic-form-to-segments` | A's Form → A's Segments | Twelve text rules for the regular changes that A's editors made |
| `archetype-liusinitic` | The book, at the loci checked → A's Form | One rule: the book's underline under the tone value of a short tone is written `*` |
| `asjp-v19-to-v21` | B version 19 → B version 21.1 | Identity |
| `asjp-lists-to-form` | B's own list file → B's Form column | Identity |
| `asjp-reexpansion` | B's Form → B's Segments | The orthography profile of Lexibank's ASJP dataset |

The book has been checked at a sample of loci only, so A's Segments are used in place of the book (A is the stand-in). The apparatus codes the comparison with version 21.1, which has more items. The same scribe model, run against version 19, measures the stemma's edge from the book to B's first transcription. The transcriber's conventions were found in version 21.1.

### 3.3 Results

A locus counts as explained when at least one downstream reading equals a reading that the scribe model expects (section 1.5). The last column gives the stricter count.

| Collation | Loci explained by the scribe model | Same set of readings |
|---|---|---|
| B's own list file → B's Form column | 561 of 561 | 561 |
| B's Form → B's Segments | 561 of 561 | 561 |
| A's Segments → B's Form (version 21.1), ASJP's published transcription table alone | 283 of 561 (50.4%) | 266 |
| A's Segments → B's Form (version 21.1), with the 12 conventions the author accepted | 493 of 561 (87.9%) | 476 |
| A's Segments → B's list file (version 19), transcription table alone | 188 of 360 (52.2%) | 176 |
| A's Segments → B's list file (version 19), with the 12 conventions | 320 of 360 (88.9%) | 312 |
| A's Form → A's Segments | 1,797 of 1,818 (98.8%) | 1,795 |
| B version 19 → B version 21.1 | 342 of the 359 items that both have | 334 |
| The book → A's Form | 43 of the 80 loci checked | 43 |

**From version 19 to version 21.1** (collation `asjp-v19-to-v21`, kept out of the apparatus). The two versions share 359 items. At least one reading is the same at 342 of them, the readings are the same at 334, and the whole cell is identical at 333. In Beijing 二 'two', for example, `er / lioN` became `er / liaN`; the item counts as explained because `er` is kept. Version 21.1 adds 202 items, and one item of version 19 (Beijing 'come') has no reading in version 21.1.

**Transcription into ASJP code** (collation `liusinitic-asjp`, against version 21.1). The collation has 561 loci: 549 matched by variety and concept, and 12 more after a concept crosswalk, because the two witnesses link HAIR, RAIN and KNOW to Concepticon sets of different granularity. The apparatus records 70 variants on this edge: the 68 loci that the scribe model leaves unexplained, and two loci (Beijing 那 and 大) that the author recoded during the review (section 3.4). Thirty-one of the 70 are faults of A, the stand-in, and the stemma counts them apart from B's variants. At 23 of them, A departs from the book where B does not (22 checked in the book, one inferred from a parallel form). At 8 more, A's Segments drop by rule what B keeps, such as the r of erhua (type "loss in an upstream layer"). The other 39 variants are 10 added or dropped affixes, 7 notations, 7 typing errors, 6 different words, 4 misplacements, 2 emendations, 1 transcriber habit coded by hand, 1 choice among synonyms and 1 inconsistency between layers.

**Check against the printed book** (`cases/liu2007/archetype/`). The author checked 80 loci in the book. They form a purposive sample: the 50 loci that the first pass of coding marked for checking, and one more named in the case file; nine control loci, one in each variety, chosen among loci where all layers agree, preferably on pages that had to be read anyway; seven further Guilin forms; and 13 loci checked during the review. At the seven Guilin loci only the final was checked, and at five Beijing loci only the vowel; the rest of these readings is taken from A. A's Form departs from the book at 37 of the 80 loci (26 coded as typing errors, 11 as conventions). At 11, A's Form writes the Guilin final that the book prints as ɤŋ as ɤn. Four are Beijing forms where the book prints ᴀ, the letter that Sinologists use for the open central vowel (IPA has no letter of its own for it), and A's Form has ɑ, the open back vowel. The other 22 are slips of various kinds. These counts describe this check; they do not estimate how often A departs from the book elsewhere.

B has 24 of the 37 items. At each of them, on the feature where A departs, at least one reading of B agrees with the book, with these limits: at Jixi 看见 'see' only version 19 has the book's nasal vowel (`kho Cie*`; version 21.1 has `kho` alone); at Jixi 太阳 'sun' one of B's three synonyms has it; and at Jixi 星星 'star' and Loudi 虱婆子 'louse', B departs from the book in another feature. Meixian 肝 'liver' is the clearest case: the book prints kon³³, A's Form has lon³³, and B has `kon` in both versions. Unless B's transcriber had another source or corrected the slip independently, such a reading shows that B was not copied from A.

At two Beijing readings that the author judges to be errors of the book, 肚子 'belly' (printed tu⁵¹ tsʰɿ⁰, with an aspirated affricate) and 白 'white' (printed pɛ³⁵), A's Form follows the print and B has `tu ci` and `pai`. B's readings are coded as emendations (type EM): the page shows only what was printed, and the coding is a judgement about the sound. Among the 80 loci, the two witnesses share one departure from the book. In Suzhou 看 'see', the book prints køʰ, with the mark of aspiration after the vowel. A's Form keeps it there; A's Segments and B's version 19 (`khe`) put the aspiration on the consonant, a correction that any careful transcriber could make. Version 21.1 then drops the aspiration (`ke`). The nine controls agree with the book in both witnesses; they speak for these nine readings only.

**Inside A** (collation `liusinitic-form-to-segments`). A's Segments column differs from its Form column in regular ways: sandhi values and the mark for short tones are dropped, the r of erhua is dropped, medial vowels are written as glides, and some symbols are normalised to BIPA (for example ᴀ to a̠). Twelve rules, reconstructed from the files of the dataset, state these changes. They leave 21 variants between the two columns, and the check against the book decides nine of them. In four, the Segments restore the book's reading where the Form departs from it: Guilin 风 'wind' is fɤn in the Form and fɤŋ in the book. In one, A's Segments move the aspiration of Suzhou 看, as described above. The rules also drop vowels that the book prints: Suzhou iɪ, for example, becomes j ɪ in the Segments. B keeps these vowels.

**Measures** (`cases/liu2007/metrics/`). In the comparison of A's Segments with B's version 21.1, 35 pairs of concepts that A distinguishes become identical in B: 19 pairs differ only in tone, 10 are mergers that the ASJP code makes by design, and 6 come from slips or from differences between layers. Inside A, dropping the r of erhua merges five more pairs, such as Beijing 脚 FOOT and 角 HORN. When B's code is expanded back into BIPA, 52.5 per cent of the segments differ from A's, though all are valid BIPA. A credits all three authors of the book; B credits one.

**Stemma** (`cases/liu2007/stemma/`). The edge from the book to version 19 carries the counts of `liusinitic-asjp-v19` (320 of 360). A grey dashed line joins A's Segments to B's Form of version 21.1: it marks the comparison that the apparatus codes (493 of 561), which is not a step of copying. The stemma weighs four hypotheses:

| Hypothesis | Status | Main evidence |
|---|---|---|
| B was made from A rather than from the book | Rejected | B's version 19 (2020) is older than A's first release (2021), though A's editors may have worked from older files; B keeps sounds that A's Segments drop, such as the r of erhua; at the 24 of A's 37 departures that B has, B has the book's reading on the feature where A departs (at Jixi 'see' only in version 19) |
| A was made from B | Rejected | A has tone values and contrasts that B's code cannot carry |
| Each witness was made from the book, not from the other | Supported | Both cite the book; neither cites the other; among the 80 loci checked, they share one departure, a correction that could arise independently. This favours independent copying from the book over copying between the published witnesses; an earlier shared working copy is not excluded |
| B's affix differences entered in a revision after version 19 | Supported | At all five affix differences on items that version 19 has, version 19 agrees with A and the book; the affixes appear in version 21.1 |

**Tables** (`cases/liu2007/report/`, written by `langstemma report`). `variant-types.md` counts the rows of the apparatus on each edge of the stemma by cause; `apparatus-excerpt.md` gives six loci checked in the book, one for each kind of difference, as entries of a critical apparatus; `visibility.md` gives the audit of credits and licences. `variant-types.svg` draws the counts of four edges as bars. It leaves out the edge from the book to A's Form, because the 80 loci of that edge were chosen for checking, mostly where the first pass doubted a reading, so their shares do not describe A as a whole.

### 3.4 Review

The author reviewed 129 rows in the review workbook (every row coded by hand, and the rows added during the review), a sample of 49 automatic rows of the collation `liusinitic-asjp` (about one in ten from each combination of variety and pre-code), and all 18 transcriber conventions. The review changed 15 codes, coded one row that a rejected convention had left without a code, and changed the value of `departs` in one more row. By type before the review, the share of changed codes was 13 of 49 for transcriber habit, 1 of 10 for emendation, 1 of 13 for notation, and 0 for every other type. Of the 18 conventions, 12 were accepted and 6 rejected. The second pass of coding, made after the check against the book, had already changed the type of 13 of the 54 first-pass codes that it revised.

The record of the review is in `cases/liu2007/apparatus/`: `review-workbook-en.xlsx` (the filled workbook), `review-log.csv`, `first-pass.yaml` and `second-pass.yaml`.

### 3.5 Limits of the case

- The check against the book covers 80 loci. At the other loci, A's Segments still stand in for the book, so some of B's variants may be faults of A.
- One departure of A (Nanchang 骨头 'bone') is inferred from a parallel form in the book; that locus itself was not checked.
- The value of `departs` and the second pass of coding are the coder's judgements, reviewed by the author.
- The conventions describe one transcriber and nine varieties.

---

## Part 4. Case study 2: the Wobé list (a downstream check)

### 4.1 The tradition

Wobé (Wè Northern) is a Kru language of Côte d'Ivoire. The case follows one wordlist of it through three steps:

- **The printed source**: Hofer and Link (1980), a data sheet in *West African Language Data Sheets*, volume 2, edited by M. E. Kropp Dakubu. Its access is restricted, and it was not consulted.
- **ASJP**: the list `WOBE`, transcribed into ASJP code by Viveka Velupillai. It has 40 items: 30 have data, and 10 are marked `XXX` (no data). The list is the same in the CLDF releases 19 (2020) and 21.1 (2026); release 21.1 carries version 21 of the database (2025).
- **Hugging Face**: the dataset `TheReinventGuy/wobe-asjp-wordlist` (revision `ba9435b`; created on 18 September 2026 and last changed on 24 September 2026), with 30 rows. Its dataset card names ASJP as the source and presents the list as a small lexicon for normalisation and terminology checks in machine translation work.

The case applies the method to a second language family and to reuse in AI work. It measures one edge, from ASJP to Hugging Face. Step P8 of the protocol (section 1.3) is skipped, because the printed source was not consulted.

### 4.2 Collations

| Collation (in `cases/wobe/case.yaml`) | Upstream → downstream | Scribe model |
|---|---|---|
| `asjp-hf` | ASJP's list file, version 21.1, standing in for the web page → the Hugging Face rows | Identity. Both write synonyms in one cell, separated by commas; the reader splits them before comparing |
| `asjp-v19-to-v21` | ASJP version 19 → version 21.1 | Identity |

### 4.3 Results

The coding, the stemma hypotheses and the audit of this case are a first pass by the AI agent, reviewed by the author. All 30 rows of the apparatus are automatic; the author checked a sample of them, as for the main case.

**Forms.** All 30 rows of the Hugging Face dataset agree with the 30 items of the ASJP list that have data: the same forms and the same English glosses. The 10 items without data are left out. The rows keep ASJP's synonyms in one cell (for example `mo, amo*` for 'you'), as ASJP's list file and web page do; ASJP's CLDF release gives each synonym its own row. The list is the same in versions 19 and 21.1, so the content cannot show which version was copied, and the dataset card gives no version or date. The dates exclude one candidate: release 21.1 appeared on 25 September 2026, a day after the dataset's last change. The stemma therefore draws the source as the web page, version not stated, and measures the edge on release 21.1, which has the same list.

**Credits and statements** (`cases/wobe/paratext/visibility.yaml`). The card cites both authors of the data sheet, gives the licence of the ASJP database (CC BY 4.0), and states the transcription: "ASJP phonological transcription, not the current Wobé practical orthography". It does not name the transcriber or the editors of ASJP, gives no version of ASJP, and does not say that ASJP code leaves out tone. ASJP names the transcriber in its release.

| Witness | Transcription system stated | What is not encoded stated | Upstream witness and version stated | Printed source and all its authors | Licence related to the upstream terms | Transformations described |
|---|---|---|---|---|---|---|
| ASJP v21.1 (the list `WOBE`) | partial | no | yes | yes | no | partial |
| Hugging Face dataset | yes | no | partial | yes | yes | partial |

**Stemma** (`cases/wobe/stemma/`).

| Hypothesis | Status | Main evidence |
|---|---|---|
| The rows copy ASJP's list as the web page or a list file gives it | Supported | The card names the ASJP web page of the list; all 30 rows agree; synonyms share a cell, as in the list file |
| The rows were made from ASJP's CLDF release | Not supported | The CLDF release gives each synonym its own row. Rejoining the rows would give the same cells, so this is not ruled out. Release 21.1 cannot be the source: it appeared after the dataset's last change |
| The content shows which version of ASJP was copied | Rejected | The list is the same in versions 19 and 21.1; the dates exclude only release 21.1 |

Compared with the main case, this copy changes no form. The losses on this edge are in the statements that travel with the data: the name of the transcriber, the version of ASJP, and what ASJP code leaves out.

**Tables** (`cases/wobe/report/`): the rows on each edge counted by cause, also drawn as a figure, and the audit of credits and licences.

### 4.4 Limits of the case

- The case has one measured edge and 30 loci.
- The printed source was not consulted, so the edge from it to ASJP rests on ASJP's statement of source alone.
- The Hugging Face dataset is cited by its identifier. The audit describes what the card says; it does not rank datasets.

---

## Part 5. Further material

### 5.1 Census of reused sources in ASJP

A search of the source citations of the 11,540 lists in ASJP version 21 identified 337 lists that cite another public dataset as their source (NorthEuraLex, the Intercontinental Dictionary Series, the Austronesian Basic Vocabulary Database, the World Loanword Database and Wiktionary), and 205 lists digitised from a printed source that another public dataset also digitised (Koelle 1854, Liu et al. 2007, Beijing University 1964). The search looked for ten sets of markers, chosen in advance, in the bibliographic records linked to the lists; lists whose records the markers miss are not counted. Ten of the 337 lists also cite another source, so they were taken in part or in whole from the dataset. For the 205, the match shows that the printed source has another digital witness, not the route by which the ASJP list was made. Each match was checked: a first pass by the AI agent, reviewed by the author. The checks concern the statements of source; forms were compared for six lists only. The files are in `census/asjp-v21/`: `census.yaml` defines the search, `checks.yaml` records the reason for each exception, `lists.csv` and `summary.csv` hold the results, `spotcheck/` holds a check of the forms of six lists, and `README.md` explains the method. The check found eight slips in ASJP's own statements of source: seven URLs that lead to another language, such as a URL that names Veps for a Kalmyk list, and one WOLD entry with the title of another vocabulary.

### 5.2 A case planned for version 0.2

**Koelle (1854), *Polyglotta Africana***: a sample of 10 to 20 languages. ASJP holds lists transcribed from the 1963 reprint, and Lexibank holds a retro-standardised edition. The case tests whether the two share an intermediate copy. Koelle recorded his informants in Freetown around 1850, and most of them were liberated Africans (Hair 1965). The case report will state this context. The apparatus will not reproduce informants' personal details, and language names will follow Glottolog, with Koelle's names kept as recorded.

### 5.3 The pilot

The pilot of 3 November 2026 matched the two witnesses of the main case by variety and concept, before the toolkit existed. Its script and tables are kept unchanged in [`pilot/`](pilot/README.md).

---

## Data, licences and ethics

| Content | Licence |
|---|---|
| Code (`src/`, `tests/`, the pilot script) | Apache-2.0 |
| Documentation, manifest, apparatus and stemmata (`README.md`, `docs/`, `witnesses/`, `cases/`, `census/`) | CC BY 4.0 |
| Pilot tables (`pilot/*.csv`) | CC BY 4.0, with the credits of the source datasets |

`REUSE.toml` gives the licence of every path. Code examples in the documentation may also be used under Apache-2.0.

**Third-party data** are not stored in this repository. `witnesses/manifest.yaml` names each source, and `langstemma fetch` downloads it at the revision recorded in `witnesses/manifest.lock.yaml`. The witnesses of the two case studies are all published under CC BY 4.0:

- Wichmann, Søren, Eric W. Holman, Cecil H. Brown, Matthew S. Dryer and Qibin Ran (eds.). 2025. *The ASJP Database* (version 21). Used in the CLDF release `lexibank/asjp` v21.1 (25 September 2026; https://doi.org/10.5281/zenodo.22957986) and, for the earlier state of the lists, v19 (23 May 2020; https://doi.org/10.5281/zenodo.3840975).
- Liu Lili, Wang Hongzhong and Bai Ying. 2007. *Xiandai Hanyu fangyan hexinci, tezheng ciji*. Nanjing: Fenghuang. CLDF release `lexibank/liusinitic` v1.4 (https://doi.org/10.5281/zenodo.13254682).
- Hugging Face dataset `TheReinventGuy/wobe-asjp-wordlist`, revision `ba9435b`.

The manifest also lists the CLDF release `lexibank/polyglottaafricana` v2.2 (Koelle 1854), for the case planned for version 0.2, and the datasets that the census reads.

**Printed sources** are never scanned or uploaded here. For works in copyright, the apparatus and the archetype sample (`cases/<case>/archetype/`) record page references and short readings quoted for research. Such readings are not covered by the licences of this repository.

**Ethics.** The project uses published data only and involves no research participants. Case reports state the context in which historical materials were collected. The measures describe datasets and are not used to rank them.

---

## Citation

To cite the method, the toolkit or the case studies, please cite this release:

> Quan, Siyang. 2026. *langstemma: textual criticism for reused language datasets*. Version 0.1.0. Software. https://github.com/suyoatucl/langstemma. DOI: 10.5281/zenodo.24706338.

`CITATION.cff` gives the same reference in machine-readable form.

---

## Use of generative AI

The author used DeepSeek-V4-Pro, an open-source model running locally via Ollama, as a research assistant in this study. After the author had drafted most of the code and documentation of langstemma, the Python toolkit, the assistant reviewed and amended them with the author's consent. The assistant also carried out the first pass of coding in the critical apparatus and the review of the census, and verified the list of candidate references. The author designed this study, made all methodological decisions, wrote this document and is responsible for its content.

---

## References

- Anderson, Cormac, Tiago Tresoldi, Thiago Chacon, Anne-Maria Fehn, Mary Walworth, Robert Forkel and Johann-Mattis List. 2018. A cross-linguistic database of phonetic transcription systems. *Yearbook of the Poznań Linguistic Meeting* 4: 21 to 53.
- Forkel, Robert, Johann-Mattis List, Christoph Rzymski and Guillaume Segerer. 2024. Linguistic Survey of India and Polyglotta Africana: two retrostandardized digital editions of large historical collections of multilingual wordlists. *Proceedings of LREC-COLING 2024*.
- Greg, W. W. 1950. The rationale of copy-text. *Studies in Bibliography* 3: 19 to 36.
- Hair, P. E. H. 1965. The enslavement of Koelle's informants. *Journal of African History* 6(2): 193 to 203.
- Hofer, Verena and Christa Link. 1980. Wobe. In M. E. Kropp Dakubu (ed.), *West African Language Data Sheets*, vol. 2. Leiden: West African Linguistic Society and African Studies Centre.
- Maas, Paul. 1958. *Textual Criticism*. Translated by Barbara Flower. Oxford: Clarendon Press.
- Moran, Steven and Michael Cysouw. 2018. *The Unicode Cookbook for Linguists: Managing Writing Systems Using Orthography Profiles*. Berlin: Language Science Press.
- OpenStemmata. Encoding guidelines. https://openstemmata.github.io/guidelines.html
