# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Purpose

This directory handles acquisition and post-correction of OCR texts from the Bulletins et Mémoires of the Société Archéologique de Touraine (SAT), digitised by the BnF and available on Gallica.

## Fetching OCR texts

```bash
# From this directory, with the parent venv activated
python fetch_bulletins.py
```

This script pulls ALTO XML from the Gallica API for every issue of the SAT periodical (`ark:/12148/cb34429572f`) and writes one `.txt` file per issue into `textes/`.

`textes/` is not part of this repository: it is a clone of the private repository
`clemsciences/sat-bulletins` (ignored here), which holds the full text, member lists included.
Texts and their corrections are committed there, never here. Files already present are skipped. The script enforces a 10-second delay between requests to avoid rate-limiting.

Output filename convention: `{year}_{ark_id}.txt` (e.g. `1915_bpt6k6551764f.txt`).

## Masking members' names and addresses

The member lists printed in the bulletins (general list at the start of a volume, "Liste des
nouveaux membres admis en …", composition of the bureau) must never be shown or shared (see
`RIGHTS.md`). The private corpus keeps them in full; `build_corpus.py` masks them entry by entry
when it builds the search index (`anonymiser_membres.masquer_pages`): a member's name becomes
`<membre/>` and their address `<adresse/>`. Section titles, functions (président, trésorier…),
institutions and association names are kept. Names and addresses elsewhere (minutes, articles)
are not touched. A list is detected from its title or from the shape of its pages (address
density and "NAME (First name)," entries), up to the "Sociétés correspondantes" section, which
is left intact.

Anything else derived from the texts and made public must go through the same masking:

```bash
python anonymiser_membres.py --essai FILE…   # dry run on copies, prints a summary
python anonymiser_membres.py FILE…           # masks the given files in place (idempotent)
```

Never mask the files of the private corpus itself, and never quote a member list entry in this
repository (code, docs, commits, issues).

Known limit: new members presented during a session ("Présentations… comme membres
correspondants : M. X, address…") are part of the minutes and are not masked.

## OCR correction workflow

For each file to correct, three artefacts are produced alongside the corrected file itself:

| Artefact | Location | Description |
|----------|----------|-------------|
| Original backup | `textes/fixes/{basename}.txt` | Verbatim copy before any correction |
| Corrected file | `textes/{basename}.txt` | Replaces the original in place |
| Sed documentation | `textes/fixes/{basename}-sed.md` | All corrections expressed as `s/old/new/g` sed commands |
| Summarisation | `textes/fixes/{basename}-fix-summarization.md` | Categorised description of every correction category with counts |

When corrections are too complex for sed (context-dependent, multi-line, regex with backreferences), a standalone Python fix script is written instead: `textes/fix_{year}[_{ark}].py`. The sed file still documents the intent; the Python script is the implementation.

## Common OCR error patterns in this corpus

These recur across all pre-1950 issues and should be checked for every new file:

- **Roman numeral ordinal suffix** `e` misread as `c`, `°`, `«`, `»`, `*`, `'`, `"` → e.g. `xviie` corrupted as `xvnc`, `xvn°`, `xvnie`
- **`ii` → `n`**, **`iii` → `m`** inside Roman numerals → `xviie` → `xvne`, `xviiie` → `xvme`
- **`Mgr`** (Monseigneur) misread as `M9r`, `Msr`, `Mg"r`
- **`p`** misread as `jD`, `j)`, `jj`
- **`Saint-`** → `Sainl-` (`t` → `l`)
- **`Dr`** → `D 1'` or `D 1'`
- Stray symbols inside proper names and words (inserted `*`, `fi`, `fj`, `£`, `U`, `Q`, `$§`)

## Full-text search

`indexation/` + `build_corpus.py` turn `textes/*.txt` into one document per page
(`index/pages.jsonl`), which `index_meilisearch.py` pushes into Meilisearch for the
`/bulletins/…` routes of the Flask API. Entities come from a gazetteer (SAT 2004
publication table + Indre-et-Loire communes), periods from rules that also handle the OCR
mangling of Roman numerals listed above. See `README-RECHERCHE.md`.

Note for any new fetching work: `fetch_bulletins.py` drops empty views, so a line index in
`textes/*.txt` is **not** a Gallica view number.

## Legal context

The OCR texts are fetched from Gallica under the TDM (text and data mining) exception (art. L.342-3-1 CPI). The use is analytical (no model training). The search service itself is restricted to authenticated users.

Since 21 November 2026, the BnF (orally) and the SAT, as publisher, agree that data drawn from the bulletins may be shared beyond the circle of volunteers (e.g. in the game "Tours à travers les âges"). Limits that still apply:

- the BnF agreement still has to be obtained in writing, and the SAT decision recorded;
- authors' rights: without a transfer of rights to the SAT, texts by authors who died less than 70 years ago may only be quoted briefly, with the author's name and the reference;
- personal data: member lists and members' addresses printed in the bulletins are never shown or shared — the corpus lives in a private repository and is masked when indexed; strip them from anything else made public.

See `RIGHTS.md` for the full legal analysis and its 21 November 2026 update.

## Research context

See `README-AI.md` for the three research questions (OCR post-correction evaluation, RAG information retrieval, named entity recognition) and the evaluation protocol (CER/WER against human reference transcriptions).
