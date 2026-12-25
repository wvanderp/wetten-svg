# wetten-svg

Hand-authored, idealized SVG versions of the raster images in Dutch laws on
[wetten.overheid.nl](https://wetten.overheid.nl), each with a JSON metadata sidecar.
[SPEC.md](SPEC.md) is the full specification.

**Status:** the official rasters are in `sources/`, and every one has a draft sidecar in `images/`.
The signs of the BPR (Bijlage 7) have seeded SVGs, and all signs of the RVV
have SVGs, cleaned from Wikimedia Commons or drawn from the raster. All of them still need review; the other images have none yet.
The linter rejects an SVG that scores below 0.95 against its raster (SPEC §7.2). Where the raster
is flawed, the sidecar has a waiver that says why.
`wetsvg sync`, `lint`, `score`, `lowest` and `seed` work; `commons-match` and `report` are stubs that exit with code 3.
All budgets, and the stroke widths of the RVV grids, are still `TODO`.

| Prefix | Law |
|--------|-----|
| `BPR`  | [Binnenvaartpolitiereglement](https://wetten.overheid.nl/BWBR0003628/2026-06-17/) |
| `RVV`  | [Reglement verkeersregels en verkeerstekens 1990](https://wetten.overheid.nl/BWBR0004825/2026-07-01) |

## Development

Requires [uv](https://docs.astral.sh/uv/).

```sh
uv sync
uv run pytest
uv run ruff check && uv run ruff format --check
uv run wetsvg sync              # fetch the latest version of every law
uv run wetsvg lint              # check everything in images/ and record the results in the sidecars
uv run wetsvg lint --law BPR    # one law
uv run wetsvg lint --no-cache   # also compare the drawings that did not change since the last run
uv run wetsvg score             # compare every SVG with its raster and record the scores
uv run wetsvg lowest -n 5       # the 5 lowest scores, without the waived drawings
```

## Adding a law

1. Add an entry to `config/laws.json`.
2. Optional: put `palette.json`, `grids.json` or `budgets.json` in `config/<PREFIX>/`. They are
   merged over the shared files as a JSON merge patch ([RFC 7396](https://www.rfc-editor.org/rfc/rfc7396)):
   objects merge key by key, other values are replaced, and `null` removes a key.
3. Only if the law does not fit the shared annex/article model: add a subclass of `LocationParser`
   in `tools/wetsvg/locations/` and name it as `location_parser` in the entry.

In all config files the string `"TODO"` marks a value that is not decided yet.

## License

`images/` and `sources/` are [CC0-1.0](LICENSE). The files in `commons/` keep their own licenses
([commons/README.md](commons/README.md)). `tools/` is [MIT](LICENSE-tools).
