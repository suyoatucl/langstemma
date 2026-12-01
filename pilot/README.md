# Pilot, 3 November 2026

A first collation of two published witnesses of one printed source:

- **Work**: Liu Lili, Wang Hongzhong and Bai Ying. 2007. *Xiandai Hanyu fangyan hexinci, tezheng ciji* [Collection of basic vocabulary words and characteristic dialect words in modern Chinese dialects]. Nanjing: Fenghuang.
- **Witness A**: Lexibank `liusinitic` (CLDF; BIPA segments with tone values).
- **Witness B**: the ASJP Database v21 as published in Lexibank `asjp` (CLDF; ASJP code in the Form column, BIPA re-expanded by Lexibank in the Segments column).

The script was written before the toolkit and is kept as it was. It uses the Python standard library only.

## Files

| File | Content |
|---|---|
| `n2_pilot_collation.py` | Downloads the CLDF tables, aligns entries by variety and Concepticon ID, writes the two tables and prints counts |
| `n2-pilot-collation.csv` | 549 aligned entries in nine varieties |
| `n2-pilot-homophones.csv` | 45 concept pairs that share one ASJP form, with how witness A separates them |

Run it with `python3 -I n2_pilot_collation.py OUTDIR`. The downloads are cached in `OUTDIR/cache/`.

## Versions

The script reads the `master` branches. On 4 November 2026 the cached files were identical to `lexibank/asjp` v21.1 (commit `cf4bf0d`) and `lexibank/liusinitic` v1.4 (commit `54f6742`), and a second run gave the same counts. The pinned versions are listed in `witnesses/manifest.lock.yaml`.

## Results and corrections

| Measure | Count |
|---|---|
| Aligned entries | 549 |
| Entries with tone values in witness A | 549 |
| Entries with tone values in witness B | 0 (the ASJP code does not encode tone) |
| Concept pairs with one shared ASJP form | 45 |
| of which distinguished only by tone in witness A | 18 |
| of which distinguished by segments in witness A | 15 |
| of which identical in witness A | 12 |
| Entries whose number of space-separated units differs | 17 |

A review on 4 November 2026 found three limits in these counts:

1. The 15 pairs "distinguished by segments" mix three things. Eleven are segment mergers, such as Beijing EAT and KNEE. Three involve a different word or a misplaced form: Jixi ALL and MANY both read `t3`; Jixi BITE and EAT both read `Chie7`; Wenzhou ROUND reads `yi bu`, the form for ALL. One pair comes from an inconsistency inside witness A: Meixian FISH has the Form `n̩¹¹` but the Segments `n n̩ ¹¹`.
2. The 17 entries count space-separated units, not syllables, and compare the first form only. ASJP sometimes writes two syllables as one unit (Harbin LEAF `iEci`), so some of these differences concern segmentation only.
3. Pairs are counted as combinations, so three concepts with one shared form give three pairs.

The toolkit replaces these counts with the classification described in the main README.

## Sources and licences

Both tables contain readings from datasets published under CC BY 4.0:

- Wichmann, Søren, Eric W. Holman, Cecil H. Brown, Matthew S. Dryer and Qibin Ran (eds.). 2025. *The ASJP Database* (version 21).
- Liu, Wang and Bai (2007), as digitised in Lexibank `liusinitic`.

The tables are shared under CC BY 4.0 with these credits. The script is under Apache-2.0.
