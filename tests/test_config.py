import json

import pytest

from wetsvg.config import ConfigError, Registry, merge


def edit_laws(project, change):
    path = project.root / "config" / "laws.json"
    data = json.loads(path.read_text())
    change(data["laws"])
    path.write_text(json.dumps(data))


def test_real_config_resolves_for_every_law(repo):
    laws = {law.prefix: law.bwb_id for law in repo.registry}
    assert laws == {"BPR": "BWBR0003628", "RVV": "BWBR0004825"}
    for prefix in laws:
        config = repo.registry.config(prefix)
        assert config.colors.keys() | set(config.undecided_colors) >= {"red", "blue", "white"}
        assert repo.registry.location_parser(prefix)
    assert "signal-red" in repo.registry.config("BPR").palette["colors"]
    assert "signal-red" not in repo.registry.config("RVV").palette["colors"]


def test_override_applies_to_one_law_only(project):
    assert project.registry.config("BPR").colors == {"red": "#aa0000", "white": "#fefefe"}
    assert project.registry.config("RVV").colors == {"red": "#bb0000", "white": "#fefefe"}
    assert project.registry.config("BPR").undecided_colors == ["green"]


def test_merge():
    base = {"a": {"x": 1, "y": 2}, "b": [1], "c": 3}
    assert merge(base, {"a": {"y": 5}, "b": [2], "c": None}) == {"a": {"x": 1, "y": 5}, "b": [2]}
    assert base == {"a": {"x": 1, "y": 2}, "b": [1], "c": 3}


def test_select(project):
    assert [law.prefix for law in project.registry.select(None)] == ["BPR", "RVV", "TST"]
    assert [law.prefix for law in project.registry.select("RVV")] == ["RVV"]
    with pytest.raises(ConfigError, match="unknown law 'NOPE'"):
        project.registry.select("NOPE")


@pytest.mark.parametrize(
    ("change", "message"),
    [
        (lambda laws: laws.append(laws[0]), "duplicate prefix BPR"),
        (lambda laws: laws[0].update(prefix="bpr"), "uppercase"),
        (lambda laws: laws[0].update(bwb_id="123"), "BWB ID"),
        (lambda laws: laws[0].update(baseline_date="soon"), "entry BPR"),
        (lambda laws: laws[0].update(typo=1), "typo"),
        (lambda laws: laws[0].pop("name"), "name"),
    ],
)
def test_invalid_registry(project, change, message):
    edit_laws(project, change)
    with pytest.raises(ConfigError, match=message):
        Registry(project.root / "config")


def test_unknown_plugin(project):
    edit_laws(project, lambda laws: laws[0].update(location_parser="nowhere:Parser"))
    with pytest.raises(ConfigError, match="location parser for BPR"):
        project.registry.location_parser("BPR")


def test_malformed_color(project):
    path = project.root / "config" / "RVV" / "palette.json"
    path.write_text('{"colors": {"red": {"hex": "#BB0000"}}}')
    with pytest.raises(ConfigError, match="lowercase"):
        _ = project.registry.config("RVV").colors
