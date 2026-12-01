# Visibility audit: Wobé: the ASJP list WOBE and its copy on Hugging Face

Values: yes, partial or no (`metrics/visibility.csv`, from the audit in `paratext/`).

| Witness | Transcription system stated | What is not encoded stated | Upstream witness and version stated | Printed source and all its authors | Licence related to the upstream terms | Transformations described |
|---|---|---|---|---|---|---|
| ASJP v21.1 (the list WOBE) | partial | no | yes | yes | no | partial |
| Hugging Face: TheReinventGuy/wobe-asjp-wordlist | yes | no | partial | yes | yes | partial |

## Notes

### ASJP v21.1 (the list WOBE)

- **Transcription system stated**: partial. As for the whole release: the Segments are described as BIPA (TRANSCRIPTION.md), but the ASJP code of the Form column is not described in the release.
- **What is not encoded stated**: no. Nothing in the release says that ASJP code leaves out tone, length and the like. ASJP code has no symbols for tone, so the list records none.
- **Upstream witness and version stated**: yes. The list cites the data sheet (authors, year, title, editor, publisher) in sources.bib and raw/sources.csv, and its transcriber, Viveka Velupillai, in cldf/languages.csv and raw/sources.csv (VV). The Zenodo record of v21 lists her as a data collector.
- **Printed source and all its authors**: yes. Both authors are cited. The editor of the volume, M. E. Kropp Dakubu, is named in the title field.
- **Licence related to the upstream terms**: no. The dataset is CC BY 4.0. The terms of the printed data sheet are not mentioned.
- **Transformations described**: partial. As for the whole release: FORMS.md and etc/orthography.tsv describe the CLDF conversion and the re-expansion into BIPA. The transcription from the data sheet into ASJP code is not described.

### Hugging Face: TheReinventGuy/wobe-asjp-wordlist

- **Transcription system stated**: yes. The card says that the forms are an 'ASJP phonological transcription, not the current Wobé practical orthography', and that converting them into the orthography of a project needs review by a Wobé linguist. It does not describe ASJP code or point to a description.
- **What is not encoded stated**: no. The card does not say what ASJP code leaves out, such as tone.
- **Upstream witness and version stated**: partial. The card names the ASJP web page of the list (https://asjp.clld.org/languages/WOBE) but no version of ASJP and no date of download. It says that the downloaded ASJP record is kept 'in the project repository' without naming that repository; the dataset's own repository holds only the card and data.jsonl. The transcriber is not named.
- **Printed source and all its authors**: yes. The card cites 'Hofer and Link (1980), West African language data sheets, vol. 2': both authors, by surname. The title of the data sheet, the editor of the volume and the publisher are not given.
- **Licence related to the upstream terms**: yes. The card gives 'CC BY 4.0 for the ASJP database', the licence of its upstream witness. It does not name the editors of the database, and it does not mention the terms of the printed data sheet.
- **Transformations described**: partial. The card says that data.jsonl gives one row per ASJP concept so that the Hugging Face viewer and datasets.load_dataset() can read it, and that there are 30 rows. It does not say that the 10 items without data were left out or that synonyms stay in one cell.
