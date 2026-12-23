# Changelog

All notable changes to this fork of the Middle-Earth Genealogy Project are
documented here. The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [Unreleased]

### Added

- **Genealogy data** (135 new individuals and 23 new families across the
  source files, plus their merged copies in `arda.ged`):
  - `atani.ged`: 82 individuals and 14 families from the later houses and
    lines of Men, with additional dates, 5 titles and a place detail.
  - `eldar.ged`: 20 individuals and 2 families among the Elves, including
    12 titles and 3 dates.
  - `periandi.ged`: 20 individuals and 4 families among the Hobbits, with
    6 dates and 1 title.
  - `atanatari.ged`: 11 individuals, 2 families and 1 date among the Fathers
    of Men.
  - `casari.ged`: 2 individuals (Durin VII and Narvi) and 1 family among the
    Dwarves.
  - `arda.ged`: the merged file was extended by 130 individuals and 22
    families, and now contains 854 individuals and 425 families.
- 16 additional `NAME` lines (aliases and alternate forms) in the source
  files, 32 across all files when `arda.ged` is included.
- `LICENSE`: the full Creative Commons Attribution-ShareAlike 4.0
  International license text.
- `SOURCE-README.md`: the original upstream README, kept for reference.
- `.gitignore` for local editor/agent files (`.opencode`, `AGENTS.md`) and
  Python artifacts (`__pycache__/`, `*.py[cod]`, `.venv/`).
- `scripts/gedcom_validator.py`: a dependency-free GEDCOM 5.5.1 structural
  validator. It checks line syntax, level numbering, `HEAD`/`TRLR` records,
  duplicate record IDs, dangling or mistyped cross-references, family links
  in both directions, `SEX` values and date formats. It reports errors and
  warnings and exits non-zero on errors (`--strict` also fails on warnings).
- `tests/test_gedcom_validator.py`: 19 unit and integration tests, including
  a check that every `.ged` file in the repository has no validation errors.
- `.github/workflows/validate-gedcom.yml`: CI that validates all GEDCOM
  files and runs the test suite on every push to `master`, every pull
  request, and on manual dispatch.

### Changed

- `HEAD`/`SOUR` in every `.ged` file now points to this fork
  (`github.com/MHShokuhi/middle-earth-genealogy-project`) instead of the
  upstream repository.
- `eldar.ged` and `arda.ged`: the second name of Legolas of Gondolin was
  changed from `Legolas (elf of Gondolin)` to `Laiqalassë`, and
  `Elf of Gondolin` is now stored as a `TITL` instead of part of the name.
- `README.md` rewritten: it now identifies the project as an amended fork,
  links to the preserved upstream README and to this changelog, and keeps the
  CC BY-SA 4.0 license notice.

### Fixed

- Added the missing `FAMC`/`FAMS` back-links so that every family link is
  recorded on both sides: Gelmir son of Guilin (`eldar.ged`, `arda.ged`),
  Thorin Stonehelm (`casari.ged`, `arda.ged`), Dorlas (`arda.ged`), Halfred
  Gamgee (`periandi.ged`, `arda.ged`) and Gorbulas Brandybuck
  (`periandi.ged`, `arda.ged`). The families still list only the known
  parent; no spouse was invented.

- Removed the unconnected `Gilbarcid` duplicate records (`arda.ged`,
  `atani.ged`); the connected character is `Gilbarad`, father of Ivorwen.
- `Aragorn` is now `NATI man` instead of `NATI elf` in `arda.ged`,
  `atani.ged` and `eldar.ged`.
- Birth and death years aligned with Tolkien Gateway: Beleg the Archer
  (death FA 489), Morwen (death FA 501), Hundar (birth FA 418), Brodda
  (death FA 496), Gundor (death FA 455), Hareth (birth FA 420), Thingol
  (death FA 503), Rosamunda Took (birth SR 1338), Odovacar Bolger (birth
  SR 1336), Arathorn I (birth TA 2693), Arvedui (death TA 1974) and
  Vidumavi (death TA 1332).

### Removed

- The orphaned `Took /II/` placeholder from `arda.ged` and `periandi.ged`:
  it had no given name, dates or family links and could not be identified
  among the four existing Took II characters.

### Notes

- All files remain GEDCOM 5.5.1, UTF-8, lineage-linked.
- All six `.ged` files now validate with no errors and no warnings:
  `python scripts/gedcom_validator.py *.ged`.
- Wulf and Fréca keep `NATI rohirrim`: Tolkien Gateway calls them
  Dunlendings, but `dunlending` is not an existing `NATI` value, so no new
  value was invented.
