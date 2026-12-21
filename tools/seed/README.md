# Seed generators

One-shot scripts that write a first draft for families of figures that repeat (SPEC §6 step 4).
There are none yet.

A family is `<family>.py` with a function `seed(project, laws)`. It writes only through
`wetsvg.seed.write_seed`, which refuses to overwrite an existing SVG. After that, the SVG is
maintained by hand.
