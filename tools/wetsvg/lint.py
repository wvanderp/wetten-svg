"""Hard lint rules (SPEC §7.1).

Implemented: filename grammar (§4.1), sidecar schema (§4.2), structure (§5.3), palette-only
colors (§5.1), viewBox, coordinate grid, stroke widths and frames (§5.2), and fidelity to
the raster: the scores and every difference in shape (§7.2).
`NOT_IMPLEMENTED` lists what §7.1 still asks for.

A shape without any fill is painted black by the renderer. The color rule only sees colors
that are written down, so it does not catch that.
"""

from __future__ import annotations

import json
import re
from collections.abc import Iterable, Iterator
from contextlib import suppress
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path

from lxml import etree

from . import __version__, families, score
from .config import HEX_RE, KEBAB_RE, LawConfig
from .frames import frame_faults
from .naming import InvalidName, parse_name
from .pathdata import NUMBER, path_coordinates
from .project import Project
from .sidecar import law_errors, schema_errors, write_sidecar
from .sidecar import record as write_result

NOT_IMPLEMENTED = (
    "complexity budget and path-as-primitive warning",
    "Commons compatibility (librsvg/resvg rendering, SVG 1.1 validity)",
    "sidecar/SVG agreement (colors, title, source hash, relations)",
)

SVG = "http://www.w3.org/2000/svg"
FORBIDDEN_ELEMENTS = {"image", "text", "foreignObject", "script", "font"}
EDITOR_NAMESPACES = (
    "http://www.inkscape.org/",
    "http://sodipodi.sourceforge.net/",
    "http://inkscape.sourceforge.net/",
    "http://ns.adobe.com/",
    "http://www.bohemiancoding.com/sketch",
    "http://www.figma.com/",
    "http://www.serif.com/",
    "https://boxy-svg.com",
)
COLOR_PROPERTIES = {"fill", "stroke", "stop-color", "flood-color", "lighting-color", "color"}
GEOMETRY_ELEMENTS = {"rect", "circle", "ellipse", "line", "polyline", "polygon", "path", "use"}
LENGTH_ATTRIBUTES = set("x y width height cx cy r rx ry x1 y1 x2 y2".split())
TRANSFORM_FUNCTIONS = {"translate", "rotate", "scale"}

MAX_DIFFERENCES = 10
"""How many differences in shape are written out for one drawing."""

_NUMBER = re.compile(NUMBER)
_NUMBER_LIST = re.compile(rf"\s*(?:{NUMBER}(?:[\s,]+|(?=[+-])|$))*")
_TRANSFORM = re.compile(r"([A-Za-z]+)\s*\(([^()]*)\)[\s,]*")
_URL = re.compile(r"url\(\s*[\"']?([^\"')]*)", re.IGNORECASE)
_LOCAL_PAINT = re.compile(r"url\(#[^\s()]+\)")
_CSS_COMMENT = re.compile(r"/\*.*?\*/", re.DOTALL)
_CSS_RULE = re.compile(r"([^{}]*)\{([^{}]*)\}")


@dataclass(frozen=True)
class Issue:
    path: Path
    rule: str
    message: str
    line: int | None = None
    warning: bool = False

    def __str__(self) -> str:
        where = f"{self.path}:{self.line}" if self.line else str(self.path)
        level = "warning" if self.warning else "error"
        return f"{where}: {level}: [{self.rule}] {self.message}"


def collect(paths: Iterable[Path]) -> list[Path]:
    """Expand directories to the entries in them (images/ is flat). Dotfiles are ignored."""
    files: list[Path] = []
    for path in paths:
        if path.is_dir():
            files += sorted(p for p in path.iterdir() if not p.name.startswith("."))
        elif path.exists():
            files.append(path)
        else:
            raise FileNotFoundError(f"no such file: {path}")
    return list(dict.fromkeys(files))


def lint_file(path: Path, project: Project) -> list[Issue]:
    """Lint one SVG or sidecar with the config of the law in its filename."""
    if path.is_dir() or path.suffix not in (".svg", ".json"):
        return [Issue(path, "filename", "expected only .svg files and .json sidecars here")]
    issues = []
    config = None
    try:
        config = project.registry.config(parse_name(path.stem, project.registry).law)
    except InvalidName as exc:
        issues.append(Issue(path, "filename", str(exc)))
    if path.suffix == ".json":
        return issues + list(_lint_sidecar(path, project, config))
    issues += lint_svg(path, config)
    if not path.with_suffix(".json").is_file():
        issues.append(Issue(path, "sidecar", f"has no sidecar {path.stem}.json"))
    elif config and not any(issue.rule == "xml" for issue in issues):
        issues += _lint_fidelity(path, project, config)
        issues += _lint_families(path)
    return issues


def record(path: Path, project: Project, passed: bool) -> list[Issue]:
    """Write the result of a drawing to its sidecar; returns a warning if that fails (SPEC §7.1).

    ``qa.last_score`` is computed again only if the drawing changed since, as that takes long.
    """
    sidecar_path = path.with_suffix(".json")
    try:
        config = project.registry.config(parse_name(path.stem, project.registry).law)
        faults = _lint_sidecar(sidecar_path, project, config)
        passed = passed and all(issue.warning for issue in faults)
        sidecar = json.loads(sidecar_path.read_bytes())
        changed = write_result(
            sidecar, "last_lint", {"passed": passed, "tool_version": __version__}
        )
        if needs_score(path, project):
            changed |= score.rate(path, project, sidecar)
        if changed:
            write_sidecar(sidecar_path, sidecar)
    except (OSError, ValueError, KeyError, TypeError, AttributeError, InvalidName) as exc:
        return [Issue(path, "record", f"the results are not in the sidecar: {exc!r}", warning=True)]
    return []


def _has_own_border(path: Path) -> bool:
    """Whether the sidecar says that the border is part of the drawing (SPEC §5.2)."""
    with suppress(OSError, ValueError, KeyError, TypeError, AttributeError):
        return bool(json.loads(path.with_suffix(".json").read_bytes())["semantics"]["own_border"])
    return False


def needs_score(path: Path, project: Project) -> bool:
    """Whether the drawing changed since it was scored. False if it cannot be scored."""
    with suppress(OSError, ValueError, KeyError, TypeError, AttributeError, InvalidName):
        config = project.registry.config(parse_name(path.stem, project.registry).law)
        return bool(score.fidelity_thresholds(config)) and not score.is_current(path)
    return False


def _lint_fidelity(path: Path, project: Project, config: LawConfig) -> Iterator[Issue]:
    """The scores of SPEC §7.2, always computed again: the ones in the sidecar can be old.

    They only have to be good enough here, so they can be lower than those of ``wetsvg score``.
    """
    if not score.fidelity_thresholds(config):
        return

    def passes(comparison: score.Comparison) -> bool:
        # The differences take the most time, so they come last.
        return not (
            comparison.wrong_colors
            or score.failures(comparison.values, config)
            or comparison.differences
        )

    try:
        comparison = score.compare(path, project, passes)
    except (OSError, ValueError, KeyError, TypeError) as exc:
        yield Issue(path, "fidelity", f"cannot be compared with its raster: {exc!r}")
        return
    for message in comparison.wrong_colors:
        yield Issue(path, "fidelity", message)
    failures = score.failures(comparison.values, config)
    waiver = score.waiver(path) if failures or comparison.differences else None
    for name, (value, threshold) in failures.items():
        message = f"{name} is {score.shown(value)}, below {threshold}: too far from the raster"
        waived = waiver is not None and value >= score.waiver_floor(path)
        if waived:
            message += f" (waived: {waiver})"
        yield Issue(path, "fidelity", message, warning=bool(waived))
    for message in _shape_messages(path, comparison):
        if waiver is not None:
            message += f" (waived: {waiver})"
        yield Issue(path, "shape", message, warning=waiver is not None)


def _lint_families(path: Path) -> Iterator[Issue]:
    """Every member must be the drawing that was there when its family was confirmed (SPEC §4.4)."""
    with suppress(OSError, ValueError, KeyError, TypeError, AttributeError):  # the sidecar's fault
        for name in families.changed(path, json.loads(path.with_suffix(".json").read_bytes())):
            message = (
                f"changed since the family {name} was confirmed: change the shared element in the "
                f"other members too (wetsvg family {name}), then confirm with --confirm"
            )
            yield Issue(path, "family", message)


def _shape_messages(path: Path, comparison: score.Comparison) -> Iterator[str]:
    """What differs, and where in the drawing: in the units of its viewBox."""
    differences = comparison.differences
    if not differences:
        return
    view_box = etree.parse(path).getroot().get("viewBox", "")
    x, y, width, _ = (float(n) for n in _NUMBER.findall(view_box))
    scale = width / comparison.source.shape[1]
    for difference in differences[:MAX_DIFFERENCES]:
        left, top, right, bottom = (scale * edge for edge in difference.box)
        yield (
            f"{difference.raster} in the raster is {difference.drawing} in the drawing, in the "
            f"area x {x + left:.0f} to {x + right:.0f}, y {y + top:.0f} to {y + bottom:.0f}"
        )
    if (more := len(differences) - MAX_DIFFERENCES) > 0:
        yield f"{more} smaller differences in shape"


def _lint_sidecar(path: Path, project: Project, config: LawConfig | None) -> Iterator[Issue]:
    try:
        data = json.loads(path.read_bytes())
    except ValueError as exc:
        yield Issue(path, "sidecar", f"not valid JSON: {exc}")
        return
    errors = schema_errors(data, project.sidecar_schema)
    if not errors and config:
        errors = law_errors(data, config.law)
    if not errors:
        known = families.load(project)
        names = [entry["name"] for entry in families.entries(data)]
        errors = [
            f"$.relations.families: {name!r} is not in config/families.json"
            for name in names
            if name not in known
        ]
        if len(set(names)) < len(names):
            errors.append("$.relations.families: names a family twice")
    for message in errors:
        yield Issue(path, "sidecar", message)


def lint_svg(path: Path, config: LawConfig | None) -> list[Issue]:
    """Lint an SVG. Without a config (unknown law) only the structural rules run."""
    parser = etree.XMLParser(resolve_entities=False, no_network=True, load_dtd=False)
    try:
        tree = etree.parse(path, parser)
    except etree.XMLSyntaxError as exc:
        return [Issue(path, "xml", str(exc), exc.lineno)]
    svg = _SvgLinter(path, tree)
    svg.check_structure()
    if config:
        svg.check_config(config)
    return sorted(svg.issues, key=lambda issue: issue.line or 0)


class _SvgLinter:
    def __init__(self, path: Path, tree: etree._ElementTree) -> None:
        self.path = path
        self.tree = tree
        self.root = tree.getroot()
        self.elements = [e for e in self.root.iter() if isinstance(e.tag, str)]
        self.styles = [e for e in self.elements if _local(e) == "style"]
        self.issues: list[Issue] = []

    def report(self, rule: str, message: str, node=None, *, warning: bool = False) -> None:
        line = None if node is None else node.sourceline
        self.issues.append(Issue(self.path, rule, message, line, warning))

    # --- SPEC §5.3, plus the parts of §5.1 and §5.2 that need no config ---

    def check_structure(self) -> None:
        self._check_root()
        self._check_non_elements()
        namespaces = {uri for e in self.elements for uri in e.nsmap.values()}
        for uri in sorted(namespaces):
            if uri.startswith(EDITOR_NAMESPACES):
                self.report("editor-namespace", f"editor namespace {uri} is not allowed")
        for element in self.elements:
            self._check_element(element)
        for style in self.styles[1:]:
            self.report("style", "only one <style> block is allowed", style)
        for style in self.styles:
            self._check_css(style)

    def _check_root(self) -> None:
        root = self.root
        if root.tag != f"{{{SVG}}}svg":
            self.report("root", f'the root must be <svg xmlns="{SVG}">', root)
            return
        for name in ("title", "desc"):
            found = root.findall(f"{{{SVG}}}{name}")
            if len(found) != 1 or not (found[0].text or "").strip():
                self.report(name, f"<svg> needs exactly one non-empty <{name}>", root)
        viewbox = root.get("viewBox")
        if viewbox is None:
            self.report("viewbox", "<svg> needs a viewBox", root)
        else:
            size = viewbox.split()[2:]
            if [root.get("width"), root.get("height")] != size:
                self.report("viewbox", "width and height must match the viewBox", root)
        if root.get("preserveAspectRatio") is not None:
            message = "set preserveAspectRatio only when it is needed"
            self.report("viewbox", message, root, warning=True)

    def _check_non_elements(self) -> None:
        if self.tree.docinfo.doctype:
            self.report("external-reference", "a DOCTYPE is not allowed")
        for comment in self.tree.xpath("//comment()"):
            if "\n" in comment.text.strip():
                self.report("comment", "comments may not be longer than one line", comment)
        for instruction in self.tree.xpath("//processing-instruction()"):
            message = f"processing instruction <?{instruction.target}?> is not allowed"
            self.report("external-reference", message, instruction)

    def _check_element(self, element: etree._Element) -> None:
        tag = _local(element)
        if tag in FORBIDDEN_ELEMENTS:
            self.report("forbidden-element", f"<{tag}> is not allowed", element)
        for qualified, value in element.attrib.items():
            name = etree.QName(qualified).localname
            if name.lower().startswith("on"):
                self.report("script", f"event handler {name} is not allowed", element)
            if name in ("href", "src") and not value.strip().startswith("#"):
                self.report("external-reference", f"{name}={value!r} is not local", element)
            self._check_urls(value, element)
            if name == "style":
                self.report("style", "use attributes or a <style> block, not style=", element)
            elif name == "transform":
                self._check_transform(value, element)
            elif name in ("id", "class"):
                for token in value.split():
                    if not KEBAB_RE.fullmatch(token):
                        self.report("kebab-case", f"{name} {token!r} is not kebab-case", element)

    def _check_urls(self, value: str, node: etree._Element) -> None:
        for target in _URL.findall(value):
            if not target.startswith("#"):
                self.report("external-reference", f"url({target}) is not local", node)

    def _check_transform(self, value: str, element: etree._Element) -> None:
        if _local(element) != "g":
            self.report("transform", "transform is only allowed on <g>", element)
        if _TRANSFORM.sub("", value).strip():
            self.report("transform", f"malformed transform {value!r}", element)
        for function, _ in _TRANSFORM.findall(value):
            if function not in TRANSFORM_FUNCTIONS:
                self.report("transform", f"{function}() is not allowed", element)

    def _check_css(self, style: etree._Element) -> None:
        css = _css_text(style)
        self._check_urls(css, style)
        if "@" in css:
            self.report("style", "at-rules are not allowed in <style>", style)
        elif _CSS_RULE.sub("", css).strip():
            self.report("style", "malformed CSS", style)
        for _, declarations in _css_rules(style):
            for name, _ in declarations:
                if name in LENGTH_ATTRIBUTES | {"d", "transform"}:
                    self.report("style", f"set {name} as an attribute, not in CSS", style)

    # --- SPEC §5.1 and §5.2 ---

    def check_config(self, config: LawConfig) -> None:
        self._check_colors(config)
        self._check_grid(config)
        self._check_frame(config)

    def _check_colors(self, config: LawConfig) -> None:
        for element in self.elements:
            for name in sorted(COLOR_PROPERTIES & set(element.attrib)):
                self._check_color(name, element.get(name), config, element)
        for style in self.styles:
            for selector, declarations in _css_rules(style):
                names = [s.strip().removeprefix(".") for s in selector.split(",")]
                for part, name in zip(selector.split(","), names, strict=True):
                    if not part.strip().startswith(".") or name not in config.palette["colors"]:
                        message = f"selector {part.strip()!r} is not a palette class name"
                        self.report("color", message, style)
                for prop, value in declarations:
                    if prop not in COLOR_PROPERTIES:
                        continue
                    self._check_color(prop, value, config, style)
                    for name in names:
                        if HEX_RE.fullmatch(value) and config.colors.get(name, value) != value:
                            message = f".{name} uses {value}, not the palette's {name}"
                            self.report("color", message, style)

    def _check_color(self, name: str, value: str, config: LawConfig, node) -> None:
        value = value.strip()
        if value == "none" or _LOCAL_PAINT.fullmatch(value):
            return
        if not HEX_RE.fullmatch(value):
            self.report("color", f"{name}={value!r} must be a lowercase #rrggbb color", node)
        elif value not in config.colors.values():
            message = f"{name}={value!r} is not in the {config.law.prefix} palette"
            if config.undecided_colors:
                message += f" (still TODO: {', '.join(config.undecided_colors)})"
            self.report("color", message, node)

    def _check_grid(self, config: LawConfig) -> None:
        viewbox = self.root.get("viewBox")
        classes = config.classes_for_viewbox(viewbox) if viewbox is not None else {}
        if viewbox is not None and not classes:
            message = f"viewBox {viewbox!r} is not the grid of any {config.law.prefix} image class"
            if config.undecided_classes:
                message += f" (still TODO: {', '.join(config.undecided_classes)})"
            self.report("viewbox", message, self.root)
        for element in self.elements:
            if _local(element) in GEOMETRY_ELEMENTS:
                self._check_coordinates(element, config.coordinate_step)
            for function, arguments in _TRANSFORM.findall(element.get("transform", "")):
                numbers = _numbers(arguments, element, self)
                if function == "translate":
                    self._on_grid(function, numbers, config.coordinate_step, element)
                elif function == "rotate":  # the angle is free, the center is a coordinate
                    self._on_grid(function, numbers[1:], config.coordinate_step, element)
        self._check_stroke_widths(classes)

    def _check_frame(self, config: LawConfig) -> None:
        rules = [rule for style in self.styles for rule in _css_rules(style)]

        def value(element: etree._Element, name: str) -> str | None:
            found = element.get(name)
            classes = {f".{token}" for token in element.get("class", "").split()}
            for selector, declarations in rules:  # CSS wins from attributes
                if classes & {part.strip() for part in selector.split(",")}:
                    found = dict(declarations).get(name, found)
            return found

        white = config.colors.get("white")
        for rule, message, element in frame_faults(
            self.root,
            self.elements,
            value,
            white,
            own_border=_has_own_border(self.path),
        ):
            self.report(rule, message, element)

    def _check_coordinates(self, element: etree._Element, step: Decimal) -> None:
        for name in sorted(LENGTH_ATTRIBUTES & set(element.attrib)):
            value = element.get(name).strip()
            if _NUMBER.fullmatch(value):
                self._on_grid(name, [value], step, element)
            else:
                self.report("grid", f"{name}={value!r} must be a plain number", element)
        if element.get("points") is not None:
            self._on_grid("points", _numbers(element.get("points"), element, self), step, element)
        if element.get("d") is not None:
            try:
                coordinates = list(path_coordinates(element.get("d")))
            except ValueError as exc:
                self.report("grid", f"malformed path data: {exc}", element)
            else:
                self._on_grid("d", coordinates, step, element)

    def _on_grid(self, name: str, numbers: list[str], step: Decimal, node) -> None:
        off = [n for n in numbers if Decimal(n) % step != 0]
        if off:
            message = f"{name} is not on the {step} grid: {', '.join(off)}"
            self.report("grid", message, node)

    def _check_stroke_widths(self, classes: dict[str, dict]) -> None:
        lists = [c.get("stroke_widths") for c in classes.values()]
        if not lists or not all(isinstance(widths, list) for widths in lists):
            return  # unknown class, or its stroke widths are still TODO
        allowed = sorted({Decimal(str(width)) for widths in lists for width in widths})
        found = [(e, e.get("stroke-width")) for e in self.elements if "stroke-width" in e.attrib]
        for style in self.styles:
            for _, declarations in _css_rules(style):
                found += [(style, value) for name, value in declarations if name == "stroke-width"]
        for node, value in found:
            if not _NUMBER.fullmatch(value.strip()) or Decimal(value.strip()) not in allowed:
                options = ", ".join(map(str, allowed))
                message = f"stroke-width {value!r} is not one of {options} ({', '.join(classes)})"
                self.report("stroke-width", message, node)


def _local(element: etree._Element) -> str:
    return etree.QName(element).localname


def _css_text(style: etree._Element) -> str:
    return _CSS_COMMENT.sub("", "".join(style.itertext()))


def _css_rules(style: etree._Element) -> list[tuple[str, list[tuple[str, str]]]]:
    rules = []
    for selector, body in _CSS_RULE.findall(_css_text(style)):
        pairs = (d.partition(":") for d in body.split(";") if d.strip())
        rules.append((selector.strip(), [(n.strip().lower(), v.strip()) for n, _, v in pairs]))
    return rules


def _numbers(value: str, element: etree._Element, linter: _SvgLinter) -> list[str]:
    if not _NUMBER_LIST.fullmatch(value):
        linter.report("grid", f"malformed number list {value!r}", element)
        return []
    return _NUMBER.findall(value)
