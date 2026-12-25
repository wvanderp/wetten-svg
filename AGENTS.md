# Agent instructions

Clean SVG versions of the raster images in Dutch laws. [SPEC.md](SPEC.md) has the full rules and
[README.md](README.md) the commands.

## Draw what the illustrator intended

While creating an SVG, think about the illustrator's intentions, not about what ended up in the image.
The raster is evidence of a design, and it carries scan noise, compression, blur and drawing slips.
Before drawing, work out what the figure shows and what the law says about it (the caption and meaning are
in the JSON sidecar). Then draw that: lines that were meant to be straight, parallel, equal, centred or
symmetrical are exactly so, and a shape that recurs across figures is the same shape each time.

## A clean SVG matters more than matching the source

When a clean drawing and the source image disagree, the clean drawing wins. Do not add nodes, odd
coordinates or bent shapes to raise the fidelity score. Use a low score to find real mistakes, such as a
missing part, a wrong color or a wrong position. If the difference is only the raster's flaw, keep the clean
drawing and record a `qa.fidelity_waiver` that says why (SPEC §7.2). A `qa.user_waiver`, for a drawing
below the floor, is only for the user to grant: propose it, and never add one on your own.

## Change a shared element in the whole family

Drawings that share a design element, such as the bicycle or the red ring, form a family (SPEC §4.4). Before you
change a drawing, run `uv run wetsvg family <drawing>` to see its families and their other members. If you change the
shared element, change it in every member, and show them all on one contact sheet.

`lint` reports a `family` error for a member that changed since its family was confirmed. Look at the other
members before you run `uv run wetsvg family <name> --confirm`; do not confirm only to silence the error. When you draw
a new figure with an element that a family describes, add the family to its sidecar. When you find an element that
several drawings share and no family describes it, add one to `config/families.json`.

## Finding the drawings to improve

Run `uv run wetsvg lowest` to find the lowest-scoring drawings, for example when asked to improve "the worst 5"
(`-n 5`). Do not rank the scores in the sidecars yourself. The command leaves out every drawing with a
`fidelity_waiver` or `user_waiver`: its low score is already accepted, so do not pick it for improvement unless
the user names it or asks for waived drawings (`--waived`).

`uv run wetsvg lint` records `qa.last_lint`, and `qa.last_score` of drawings that changed. Run it after every
change and before `lowest`, and never edit those two fields by hand.

## Show progress in images

This is a visual project, so show your progress as images and comparisons, not only as text or scores.

- For each figure you make or change, show the source raster and the rendered SVG side by side, at the same
  scale. When you change an existing SVG, show the version before the change too.
- For a batch, show a labelled contact sheet of these comparisons.
- Show them during the work, not just at the end, so that the direction can be corrected early.
- Look at the render yourself before you call a figure done. Passing `lint` and `score` is not enough.
- Point out where you deliberately departed from the source, and why.

Keep comparison images out of the repository; write them to a temporary folder.
