from datetime import datetime
from types import SimpleNamespace

from app.profile_ledger import chart_fingerprint, evidence_by_domain


def _request(**overrides):
    values = {
        "birth_datetime": datetime(1994, 5, 10, 9, 30),
        "timezone": "Asia/Kolkata",
        "latitude": 26.8467,
        "longitude": 80.9462,
        "ayanamsa": "lahiri",
        "profile_name": "First name must not matter",
    }
    values.update(overrides)
    return SimpleNamespace(**values)


def test_chart_fingerprint_excludes_name_and_profile_identity():
    first = _request(profile_reference="browser-profile-a")
    renamed = _request(profile_name="A different name", profile_reference="browser-profile-b")

    assert chart_fingerprint(first) == chart_fingerprint(renamed)


def test_chart_fingerprint_changes_when_calculation_inputs_change():
    first = _request()
    changed = _request(longitude=77.5946)

    assert chart_fingerprint(first) != chart_fingerprint(changed)


def test_evidence_by_domain_preserves_the_newest_entry_first():
    newest = {"domain": "relationships", "timing": {"candidate_windows": [{"start": "2028-01-01"}]}}
    older = {"domain": "relationships", "timing": {"candidate_windows": [{"start": "2027-01-01"}]}}

    indexed = evidence_by_domain([newest, older, {"domain": "career"}])

    assert indexed["relationships"] is newest
    assert indexed["career"]["domain"] == "career"
