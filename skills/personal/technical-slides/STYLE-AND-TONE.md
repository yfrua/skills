# Style, Terminology, and Cross-Reference Guide

Rules for producing clear, neutral, audience-ready copy in scientific and technical slide decks.

## Plain, neutral scientific phrasing

Prefer standard domain vocabulary that reads clearly for both specialists and non-native English speakers. Replace ML/business buzzwords, metaphors, and dramatic verbs with neutral, quantitative wording:

| Avoid | Prefer |
| :--- | :--- |
| `ablation` | `study`, `comparison`, `stepwise test` |
| `load-bearing` | `actively constrains`, `essential to stabilize` |
| `falsifiable conditions` | `criteria to revisit this choice` |
| `scorecard`, `deep-dive`, `roadmap`, `bottom line`, `takeaways` | `summary`, `details`, `outline`, `conclusion` |
| `apples-to-apples`, `rock-solid`, `pays off` | `direct matched-scale`, `numerically stable`, `outweighs` |
| `fake`, `honest`, `giant` | `spurious` or `artificial`, `accurate` or `asymmetric`, `large` |
| `crashes`, `crushes`, `explodes`, `kills`, `blows up`, `flares`, `rescues`, `cure` | `drives to 0`, `inflates` or `increases sharply`, `removes`, `reaches`, `resolves` |
| `runaway`, `canyon`, `valley`, `lever` | `unphysical increase` or `drift`, `strong degeneracy`, `flat minimum`, `constraint` |
| `stiffness`, `squeeze`, `bump`, `dip` | `over-weighted likelihood`, `suppression`, `residual bias`, `drop` |
| `dipole` (for residuals) | `opposite-sign residual` |
| `opt-in`, `rollout`, `wrapper`, `sign-off` | `optional`, `deployment`, `implementation`, `approval` |

## Avoid domain word collisions

Reserve domain-specific words strictly for their technical meaning in the deck. For example, when `Flip` names a method or tagger, write `"reconsider this recommendation"` rather than `"flip this decision"`.

## Internal-ID and draft hygiene

Keep slide text self-contained for external reviewers:
- Describe *what* changed instead of citing MR/PR numbers or commit hashes; attach clickable external source links (for example, `DoFit.cxx:742`, `On Main`, or prior talk Indico URLs) so reviewers can trace details without cluttering prose.
- Replace internal workstream codes (such as `WS1` through `WS4`) with descriptive physics or topic titles.
- Remove draft notes (`"Deck trim after review"`) and template placeholders (`"[Add notes / observations here]"`) before finishing.

## Explicit units and identifiers

State physical units and ranges alongside internal bin indices (for example, `800-1500 GeV (PtBin7)`). Introduce code identifiers in plain language on first mention before using them as shorthand.

## Cross-reference synchronization

After inserting, deleting, or reordering any slide, scan the entire deck for `Part <roman>` and `Slide <number>` references. Update every internal reference (including divider outlines, progress pills, and Backup notes) while leaving citations to external talks untouched.

## English Presenter Console speaker notes

Write speaker notes in natural, concise spoken English that complements the slide rather than reading bullets verbatim. Use plain ASCII or simple Unicode notation (for example, `fb^-1`, `|eta| < 2.5`) so Presenter Console renders crisply in any font.

- **Opening and divider slides**: include a pacing cue (for example, `(~20 s)`, `(~5 min total)`), two or three headline talking points, and a `-> Transition:` line into the next slide.
- **Main content slides**: three to five concise spoken bullets highlighting what to point at on plots or tables, exact headline numbers, and a `-> Transition:` line.
- **Backup slides**: start with `When to show:` (the Q&A question that triggers jumping to the slide) followed by `Key Q&A points:` (concise numbers and evidence for quick recall).

Apply the same neutral terminology, internal-ID hygiene, and cross-reference rules to speaker notes as to slide copy, and refresh notes whenever slides are edited or reordered.
