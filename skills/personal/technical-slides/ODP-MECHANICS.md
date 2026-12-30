# ODP Mechanics Reference

Technical rules for reading, patching, rebuilding, and visually verifying LibreOffice `.odp` decks programmatically.

## Explicit style registration

LibreOffice rewrites automatic style names (for example, `gr_card` becomes `gr1`, `T_title` becomes `T1`) on every save. Explicitly register every graphic, text, paragraph, table-column, table-row, and table-cell style your builder uses inside `office:automatic-styles`. Missing styles fail silently and render as default green boxes with 18pt text.

## Atomic ZIP and manifest integrity

- Write the rebuilt `.odp` to a temporary file in the target directory and move it atomically into place.
- Write `mimetype` as the very first ZIP entry with `ZIP_STORED` (uncompressed); compress every other entry with `ZIP_DEFLATED`.
- Register every newly added image under `Pictures/` inside `META-INF/manifest.xml` with its matching media type (`image/png` for PNG plots, `image/svg+xml` for vector SVG diagrams).
- Register every embedded formula object `Object N/` inside `META-INF/manifest.xml` with three entries: `Object N/` (`application/vnd.oasis.opendocument.formula`), `Object N/content.xml` (`text/xml`), and `Object N/settings.xml` (`text/xml`).
- When replacing or deleting slides over multiple iterations, pass `prune_unused_pictures=True` to `save_odp_atomic()` to remove unreferenced `Pictures/` files from both the ZIP archive and `META-INF/manifest.xml` (checking both `content.xml` and `styles.xml`).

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

## Native math formulas and inline scripts

- **Formula archive layout**: Each display equation lives under `Object N/content.xml` and `Object N/settings.xml` inside the `.odp` ZIP, referenced on the slide by `<draw:frame draw:style-name="gr_ex_math"><draw:object xlink:href="./Object N" xlink:type="simple" xlink:show="embed" xlink:actuate="onLoad"/></draw:frame>` where `gr_ex_math` sets `draw:ole-draw-aspect="1"`.
- **Both MathML and StarMath 5.0**: Store compiled MathML 2.0 (`<mstyle mathcolor="#0C4A6E">`) alongside `<annotation encoding="StarMath 5.0">color rgb 12 74 110 { ... }</annotation>` so formulas render consistently in headless exports and remain double-click editable in LibreOffice Math.
- **Required `xmlns:ooo` in `settings.xml`**: Always declare `xmlns:ooo="http://openoffice.org/2004/office"` on `<office:document-settings>` inside `Object N/settings.xml`. Without it, LibreOffice silently ignores `ooo:configuration-settings` and falls back to `Liberation Serif` with zero margins instead of `Georgia` and `20` (`0.2 mm`) margins.
- **Distortion-free intrinsic sizing**: `MathObjectStore.compile_and_measure()` packs all registered objects into a single temporary `.odt` with `text:anchor-type="as-char"` frames and no explicit width/height, then runs `soffice --headless --convert-to odt`. LibreOffice Writer compiles full MathML 2.0 into each `Object N/content.xml` and populates exact `svg:width` and `svg:height` values. Pass those dimensions through `add_math_fit()` so Impress never stretches the OLE object.
- **Avoiding object-index collisions**: When patching an existing deck that already contains OLE objects, construct the store with `MathObjectStore.from_entries(orig_entries)` so new formulas continue after the highest existing `Object N/` index.
- **Stacked-card layering and inline scripts**: ODF `<draw:text-box>` elements cannot nest block `<draw:object>` formulas inline. Draw an empty tinted card frame first, then layer transparent zero-padding `gr_ex_plain` text frames and `gr_ex_math` equation frames at explicit vertical coordinates. For inline symbols inside text, captions, and table cells, use derived `style:text-position` text styles (`-25% 65%` subscript, `30% 65%` superscript) and `fo:font-style="italic"` instead of raw ASCII underscores or carets.

## Internal slide navigation and external links

- **Stable semantic anchors**: Give key slides descriptive `draw:name` attributes (such as `Divider_Part1` or `Backup_PtBin9_Symptom`) instead of relying on positional names (`page5`). Internal links use `<text:span><text:a xlink:href="#<draw:name>" xlink:type="simple">label</text:a></text:span>` so jumps remain valid after inserting or reordering slides in both Impress and exported PDFs.
- **Suppressing default underlines on pills**: LibreOffice underlines `<text:a>` spans unless the enclosing text style explicitly sets `style:text-underline-style="none"`. Use `"link"` mode for underlined prose links (`T_ex_*_link`) and `"plain_link"` mode or `T_ex_back_pill` for progress pills and footer return buttons (`make_part_divider(..., pill_targets=...)`, `add_back_pill()`).
- **Missing glyph pitfall**: Georgia lacks the curved return arrow `↩` (`U+21A9`), which renders as a blank gap in LibreOffice PDF exports. Use ASCII or Georgia-supported arrows such as `<- Back to S8` or `Back to S8`.
- **Link auditing**: Run `audit_internal_links(pages, ns)` after any slide reorder to catch broken `#anchor` targets and stale single-slide labels (for example, a `Back to S8` button pointing to slide 9).

## Vector SVG diagrams

- Embed method flowcharts and schematic diagrams as SVG files inside `Pictures/` rather than assembling brittle ODP `custom-shape` boxes.
- Set `draw:mime-type="image/svg+xml"` on `<draw:image>` and `manifest:media-type="image/svg+xml"` in `META-INF/manifest.xml`.
- `PictureStore` detects `.svg` inputs automatically, parses the intrinsic aspect ratio from `viewBox` (falling back to root `width`/`height` attributes), and exposes `get_mime_type(href)` so `add_image_fit()` and `save_odp_atomic()` handle PNG and SVG identically without distortion.
