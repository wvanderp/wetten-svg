# Seed generators

One-shot scripts that write a first draft for families of figures that repeat (SPEC §6 step 4).

| Family | Figures |
|--------|---------|
| `bpr_signs` | Bijlage 7 of the BPR: `wetsvg seed bpr_signs --law BPR` |

`strokefont.py` is a shared helper with the lettering, not a family.

A family is `<family>.py` with a function `seed(project, laws)`. It writes only through
`wetsvg.seed.write_seed`, which refuses to overwrite an existing SVG (delete an SVG first to seed it again). After that, the SVG is
maintained by hand.

The SVGs of `bpr_signs` were adjusted after seeding, to reach the fidelity threshold (SPEC §7.2). The files in
`images/` are the truth; seeding again gives the older drafts.
