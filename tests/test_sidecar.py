import json

import pytest

from wetsvg.sidecar import law_errors, schema_errors


def load(project, name):
    return json.loads((project.root / name).read_text())


@pytest.mark.parametrize("name", ["BPR-B7-A01a", "RVV-B1-C22a", "TST-H2-A01"])
def test_valid(project, name):
    data = load(project, f"images/{name}.json")
    assert schema_errors(data, project.sidecar_schema) == []
    assert law_errors(data, project.registry[name[:3]]) == []


def test_invalid(project):
    data = load(project, "invalid/BPR-B7-A02.json")
    errors = "\n".join(schema_errors(data, project.sidecar_schema))
    assert "'relations' is a required property" in errors
    assert "$.qa.review_status" in errors
    assert "$.legal.version_date" in errors


@pytest.mark.parametrize("group", ["legal", "source", "semantics", "commons", "qa", "relations"])
def test_every_group_is_required_and_closed(project, group):
    data = load(project, "images/BPR-B7-A01a.json")
    data[group]["typo"] = 1
    assert "typo" in schema_errors(data, project.sidecar_schema)[0]
    del data[group]
    assert group in schema_errors(data, project.sidecar_schema)[0]


def test_reviewed_needs_more_than_draft(project):
    data = load(project, "images/RVV-B1-C22a.json")
    data["qa"]["review_status"] = "reviewed"
    errors = "\n".join(schema_errors(data, project.sidecar_schema))
    for field in ("meaning_nl", "meaning_en", "category", "method", "authors"):
        assert field in errors


def test_removed_in(project):
    data = load(project, "images/BPR-B7-A01a.json")
    data["legal"]["removed_in"] = "2027-01-01"
    assert schema_errors(data, project.sidecar_schema) == []
    data["legal"]["removed_in"] = "later"
    assert schema_errors(data, project.sidecar_schema)


def test_sidecar_of_another_law(project):
    data = load(project, "images/BPR-B7-A01a.json")
    assert len(law_errors(data, project.registry["RVV"])) == 3
