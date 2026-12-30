---
name: technical-slides
description: "Build, update, restructure, and polish technical or scientific slide decks (especially LibreOffice .odp). Use when adding plots or vector SVG diagrams, rendering native math formulas, wiring internal slide links and back buttons, reorganizing sections and backups, refreshing figures, writing English Presenter Console speaker notes, or auditing layout and terminology."
---

Workflow for building and iterating on technical or scientific presentations so every revision stays reproducible, accurate, and visually clean.

Before executing the relevant branch, read the disclosed reference:
- Read [`VISUAL-STYLE.md`](VISUAL-STYLE.md) for the default visual design tokens and slide layout archetypes, and reuse [`templates/odp_kit.py`](templates/odp_kit.py) as the starting builder library.
- Read [`ODP-MECHANICS.md`](ODP-MECHANICS.md) before programmatically reading, patching, or exporting any `.odp` file.
- Read [`STYLE-AND-TONE.md`](STYLE-AND-TONE.md) when drafting new slide copy, renaming titles, or auditing terminology and cross-references.

## Step 1: Intake and lock-safe baseline

1. Inspect the target slides directory for LibreOffice lock files (`.~lock.<name>.odp#`) and recent modification times.
   - When a deck is locked, write a new versioned file (`<name>_vN.odp`) instead of overwriting it.
   - When the user saved manual edits after the last scripted build, base the next build on that user-saved file and preserve every custom edit (dates, footers, manually added inset plots).
2. Inventory local plot directories and PDFs before fetching anything from remote hosts.
3. When the user has not yet chosen which plots belong in the main deck versus Backup, group the available plots and ask via structured multiple-choice questions with a concrete recommendation, then wait for the selection.

Completion criterion: base file, output path, custom edits to preserve, and plot selection are confirmed.

## Step 2: Structure the narrative before polishing

1. Order sections for the audience (for example: recap/open questions for series updates, methods and fixes, baseline results, diagnostics and studies, conclusion, backup).
2. Assign stable semantic `draw:name` identifiers to key slides (such as `Divider_Part1`, `Part1_PtBinMerge_Fix`, `Backup_PtBin9_Symptom`) so internal jump links survive insertions and reorders.
3. Add Part divider slides with a bottom progress-pill bar whose count, labels, slide ranges, and `#<draw:name>` targets match the actual sections.
4. Omit any `"Backup"` prefix from Backup slide titles so the presenter can move slides freely between main and backup.
5. Size plot grids to match comparison density: 2x2 for four-way comparisons, compact 3x3 for up to nine plots with an empty cell reserved for notes, and move dense secondary breakdowns (such as per-bin uncertainty grids) to Backup.
6. Pick plots that directly prove the bullet text: matched axes for before/after comparisons, and fit-binning or fine-binning post-fit plots when showing a residual or excess.

Completion criterion: the exact slide map (main, dividers, closing, backup) and plot assignments are fixed.

## Step 3: Build deterministically with explicit styles

1. Use a repeatable Python builder script starting from [`templates/odp_kit.py`](templates/odp_kit.py) (which implements [`VISUAL-STYLE.md`](VISUAL-STYLE.md)) instead of ad-hoc one-off XML edits so subsequent reorders, plot refreshes, and wording sweeps remain reproducible.
2. Apply [`ODP-MECHANICS.md`](ODP-MECHANICS.md) for explicit style registration, caption-matched image replacement, hanging indents, unified table typography, and atomic ZIP plus manifest updates.
3. Render display equations as native ODF Math OLE objects via `MathObjectStore`, `compile_and_measure`, and `add_math_fit`, and format inline subscripts, superscripts, and italic math variables with `style:text-position` spans instead of raw ASCII underscores or carets (see [`ODP-MECHANICS.md`](ODP-MECHANICS.md) and [`VISUAL-STYLE.md`](VISUAL-STYLE.md)).
4. Wire clickable internal `#<draw:name>` links on outline ranges, divider pills (`pill_targets`), main-to-Backup references, and Backup return pills (`add_back_pill`), and embed color-matched vector SVG flowcharts via `PictureStore` for method diagrams. Link external code lines and prior talks instead of pasting bare MR/PR numbers.
5. Apply [`STYLE-AND-TONE.md`](STYLE-AND-TONE.md) for neutral scientific phrasing, explicit physical units, clean internal-reference updates, and removal of internal IDs and placeholders.
6. Write English Presenter Console speaker notes into `<presentation:notes>` for every slide (main, divider, closing, and backup) using `set_speaker_notes` and `sync_notes_page_numbers` from [`templates/odp_kit.py`](templates/odp_kit.py), following the notes format in [`STYLE-AND-TONE.md`](STYLE-AND-TONE.md).
7. Pass `prune_unused_pictures=True` to `save_odp_atomic` when refreshing or removing plots so stale unreferenced media does not bloat the archive.

Completion criterion: the builder script runs with exact assertions passing on every targeted edit and writes the output `.odp`.

## Step 4: Programmatic audit and visual verification

1. Run a programmatic audit checking all of the following:
   - `mimetype` is the first ZIP entry and stored uncompressed (`ZIP_STORED`).
   - Exact expected slide count.
   - Zero missing image references in the ZIP archive and `META-INF/manifest.xml`, zero unreferenced `Pictures/` files, and `image/svg+xml` media type for every embedded `.svg`.
   - Every `<draw:object xlink:href="./Object N">` reference has both `Object N/content.xml` and `Object N/settings.xml` in the ZIP archive plus all three manifest entries (`Object N/` as `application/vnd.oasis.opendocument.formula`, and both XML files as `text/xml`).
   - Preserved image count on any custom-edited slide.
   - Consistent table font family across every `<table:table>` span.
   - Zero informal or banned terms, zero leftover placeholders, and zero `"Backup"` prefixes on Backup titles.
   - Consistent internal `Part` and `Slide` cross-references (leaving external talk citations intact), zero broken internal `#anchor` links, and accurate single-slide numbers on link labels via `audit_internal_links`.
   - Non-empty `<presentation:notes>` on every slide, `draw:page-number` matching the 1-based slide index, and speaker notes free of banned terms or stale numbers and references.
2. Export the deck to PDF with headless LibreOffice using an isolated user profile, rasterize every created or modified slide to PNG, and inspect every rendered PNG with an image reader. Check for text overflow, clipped cards, wrapped titles or captions, fallback graphics styles, misaligned tables, unstretched equation proportions with Georgia math typography, clean inline subscripts and superscripts, crisp SVG diagrams, missing glyphs on button or arrow symbols (avoid `↩` in Georgia), unwanted underlines on pill links, and unwanted text baked into embedded plot images.
3. Fix every defect found, re-run both audits, and re-inspect the affected PNGs.

Completion criterion: the programmatic audit passes with zero failures and every created or modified slide is visually verified clean.
