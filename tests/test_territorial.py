import pytest
from fastapi.testclient import TestClient

from nino_radar.api.app import app
from nino_radar.data.loader import load_provinces_daily
from nino_radar.pipelines.local import fit_local
from nino_radar.selection.selector import select


def test_active_province_is_locally_scored():
    client = TestClient(app)
    snapshot = client.get("/api/models/active").json()
    rows = snapshot["territories"]
    assert len(rows["province"]) == 195 and len(rows["region"]) == 25
    province = client.get("/api/provinces?region_code=PE-PIU").json()["provinces"][0]
    local = province["local_model"]
    assert local["version"] == snapshot["version"]
    assert local["score"] == rows["province"][province["province_code"]]["score"]
    assert local["is_anomaly"] == (local["score"] >= local["threshold"])


def test_future_changes_leave_selection_unchanged(tmp_path):
    snapshot = TestClient(app).get("/api/models/active").json()
    frame = load_provinces_daily(region_code="PE-PIU")
    frame = frame.loc[frame.ubigeo_prov == "2001"].copy()
    args = snapshot["dates"], snapshot["settings"]
    first = fit_local(frame, tmp_path / "first", *args)
    frame.loc[frame.date >= snapshot["dates"]["holdout_start"], "tmax"] += 50
    second = fit_local(frame, tmp_path / "second", *args)
    for field in ("model", "threshold", "validation"):
        assert first[field] == second[field]
    assert first["score"] != second["score"]


def test_degenerate_selection():
    with pytest.raises(ValueError, match="No eligible"):
        select({"dbscan": {"eligible": False}}, "clustering")


def test_partial_promotion_keeps_previous_active_version(tmp_path):
    from nino_radar.registry.releases import activate, write_json

    write_json(tmp_path / "active.json", {"version": "working"})
    write_json(
        tmp_path / "territorial/new/results.json",
        {"version": "new", "territories": {"region": {}, "province": {}}},
    )
    with pytest.raises(ValueError, match="partial"):
        activate(tmp_path, "new")
    assert (tmp_path / "active.json").read_text().find("working") >= 0


@pytest.mark.parametrize(("level", "path"), [("region", "regions"), ("province", "provinces")])
def test_catalog_profiles_match_active_groups_and_projection(level, path):
    client = TestClient(app)
    release = client.get("/api/models/active").json()
    catalog = client.get("/api/" + path).json()
    assert catalog["profile_model"] == release["regimes"][level]
    expected = release["territories"][level]
    assert len(catalog[path]) == len(expected)
    for territory in catalog[path]:
        trained = expected[territory[level + "_code"]]
        for field in ("cluster", "pc1", "pc2"):
            assert territory[field] == territory["local_model"][field] == trained[field]


def test_province_counts_include_unassigned_missing_and_stale_readings():
    from nino_radar.api.provincial_summary import provincial_summary

    a = {
        "cluster": 0,
        "date": "2026-01-02",
        "is_anomaly": True,
        "status": "trained",
        "holdout_rate": 0.5,
        "holdout_days": 10,
    }
    b = dict(a, cluster=1, date="2026-01-01", is_anomaly=False, holdout_rate=0, holdout_days=90)
    result = provincial_summary([a, b, {"cluster": -1}, {}])
    assert result["total"] == 4
    assert result["majority_cluster"] is None
    assert result["unusual"] == 1 and result["typical"] == 0
    assert result["date"] == a["date"]
    assert result["holdout_rate"] == 0.05
    assert result["groups"] == [{"cluster": g, "count": 1} for g in (-1, 0, 1, None)]
    assert provincial_summary([a, a, b])["majority_cluster"] == 0
    assert provincial_summary([a, b])["majority_cluster"] is None
    assert provincial_summary([])["holdout_rate"] is None


def test_region_summary_matches_its_province_catalog():
    from collections import Counter

    client = TestClient(app)
    provinces = client.get("/api/provinces").json()["provinces"]
    for region in client.get("/api/regions").json()["regions"]:
        members = [p["local_model"] for p in provinces if p["region_code"] == region["region_code"]]
        summary = region["provincial_summary"]
        counts = Counter(p["cluster"] for p in members)
        assert summary["total"] == len(members)
        assert {g["cluster"]: g["count"] for g in summary["groups"]} == counts
        assert summary["majority_cluster"] == next(
            (g for g, n in counts.items() if g >= 0 and n * 2 > len(members)), None
        )
        current = [p for p in members if p["status"] == "trained" and p["date"] == summary["date"]]
        assert summary["unusual"] == sum(p["is_anomaly"] for p in current)
        assert summary["typical"] == sum(not p["is_anomaly"] for p in current)
        days = sum(p["holdout_days"] for p in members)
        assert summary["holdout_rate"] == pytest.approx(
            sum(p["holdout_days"] * p["holdout_rate"] for p in members) / days
        )
