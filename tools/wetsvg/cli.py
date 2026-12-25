"""Command line interface (SPEC §7).

Exit codes: 0 ok, 1 lint errors or a score below its threshold, 2 wrong usage or configuration,
3 not implemented yet, 4 the source of the laws failed.
"""

from __future__ import annotations

import argparse
import sys
from collections.abc import Callable, Sequence
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache, partial
from multiprocessing import get_context
from pathlib import Path

from . import __version__, cache, commons, families, lint, report, score, seed, sync
from .bwb import SourceError
from .config import ConfigError
from .naming import InvalidName, parse_name
from .project import Project


def _files(args: argparse.Namespace, project: Project) -> list[Path]:
    """The files to work on: the arguments or all of images/, limited to ``--law``."""
    files = lint.collect(args.files or [project.images])
    if args.law:
        prefix = project.registry[args.law].prefix
        files = [f for f in files if f.name.startswith(f"{prefix}-")]
    return files


def _map(function: Callable, files: list, project: Project) -> list:
    """``function(file, project)`` for every file, in several processes if that pays off."""
    if len(files) < 20:
        return [function(file, project) for file in files]
    work = partial(_call, function, project.root)
    with ProcessPoolExecutor(mp_context=get_context("spawn")) as pool:
        return list(pool.map(work, files, chunksize=4))


_project = lru_cache(Project)
"""One project per process and root, so that its config is read once."""


def _call(function: Callable, root: Path, file):
    return function(file, _project(root))


def _sync(args: argparse.Namespace, project: Project) -> int:
    for law in project.registry.select(args.law):
        result = sync.sync_law(project, law)
        groups = {"new": result.new, "changed": result.changed, "removed": result.removed}
        counts = ", ".join(f"{len(names)} {group}" for group, names in groups.items())
        print(f"{law.prefix} {result.version_date}: {counts}")
        for group, names in groups.items():
            for name in names:
                print(f"  {group}: {name}")
    return 0


def _commons_match(args: argparse.Namespace, project: Project) -> int:
    for law in project.registry.select(args.law):
        commons.match_law(project, law)
    return 0


def _record(checked: tuple[Path, bool], project: Project) -> list[lint.Issue]:
    return lint.record(checked[0], project, checked[1])


def _lint(args: argparse.Namespace, project: Project) -> int:
    files = _files(args, project)
    if args.no_cache:
        found = _map(lint.lint_file, files, project)
    else:
        found = cache.LintCache(project).lint(files, partial(_map, lint.lint_file))
    checked = [
        (file, all(issue.warning for issue in issues))
        for file, issues in zip(files, found, strict=True)
        if file.suffix == ".svg"
    ]
    # Only a new score takes long enough for several processes.
    slow = [item for item in checked if lint.needs_score(item[0], project)]
    quick = [item for item in checked if item not in slow]
    found += _map(_record, slow, project) + [_record(item, project) for item in quick]
    issues = [issue for issues in found for issue in issues]
    for issue in issues:
        print(issue)
    errors = sum(not issue.warning for issue in issues)
    print(f"{len(files)} files, {errors} errors, {len(issues) - errors} warnings")
    print(f"note: not checked yet: {'; '.join(lint.NOT_IMPLEMENTED)}", file=sys.stderr)
    return 1 if errors else 0


def _score(args: argparse.Namespace, project: Project) -> int:
    files = [file for file in _files(args, project) if file.suffix == ".svg"]
    below = 0
    for file, values in zip(files, _map(score.score_file, files, project), strict=True):
        config = project.registry.config(parse_name(file.stem, project.registry).law)
        low = score.failures(values, config)
        waived = min(values.values()) >= score.waiver_floor(file) and score.waiver(file)
        below += bool(low) and not waived
        note = "" if not low else "  WAIVED" if waived else "  BELOW"
        numbers = "  ".join(f"{name} {value:.3f}" for name, value in values.items())
        print(f"{file.stem}: {numbers}{note}")
    print(f"{len(files)} SVGs, {below} below a threshold without a waiver")
    print("note: simplicity is not implemented yet (SPEC §7.2)", file=sys.stderr)
    return 1 if below else 0


def _lowest(args: argparse.Namespace, project: Project) -> int:
    files = [file for file in _files(args, project) if file.suffix == ".svg"]
    files = [file for file in files if file.with_suffix(".json").is_file()]
    ranked = score.lowest(files, args.waived)
    for file, value in ranked[: args.count]:
        print(f"{value:.3f}  {file.stem}{'  WAIVED' if score.waiver(file) else ''}")
    if not args.waived:
        print(f"{sum(bool(score.waiver(file)) for file in files)} drawings with a waiver left out")
    if old := sum(not score.is_current(file) for file in files):
        print(f"note: {old} scores are missing or old, run wetsvg lint first", file=sys.stderr)
    return 0


def _family(args: argparse.Namespace, project: Project) -> int:
    if args.law:
        project.registry[args.law]  # an unknown law is an error
    if args.confirm and not args.names:
        raise ConfigError("name the families to confirm")
    described = families.load(project)
    members = families.members(project, args.law)
    if not args.names:
        for name, drawings in members.items():
            if drawings or not args.law:
                count = sum(drawings.values())
                note = f", {count} CHANGED" if count else ""
                print(f"{name} ({len(drawings)} drawings{note}): {described.get(name, '?')}")
        return 0
    names = []
    for given in args.names:
        # A drawing stands for all families that it is in.
        svg = project.images / f"{given}.svg"
        found = [given] if given in described else [n for n, d in members.items() if svg in d]
        if not found:
            raise ConfigError(f"{given!r} is not a family, nor a drawing in one")
        names += found
    for name in dict.fromkeys(names):
        drawings = members[name]
        print(f"{name}: {described.get(name, '?')}")
        for svg, is_changed in drawings.items():
            note = "  CHANGED" if is_changed else "" if svg.is_file() else "  not drawn yet"
            print(f"  {svg.stem}{note}")
        if args.confirm:
            families.confirm(name, list(drawings))
            print(f"  confirmed: {sum(drawings.values())} changed of {len(drawings)}")
    return 0


def _report(args: argparse.Namespace, project: Project) -> int:
    print(report.build_report(project, project.registry.select(args.law)))
    return 0


def _seed(args: argparse.Namespace, project: Project) -> int:
    seed.run_family(project, args.family, project.registry.select(args.law))
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="wetsvg", description=__doc__.splitlines()[0])
    parser.add_argument("--version", action="version", version=__version__)
    parser.add_argument("--root", type=Path, help="project root (default: found from here)")
    commands = parser.add_subparsers(required=True, metavar="command")

    def add(name: str, run: Callable[[argparse.Namespace, Project], int], help: str):
        command = commands.add_parser(name, help=help, description=help)
        command.add_argument("--law", metavar="PREFIX", help="only this law (default: all laws)")
        command.set_defaults(run=run)
        return command

    add("sync", _sync, "fetch the latest consolidation of each law")
    add("commons-match", _commons_match, "find candidate Wikimedia Commons files [stub]")
    for name, run, help in (
        ("lint", _lint, "run the hard rules and record the results"),
        ("score", _score, "compare SVGs with their rasters and record the scores"),
    ):
        command = add(name, run, help)
        command.add_argument("files", nargs="*", type=Path, help="default: everything in images/")
        if name == "lint":
            note = "also compare the drawings again that did not change since the last run"
            command.add_argument("--no-cache", action="store_true", help=note)
    command = add("lowest", _lowest, "list the lowest scores, without the waived drawings")
    command.add_argument("files", nargs="*", type=Path, help="default: everything in images/")
    command.add_argument("-n", "--count", type=int, default=10, help="how many (default: 10)")
    command.add_argument("--waived", action="store_true", help="include the waived drawings")
    command = add("family", _family, "list the families of drawings that share a design element")
    command.add_argument("names", nargs="*", help="families, or drawings to show the families of")
    note = "record that the shared element is the same in all members now"
    command.add_argument("--confirm", action="store_true", help=note)
    add("report", _report, "build the HTML gallery and diff report [stub]")
    add("seed", _seed, "run a seed generator").add_argument("family")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        project = Project(args.root.resolve()) if args.root else Project.find(Path.cwd())
        return args.run(args, project)
    except NotImplementedError as exc:
        print(f"wetsvg: not implemented yet: {exc}", file=sys.stderr)
        return 3
    except SourceError as exc:
        print(f"wetsvg: {exc}", file=sys.stderr)
        return 4
    except (ConfigError, InvalidName, FileNotFoundError) as exc:
        print(f"wetsvg: {exc}", file=sys.stderr)
        return 2
