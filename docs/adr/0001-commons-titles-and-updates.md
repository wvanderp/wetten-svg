# 1. Commons titles, and updating files that already exist

- Status: accepted
- Date: 2027-01-02

## Context

Every drawing needs a file name on Wikimedia Commons (`commons.target_title`). The first version described the
sign in English and added our own file name: `File:Closed to vehicles longer than indicated (Netherlands
RVV-B1-C17).svg`. That is long, hard to guess, and depends on a translation.

Commons also already has a version of about 200 of the 620 drawings. Uploading ours next to those would leave two files
for the same sign.

## Decision

### If Commons has a version, update that file

`target_title` is the title of the existing file, and the drawing is uploaded as a new version of it. The title
of an existing file is kept, also when it does not follow the rule for new files below.

Only a file that shows the same Dutch sign counts: `imported-from` or `equivalent` in `commons.existing_files`.
A `related` file, such as the German or the CEVNI version of a sign, is never overwritten.

A file that shows the sign as an older version of the law had it is not overwritten either: it stays as the record of
that version. If Commons has no file with the current design, ours becomes a new file. So the RVV files without a year
that have the old design, such as `Nederlands verkeersbord C17.svg`, are left alone. J37 becomes a new file: the older
file has the old design, and the 2023 file shows the sign with a plate under it.

When several are left, the order is:

1. The `imported-from` file. Our drawing is a revision of it, so it is the smallest change. For many RVV signs this is
   the 2023 drawing (`Nederlands verkeersbord C17 2023.svg`), not the older one without a year.
2. Otherwise the `equivalent` file with the same design, and if that leaves several, the one most used on the
   wikis. This decided J32 (the 2023 file, with the white edge), K7 and L13.

Each Commons file is the target of one drawing only. So the two halves of L19 update the `(links)` and `(rechts)`
files, and the drawing of both together is a new file.

### Otherwise, the title is the law and the ID

`File:<law> <ID>.svg`, in Dutch, with the ID written as the law writes it.

| Law | Name in the title |
|-----|-------------------|
| BPR | `Binnenvaartpolitiereglement` |
| RVV | `RVV 1990` |

| Case | Title |
|------|-------|
| The sign has an ID | `Binnenvaartpolitiereglement A.17.svg`, `RVV 1990 E8c.svg` |
| The figure only has a number | `Binnenvaartpolitiereglement bijlage 3 figuur 12.svg` |
| It has neither | `Binnenvaartpolitiereglement bijlage 8 afbeelding 10.svg`; the number is that of our file name (`BPR-B8-N010`) |
| Another image already has that ID or number | `Binnenvaartpolitiereglement A.1 (2).svg`, counted in the order of the law |
| Part of a composite | `Binnenvaartpolitiereglement A.9 deel 1.svg` |

A title does not change once the file is uploaded, also when a later version of the law adds or moves images.

## Consequences

- 199 drawings update an existing file (188 RVV, 11 BPR) and 421 become new files.
- The title no longer says what the sign means. The description on the file page has to do that, from
  `semantics.meaning_nl` and `meaning_en`.
- The older RVV files without a year are used on far more wiki pages than the 2023 ones. Those pages keep the old
  drawing until someone changes them to the 2023 file.
- When the law changes a sign, its new drawing does not overwrite the file of the old sign, but becomes a new file. Its
  title gets the year of the change, as in `RVV 1990 C17 (2028).svg`.
- The wikis that use an updated file show our drawing at once. So only `reviewed` drawings are uploaded (SPEC §10), and
  the upload has to follow the Commons guideline on overwriting files (COM:OVERWRITE).
- An update keeps the author, source and license of the earlier versions on the file page. This matters most for
  `NL-C22e4.svg` to `NL-C22e10.svg`, which are CC BY 4.0 while our drawings are CC0.
- A new law needs a name for its titles, which is added to the table above.
