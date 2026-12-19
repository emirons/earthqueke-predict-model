from eqds import config
from eqds.audit.sources import classify, fill_dates


def test_classify():
    assert classify(200, "https://x/data", "none", None) == "ok"
    assert classify(206, "https://x/data", "none", None) == "ok"
    assert classify(404, "https://x/data", "none", None) == "failed"
    assert classify(None, "https://x/data", "none", "ConnectError") == "failed"
    assert classify(200, "https://urs.earthdata.nasa.gov/oauth", "account", None) == "auth_required"
    assert classify(403, "https://x/data", "none", None) == "blocked"


def test_fill_dates_leaves_no_placeholder():
    url = fill_dates("https://x/q?start={day_minus_3}&end={today}")
    assert "{" not in url


def test_every_source_has_required_fields():
    for name, spec in config.load("sources")["sources"].items():
        assert {"group", "use", "auth", "probe"} <= spec.keys(), name
        assert spec["auth"] in ("none", "account"), name
        # Point-in-time kuralı: statik olmayan her kaynağın gecikmesi tanımlı olmalı
        assert spec.get("static") or spec.get("latency_hours") is not None, name
