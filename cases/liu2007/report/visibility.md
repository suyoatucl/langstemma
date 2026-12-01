# Visibility audit: Liu, Wang and Bai (2007): Lexibank liusinitic and the ASJP Database v21

Values: yes, partial or no (`metrics/visibility.csv`, from the audit in `paratext/`).

| Witness | Transcription system stated | What is not encoded stated | Upstream witness and version stated | Printed source and all its authors | Licence related to the upstream terms | Transformations described |
|---|---|---|---|---|---|---|
| A: Lexibank liusinitic v1.4 | partial | no | partial | yes | no | partial |
| B: ASJP v21.1 (the nine lists from Liu et al. 2007) | partial | no | yes | partial | no | partial |

## Notes

### A: Lexibank liusinitic v1.4

- **Transcription system stated**: partial. The Segments are declared BIPA (README badges; TRANSCRIPTION.md lists the segments). The notation of the Value column, taken from the book (tone digits, ⁻ for sandhi, * for the underline of short tones), is not explained.
- **What is not encoded stated**: no. Nothing says that the Segments drop sandhi values, the short-tone mark and the r of erhua. The changes show only in the source/target notes of raw/words.tsv.
- **Upstream witness and version stated**: partial. The book is cited (one edition exists). The digitised data are said to be downloaded on 2021-07-24 (raw/README.md), without naming where from.
- **Printed source and all its authors**: yes. All three authors are cited.
- **Licence related to the upstream terms**: no. The dataset is CC BY 4.0. The terms of the book, which is in copyright, are not mentioned.
- **Transformations described**: partial. FORMS.md describes the value-to-form step in general terms; raw/prepare.py contains the segmentation code. The choices it makes (glides, erhua, sandhi) are not described in prose.

### B: ASJP v21.1 (the nine lists from Liu et al. 2007)

- **Transcription system stated**: partial. The Segments are described as BIPA (TRANSCRIPTION.md), but the ASJP code of the Form column is not described in the release. Guidelines.pdf (2007) covers the choice of words only.
- **What is not encoded stated**: no. Nothing in the release says that ASJP code leaves out tone, length and the like.
- **Upstream witness and version stated**: yes. Each list cites the book (author, year, title, publisher) in sources.bib, and the transcriber (Qibin Ran) in languages.csv.
- **Printed source and all its authors**: partial. One of three authors is cited (刘俐李).
- **Licence related to the upstream terms**: no. The dataset is CC BY 4.0. The terms of the book are not mentioned.
- **Transformations described**: partial. FORMS.md and etc/orthography.tsv describe the CLDF conversion and the re-expansion into BIPA. The transcription from the book into ASJP code is not described.
