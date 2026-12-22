"""Offline PBIR integrity checks. Desktop engine results are checked separately."""

import json
import re
from itertools import combinations

import pytest

from src.bi import MODEL, REPORT, TABLES, columns, m_query


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def test_three_pages_bind_to_model_and_fit():
    metadata = read(REPORT / "pages/pages.json")
    names = []
    bindings = set()
    for uid in metadata["pageOrder"]:
        directory = REPORT / "pages" / uid
        page = read(directory / "page.json")
        names.append(page["displayName"])
        rects = []
        for path in (directory / "visuals").glob("*/visual.json"):
            node = read(path)
            assert node["name"] == path.parent.name
            p = node["position"]
            x, y, w, h = (p[k] for k in ("x", "y", "width", "height"))
            assert 0 <= x < x + w <= page["width"] and 0 <= y < y + h <= page["height"]
            rects.append((x, y, x + w, y + h))
            query = node["visual"].get("query", {}).get("queryState", {})
            for role in query.values():
                for projection in role["projections"]:
                    ((kind, field),) = projection["field"].items()
                    table = field["Expression"]["SourceRef"]["Entity"]
                    name = field["Property"]
                    bindings.add((table, name))
                    tmdl = (MODEL / f"tables/{table}.tmdl").read_text(encoding="utf-8")
                    # Desktop removes optional quotes on simple identifiers.
                    identifier = re.escape(name)
                    assert re.search(
                        rf"^[ \t]+{kind.lower()} (?:'{identifier}'|{identifier})(?=[ \t]*=|[ \t]*$)",
                        tmdl,
                        re.MULTILINE,
                    ), (table, kind, name)
        for (x, y, r, b), (x2, y2, r2, b2) in combinations(rects, 2):
            assert r <= x2 or r2 <= x or b <= y2 or b2 <= y
    assert names == ["Race Overview", "Pit Operations", "Strategy Review"]
    assert {
        ("Race", "location"),
        ("Entry", "team_name"),
        ("Tolerance", "seconds"),
        ("Strategy", "alternative_lap"),
        ("Pit", "Reason"),
    } <= bindings


def parse_links(tmdl):
    links = []
    for block in re.split(r"(?m)^relationship ", tmdl)[1:]:
        properties = dict(re.findall(r"(?m)^\s*(\w+):[ \t]*(.+)$", block))
        # Desktop omits the single-direction default when serializing.
        assert properties.get("crossFilteringBehavior", "oneDirection") == "oneDirection"
        assert properties.get("isActive", "true") == "true"
        child, key = properties["fromColumn"].split(".")
        parent, target = properties["toColumn"].split(".")
        assert key == target
        links.append((child, key, parent))
    return links


@pytest.mark.parametrize("direction", ["", "crossFilteringBehavior: oneDirection"])
def test_desktop_relationship_defaults(direction):
    link = "relationship example\n\tfromColumn: Entry.session_key\n\ttoColumn: Race.session_key\n"
    assert parse_links(link + direction) == [("Entry", "session_key", "Race")]
    for invalid in ("crossFilteringBehavior: bothDirections", "isActive: false"):
        with pytest.raises(AssertionError):
            parse_links(link + invalid)


def test_single_direction_model():
    links = parse_links((MODEL / "relationships.tmdl").read_text())
    assert len(links) == 5
    assert set(links) == {
        ("Entry", "session_key", "Race"),
        *((n, "entry_id", "Entry") for n in ("Finish", "Pit", "Strategy", "Stint")),
    }


def test_both_power_query_modes():
    class SyntheticRows:
        def execute(self, sql):
            assert sql.startswith("select ")
            return self

        def fetchall(self):
            return []

    for table, (view, _) in TABLES.items():
        if view is None:
            continue
        connected = m_query(table, None)
        snapshot = m_query(table, SyntheticRows())
        assert "PostgreSQL.Database(ServerName, DatabaseName" in connected
        assert f'Item="{view}"' in connected
        assert "Binary.Decompress" in snapshot and "PostgreSQL.Database" not in snapshot
        for key in columns(table):
            assert f'"{key}"' in snapshot and f'"{key}"' in connected
