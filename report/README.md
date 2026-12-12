# CSC 301 final report

Start with **report.pdf** to review the manuscript. Edit **report.tex** for revisions.

The reviewed PDF has 14 pages of main content (including the abstract and integrated
exhibits), a separate title page, one reference page, and one reproduction appendix:
17 pages total. Body text is double-spaced, 12 pt Times New Roman on US Letter with
one-inch margins; exhibit captions and tables use single spacing. Six figures and
three tables accompany the relevant methods, results, and demo discussion. Three
short code excerpts explain the distance kernels, exact minimizers, and wider sums.
The repository URL appears on the title page, in the references, and in the appendix.

`charts.pdf` is a separate seven-page collection of the same six figures and three
tables. Edit shared exhibit files under `exhibits/` to update both documents.

The analysis expands the completed presentation using the November 27 archived
experiments. No new scientific experiments were run to prepare this report.
All figures describe a constructed stress grid, not real-world error rates.

## Files

- `report.tex`: portable XeLaTeX source, with references in `thebibliography`.
- `report.pdf`: compiled review copy with integrated figures and tables.
- `charts.tex` and `charts.pdf`: standalone collection of all exhibits.
- `exhibits/`: shared LaTeX figures, captions, and tables used by both documents.
- `layout.tex`: shared float placement settings.
- `report-overleaf.zip`: both LaTeX documents, shared inputs, and vector figures.
- `figures/`: six Matplotlib charts, each supplied as vector PDF and 240 dpi PNG.
- `tables/`: underlying chart counts, demo values, and SHA-256 hashes of primary inputs.
- `make_figures.py`: analysis and chart regeneration from the archived raw CSVs.
- `build_pdf_offline.py`: macOS fallback for the locally cached Tectonic subset.

## Standard LaTeX build

From this directory, use a complete TeX installation:

```sh
latexmk -xelatex report.tex
latexmk -xelatex charts.tex
```

Alternatively:

```sh
tectonic report.tex
tectonic charts.tex
```

On Overleaf, upload `report-overleaf.zip`, then select XeLaTeX. Choose
`report.tex` or `charts.tex` as the main document. Retain `layout.tex`, `exhibits/`,
and `figures/` alongside both sources. The source selects Times New Roman when installed and otherwise TeX
Gyre Termes. Font substitution can change pagination slightly; recheck the body
page count after editing or rebuilding on another system.

## Local offline build

The available Tectonic cache is missing `size12.clo`, `fontspec`, `setspace`,
`caption`, and `hyperref`. Its network bundle download was unavailable.
The included review PDF was compiled with:

```sh
python3 report/build_pdf_offline.py
python3 report/build_pdf_offline.py charts
```

Run that command from the repository root. The fallback reads the same manuscript,
uses native XeTeX font declarations and explicit 12 pt type with 24 pt body leading,
and uses only cached packages. It creates and removes its temporary source and
font copies. The project repository URL is clickable in the offline PDF; other printed URLs
remain plain text.
The standard source uses normal packages and enables hyperlinks. Body wording,
equations, statistics, references, and chart assets are shared between both builds.

## Regenerate charts

From the repository root, with NumPy and Matplotlib installed:

```sh
python3 report/make_figures.py
```

The script requires local raw data under `results/preliminary-main-2026-11-27/`
and `results/centered-precision-controlled-2026-11-27/`, plus the committed
benchmark summaries and `visualizer/scenarios.js`. Raw data are ignored by Git;
they must be transferred separately to regenerate figures on another machine.
The included PDFs allow manuscript compilation without these measurements.

Generation checks all pooled main and controlled follow-up correctness counts
against the saved summaries and verifies the Hamming query agreements. CSVs
retain denominators; missing unique minima are not interpreted as zero errors.

## Review focus

Check the author/course details, your description of the demo, and whether you
want a more personal explanation of the motivation. The report preserves the
presentation's result counts and adds qualifications about stored versus original
geometry, selected follow-up cases, CPU-only scope, and incomparable timing tasks.
It makes no assertion about the merge status of external pull requests.
