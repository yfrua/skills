# Visual Style and Layout Template

Default visual design system for technical and scientific 16:9 slide decks. Use these exact tokens and coordinates alongside [`templates/odp_kit.py`](templates/odp_kit.py) so every deck shares a crisp, cohesive look.

## Canvas and safe margins

- Slide size: 16:9 widescreen, `33.867 cm x 19.05 cm`
- Horizontal content bounds: `X = 0.90 cm` to `33.17 cm` (`W_FULL = 32.27 cm`)
- Title band: `X = 0.91 cm`, `Y = 0.48 cm`, `W = 32.66 cm`, `H = 2.09 cm`
- Main body area: `Y = 2.65 cm` to `17.45 cm` (`H_AREA = 14.80 cm`)
- Footer band: `Y = 17.66 cm`

## Color palette

| Role | Style name | Fill / text hex | Stroke / border hex | Notes |
| :--- | :--- | :--- | :--- | :--- |
| Primary accent | `T_ex_t*`, `gr_div_bar`, `gr_div_pill_on`, `tc_ex_hdr` | `#0b80c3` | `#0b80c3` | Titles, headers, accent bar, active pill, table header fill |
| Title ink (divider) | `T_div_title` | `#0f172a` | none | Bold section title and bold lead table column |
| Body ink (bold) | `T_ex_*b` | `#111827` | none | Bullet lead-ins and bold emphasis |
| Body ink (regular) | `T_ex_*`, `T_ex_td` | `#1f2937` | none | Prose and table body text |
| Caption ink | `T_ex_cap` | `#1e293b` | none | Plot titles above frames (`#b45309` for emphasized/before captions) |
| Subtitle ink | `T_div_sub` | `#334155` | none | Divider subtitle |
| Muted pill ink | `T_div_pill_off` | `#64748b` | none | Inactive progress pill text |
| Neutral card | `gr_ex_card` | `#f4f8fb` | `#cbd5e1` (`0.03 cm`) | Default content card (`pad = 0.28 cm`) |
| Info card (blue) | `gr_ex_card_blue` | `#eef6fc` | `#7cb8e0` (`0.035 cm`) | Fixes, implementation, methods (`pad = 0.26 cm`) |
| Caution card (amber) | `gr_ex_card_accent` | `#fff7ed` | `#fdba74` (`0.035 cm`) | Diagnostics, caveats, open issues (`hdr = #b45309`, `pad = 0.25 cm`) |
| Positive card (teal) | `gr_ex_card_ok` | `#f0fdfa` | `#5eead4` (`0.035 cm`) | Verified results, recommendations (`hdr = #0f766e`, `pad = 0.25 cm`) |
| Inactive pill | `gr_div_pill_off` | `#f1f5f9` | `#cbd5e1` (`0.025 cm`) | Part divider progress bar |
| Table even / odd row | `tc_ex_even` / `tc_ex_odd` | `#ffffff` / `#f1f5f9` | `#cbd5e1` (`0.02 cm`) | Alternating readability bands |
| Table highlight row | `tc_ex_hi` | `#e0f2fe` | `#7cb8e0` (`0.025 cm`) | Chosen option or key row |
| Table warning row | `tc_ex_warn` | `#fef3c7` | `#f59e0b` (`0.025 cm`) | Anomaly or caveat row |
| Table status text | `T_ex_td_ok` / `T_ex_td_bad` | `#0f766e` / `#b91c1c` | none | Pass/fail values |
| Equation ink | `MathObjectStore` default | `#0C4A6E` (`rgb 12 74 110`) | none | Native display formulas on light cards |
| Inline link | `T_ex_*_link` | `#0b80c3` | none | Bold underlined internal/external prose links |
| Back-to-main pill | `gr_ex_back_pill`, `T_ex_back_pill` | `#f0f7fc` / `#0b80c3` | `#93c5fd` (`0.025 cm`) | Compact footer return button, bold, no underline |

## Typography and spacing

- **Primary typeface (`Georgia`)**:
  - Slide title: auto-sized by length: `28pt` bold (`<= 54` chars), `24pt` bold (`55-66` chars), `21pt` bold (`> 66` chars), color `#0b80c3`.
  - Divider title: `34pt` bold `#0f172a`. Divider subtitle: `15.5pt` `#334155`.
  - Card headers: `14-16pt` bold (`#0b80c3`, `#b45309`, or `#0f766e`).
  - Body text: `12-13pt` standard (`11.5pt` for dense notes).
  - Table headers: `11.5pt` bold `#ffffff`. Table cells: `11pt`.
- **Secondary typeface (`Liberation Sans`)**:
  - Divider eyebrow (for example, `PART I`): `18pt` bold `#0b80c3`.
  - Progress pills: `12pt` (`#ffffff` bold when active, `#64748b` regular when inactive).
  - Plot captions: `11.5pt` bold `#1e293b` (or `#b45309` for emphasized/before labels).
- **Paragraphs and hanging indents** (line height `114-116%`):
  - Bullet (`P_v4_bul`): `fo:margin-left="0.32cm"`, `fo:text-indent="-0.32cm"`, `margin-bottom="0.10cm"`.
  - Sub-bullet (`P_v4_subbul`): `fo:margin-left="0.78cm"`, `fo:text-indent="-0.30cm"`, `margin-bottom="0.08cm"`.
  - Numbered sub-item (`P_v4_subnum`): `fo:margin-left="0.76cm"`, `fo:text-indent="-0.42cm"`, `margin-bottom="0.08cm"`.

### Math formulas and inline scripts

- **Display equations (`MathObjectStore` + `gr_ex_math`)**:
  - Embedded as native LibreOffice Math OLE objects (`draw:ole-draw-aspect="1"`, no stroke, no fill).
  - `Object N/settings.xml` sets `BaseFontHeight = 12`, all four font families (`Variables`, `Functions`, `Numbers`, `Text`) to `Georgia`, and `Left/Right/Top/BottomMargin = 20` (`0.2 mm`).
  - Default formula ink: deep slate-teal `#0C4A6E` (`color rgb 12 74 110 { ... }`), which stays legible on `#eef6fc` and `#f4f8fb` cards.
- **Inline subscripts, superscripts, and italic variables**:
  - Derived automatically for every standard text style in `odp_kit.py` (`_sub`, `_sup`, `_it`), preserving the parent style's font, size, color, and bold weight.
  - Subscript: `style:text-position="-25% 65%"`.
  - Superscript: `style:text-position="30% 65%"`.
  - Italic math variable: `fo:font-style="italic"`.
  - Use rich segment modes (`"sub"`, `"sup"`, `"it"`, `"bsub"`, `"bsup"`, `"bit"`) in card copy, headers, plot captions, and table cells instead of raw ASCII underscores or carets.

### Links, back pills, and vector SVG diagrams

- **Inline links (`"link"` mode)**: bold `#0b80c3` with solid underline (matches parent font and size; white `#ffffff` inside dark table headers).
- **Button and progress-pill links (`"plain_link"` mode)**: `style:text-underline-style="none"` so pills stay clean without default browser-style underlines.
- **Back-to-main pill (`add_back_pill`)**: placed in the footer band at `x=25.20 cm, y=17.72 cm, w=4.40 cm, h=0.72 cm`. Use ASCII or Georgia-supported arrows (such as `<- Back to S8` or `Back to S8`); avoid `↩` (`U+21A9`), which renders blank in Georgia.
- **Vector SVG flowcharts**: reuse the deck's semantic fills and strokes (`#eef6fc`/`#7cb8e0`, `#f0fdfa`/`#5eead4`, `#fff7ed`/`#fdba74`, `#fee2e2`/`#f87171`) with crisp `<marker>` arrowheads and transparent or subtle card containers.

## Layout archetypes (coordinates in cm)

1. **Part Divider**: vertical accent bar (`x=0.90, y=3.70, w=0.32, h=10.40`), eyebrow (`x=1.80, y=3.75, h=0.90`), title (`x=1.80, y=4.75, w=30.80, h=2.00`), subtitle (`x=1.80, y=6.95, w=30.80, h=1.10`), outline card (`x=1.80, y=8.45, w=30.80, h=5.65`), and bottom N-pill progress bar (`y=15.10, h=1.20`, spanning `W_FULL = 32.27` evenly with `0.55` gap for 3 pills or `0.45` gap for 4 pills).
2. **2x2 Card Grid (Introduction / Outline)**: four `15.86 x 6.90` cards at `x = 0.90, 17.31` and `y = 2.85, 10.25`. Pair neutral, blue, teal, and amber fills to separate scope, methods, results, and diagnostics.
3. **Left Notes + Right Single Plot**: left card (`x=0.90, y=2.80, w=10.60-10.80, h=14.35`); right plot aspect-fit inside `x = 0.90 + notes_w + 0.35` to `33.17`, `y = 2.65..17.45`, caption height `0.50`.
4. **Left Notes + Right 2x2 Plot Grid**: left card (`x=0.90, y=2.80, w=9.10, h=14.35`); right 2x2 grid starting at `x = 10.38` (`col_gap=0.28`, `row_gap=0.26`, `cap_h=0.48`).
5. **Two-Column or Three-Column Split**: two cards (`15.86 x 14.00` at `x=0.90, 17.31, y=2.95`) for Conclusion/Next Steps, or three cards (`w=10.42` each, gap `0.50`) for side-by-side comparison.
6. **Top Cards + Full-Width Table + Summary Strip**: two side-by-side top cards (`15.86 x 5.20` at `y=2.80`), full-width table (`x=0.90, y=8.35, w=32.27`), and bottom callout card (`x=0.90, y=15.90, w=32.27, h=1.60`).
7. **Compact 3x3 Plot Grid**: up to 9 plots inside `W_FULL x H_AREA` (`col_gap=0.24`, `row_gap=0.22`, `cap_h=0.42`). When showing 7 or 8 plots, keep the empty cell(s) for concise summary notes.
8. **Card with Stacked Display Equations**: draw an empty tinted background card (`gr_ex_card_blue` or `gr_ex_card`), then layer zero-padding transparent text frames (`gr_ex_plain`) and horizontally centered formula frames (`gr_ex_math`, placed with `add_math_fit`) at explicit `y` offsets inside the card bounds.
9. **Recap and Open Questions (Series Update)**: two full-height cards (`15.86 x 14.00` at `x=0.90, 17.31, y=2.95`); left blue card summarizes prior updates and pipeline (with clickable talk links), right teal card summarizes previous validation status and numbered open issues.
10. **Left Stacked Cards + Right Vector Flowchart**: left top blue card (`x=0.90, y=2.85, w=18.40, h=10.20`) for procedure steps, left bottom teal card (`x=0.90, y=13.35, w=18.40, h=3.80`) for metric definitions, and right full-height SVG diagram fitted inside `x=19.80..33.17, y=2.65..17.45`.
11. **Top 3-Across Plots + Bottom 2-Column Diagnostic Cards**: top row of three equal-height comparison plots (for example, Before / Anomaly / Recovery) across `W_FULL` (`y=2.65..11.40`, `gap=0.30`), bottom left amber card (`Observed Signature`) and bottom right blue card (`Systematically Ruled Out`, `y=11.75, h=5.50, w=15.86` each). When placed in Backup, add `add_back_pill` in the footer band (`x=25.20, y=17.72, w=4.40, h=0.72`).
