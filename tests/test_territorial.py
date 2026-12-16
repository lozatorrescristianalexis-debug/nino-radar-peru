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
