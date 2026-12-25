# wetten-svg

Hand-authored, idealized SVG versions of the raster images in Dutch laws on
[wetten.overheid.nl](https://wetten.overheid.nl), each with a JSON metadata sidecar.
[SPEC.md](SPEC.md) is the full specification.

## Examples

On the left the image as it is published in the law, on the right our redrawn SVG.

**Where the image in the law is poor.** We draw what was meant, not the noise.

| Image in the law | Our SVG | |
|:---:|:---:|---|
| <img src="sources/RVV/4e95eb691ad3.png" alt="Image in the law: road tunnel sign" width="240"> | <a href="images/RVV-B1-L13.svg"><img src="images/RVV-B1-L13.svg" alt="Our SVG: road tunnel sign" width="240"></a> | **RVV L13**, road tunnel. The original is 191 × 254 pixels and full of JPEG noise. |
| <img src="sources/BPR/68c6b68c0da7.png" alt="Image in the law: diversion sign to Amsterdam" width="320"> | <a href="images/BPR-B7-N181.svg"><img src="images/BPR-B7-N181.svg" alt="Our SVG: diversion sign to Amsterdam" width="320"></a> | **BPR Bijlage 7**, diversion. The print is slightly turned and its ink has spread. |
| <img src="sources/BPR/d7a85bd9956c.png" alt="Image in the law: boat ramp sign" width="240"> | <a href="images/BPR-B7-E22.svg"><img src="images/BPR-B7-E22.svg" alt="Our SVG: boat ramp sign" width="240"></a> | **BPR E.22**, launching boats permitted. The original is only 179 × 178 pixels and blurred. |

**How close the SVG stays to a detailed image.** The colors are standardized on purpose, so they can differ.

| Image in the law | Our SVG | |
|:---:|:---:|---|
| <img src="sources/RVV/90d4d14aaf91.png" alt="Image in the law: direction sign with route numbers" width="300"> | <a href="images/RVV-B1-K05.svg"><img src="images/RVV-B1-K05.svg" alt="Our SVG: direction sign with route numbers" width="300"></a> | **RVV K5**, direction sign. The lettering is drawn as outlines, so no font is needed. |
| <img src="sources/BPR/0f87706dd053.png" alt="Image in the law: lights of a pilot vessel at night" width="340"> | <a href="images/BPR-B3-N132.svg"><img src="images/BPR-B3-N132.svg" alt="Our SVG: lights of a pilot vessel at night" width="340"></a> | **BPR article 3.36**, the lights of a pilot vessel. |
| <img src="sources/BPR/7f41130c258a.png" alt="Image in the law: distress signals of a vessel" width="340"> | <a href="images/BPR-B3-N118.svg"><img src="images/BPR-B3-N118.svg" alt="Our SVG: distress signals of a vessel" width="340"></a> | **BPR article 3.30**, distress signals. |

## Status

Work in progress. All 620 images have an SVG: every sign of the RVV and every figure of the BPR. No drawing has
had its final human review yet (`qa.review_status` in the sidecar).

This is not an official publication. Only the text and images on wetten.overheid.nl have legal force.

## Contents

| Folder | Contents |
|--------|----------|
| `images/` | The SVGs, each with a JSON sidecar: caption, meaning, place in the law, source and quality scores |
| `sources/` | The official rasters |
| `commons/` | Unmodified Wikimedia Commons files that were used as input |
| `config/`, `schema/` | The laws, palettes and grids, and the JSON Schema of the sidecars |
| `tools/` | The `wetsvg` command line tool and the seed scripts |

A filename is the law, the place in the law and the official number: `RVV-B1-C22a.svg` is sign C22a in Bijlage 1 of
the RVV.

## Laws

| Prefix | Law |
|--------|-----|
| `BPR`  | [Binnenvaartpolitiereglement](https://wetten.overheid.nl/BWBR0003628/2026-06-17/) |
| `RVV`  | [Reglement verkeersregels en verkeerstekens 1990](https://wetten.overheid.nl/BWBR0004825/2026-07-01) |

## Development

Requires [uv](https://docs.astral.sh/uv/).

Some files in `commons/` have very long names. On Windows, clone with long paths turned on:
`git clone -c core.longpaths=true <url>`.

```sh
uv sync
uv run pytest
uv run ruff check && uv run ruff format --check
uv run wetsvg sync              # fetch the latest version of every law
uv run wetsvg lint              # check everything in images/ and record the results in the sidecars
uv run wetsvg lint --law BPR    # one law
uv run wetsvg lint --no-cache   # also compare the drawings that did not change since the last run
uv run wetsvg score             # compare every SVG with its raster and record the scores
uv run wetsvg family            # the design elements that drawings share, and which drawings changed
uv run wetsvg lowest -n 5       # the 5 lowest scores, without the waived drawings
```

The linter rejects an SVG that scores below 0.95 against its raster (SPEC §7.2). Where the raster is flawed, the
sidecar has a waiver that says why. `commons-match` and `report` are stubs that exit with code 3, and the complexity
budgets and the stroke widths of the RVV grids are not decided yet.

## Contributing

Corrections are welcome as an issue or a pull request. Edit the SVG by hand, follow the drawing rules in
[SPEC.md](SPEC.md) §3 and §5, run `uv run wetsvg lint`, and commit the sidecars that it updates. The laws that come
next are in [targets.md](targets.md).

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
