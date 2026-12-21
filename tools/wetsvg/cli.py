"""Command line interface (SPEC §7).

Exit codes: 0 ok, 1 lint errors, 2 wrong usage or configuration, 3 not implemented yet,
4 the source of the laws failed.
"""

from __future__ import annotations

import argparse
import sys
from collections.abc import Callable, Sequence
from pathlib import Path

from . import __version__, commons, lint, report, score, seed, sync
from .bwb import SourceError
from .config import ConfigError
from .project import Project


def _files(args: argparse.Namespace, project: Project) -> list[Path]:
    """The files to work on: the arguments or all of images/, limited to ``--law``."""
    files = lint.collect(args.files or [project.images])
    if args.law:
        prefix = project.registry[args.law].prefix
        files = [f for f in files if f.name.startswith(f"{prefix}-")]
    return files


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


def _lint(args: argparse.Namespace, project: Project) -> int:
    files = _files(args, project)
    issues = [issue for file in files for issue in lint.lint_file(file, project)]
    for issue in issues:
        print(issue)
    errors = sum(not issue.warning for issue in issues)
    print(f"{len(files)} files, {errors} errors, {len(issues) - errors} warnings")
    print(f"note: not checked yet: {'; '.join(lint.NOT_IMPLEMENTED)}", file=sys.stderr)
    return 1 if errors else 0


def _score(args: argparse.Namespace, project: Project) -> int:
    for file in _files(args, project):
        if file.suffix == ".svg":
            score.score_file(file, project)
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
        ("lint", _lint, "run the hard rules"),
        ("score", _score, "compute fidelity and simplicity scores [stub]"),
    ):
        command = add(name, run, help)
        command.add_argument("files", nargs="*", type=Path, help="default: everything in images/")
    add("report", _report, "build the HTML gallery and diff report [stub]")
    add("seed", _seed, "run a seed generator [stub]").add_argument("family")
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
    except (ConfigError, FileNotFoundError) as exc:
        print(f"wetsvg: {exc}", file=sys.stderr)
        return 2
