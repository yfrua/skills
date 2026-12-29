# ODP Mechanics Reference

Technical rules for reading, patching, rebuilding, and visually verifying LibreOffice `.odp` decks programmatically.

## Explicit style registration

LibreOffice rewrites automatic style names (for example, `gr_card` becomes `gr1`, `T_title` becomes `T1`) on every save. Explicitly register every graphic, text, paragraph, table-column, table-row, and table-cell style your builder uses inside `office:automatic-styles`. Missing styles fail silently and render as default green boxes with 18pt text.

## Atomic ZIP and manifest integrity

- Write the rebuilt `.odp` to a temporary file in the target directory and move it atomically into place.
- Write `mimetype` as the very first ZIP entry with `ZIP_STORED` (uncompressed); compress every other entry with `ZIP_DEFLATED`.
- Register every newly added image under `Pictures/` inside `META-INF/manifest.xml` with `manifest:media-type="image/png"`.

## Hanging indents and XML whitespace

ODF collapses leading spaces inside `<text:span>`. Implement bullets, sub-bullets, and numbered sub-items with dedicated paragraph styles using `fo:margin-left` and negative `fo:text-indent` instead of leading spaces.

## Consistent table typography

Declare `<style:font-face>` entries for every typeface inside `<office:font-face-decls>` in both `styles.xml` and `content.xml` (otherwise LibreOffice falls back to a default sans-serif font). Set `style:font-name` (along with matching Asian and complex font sizes and weights) explicitly on table header and cell text styles to match the deck's primary typeface. Verify across every `<table:table>` span during the programmatic audit.

## Caption-matched image replacement

Slide XML frame order frequently differs from visual reading order (for example, frames ordered `2..7, 1`). Match each `<draw:image>` to its immediately preceding caption frame text rather than indexing frames positionally.

## Aspect-ratio preservation and baked-in plot titles

- Check image pixel dimensions before swapping images in place so plots keep their native aspect ratio without stretching.
- When an embedded matplotlib PNG contains an unwanted suptitle over a white top margin: inspect non-white ink row bands with PIL, paint only the top white suptitle band `(255, 255, 255)` while keeping the exact image dimensions and leaving the plot area bit-for-bit untouched, then overlay a centered vector ODF caption frame in that white band.

## Span-safe text patching

Confirm each target substring lives inside a single `<text:span>` before running string replacement. Assert exact replacement counts on every edit so missed replacements fail immediately instead of skipping silently.

## Headless LibreOffice visual verification

Always pass an isolated user profile so headless export never collides with an active desktop LibreOffice session:

```bash
soffice -env:UserInstallation=file:///tmp/lo_profile_slides --headless --convert-to pdf --outdir <out_dir> <deck.odp>
pdftoppm -png -r 150 -f <start> -l <end> <out_dir>/<deck>.pdf <out_dir>/slide
```

## Presenter Console speaker notes

- LibreOffice Impress reads Presenter Console and Notes View text from a `<presentation:notes>` child inside each `<draw:page>`.
- Include both a `<draw:page-thumbnail presentation:class="page" draw:page-number="<1-based index>"/>` and a `<draw:frame presentation:class="notes" presentation:user-transformed="true">` containing a `<draw:text-box>` with one `<text:p>` element per line.
- For decks built from scratch, declare a portrait `PM0` page layout (`21cm x 29.7cm`) and attach `<presentation:notes style:page-layout-name="PM0">` inside `<style:master-page>` in `styles.xml`.
- Whenever slides are inserted, removed, or reordered, re-sync `draw:page-number` on every `<draw:page-thumbnail>` inside `<presentation:notes>` to match the 1-based slide index.
