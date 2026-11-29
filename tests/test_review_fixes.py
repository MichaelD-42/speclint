"""Regressions from the final branch review."""

import json

import pytest
from conftest import item_only

from speclint.checks import Requirement, check, report
from speclint.cli import main
from speclint.ears import ears_pattern
from speclint.profiles import load_profile
from speclint.review import merge


def findings(texts, profile="system", ears=False, lang="auto"):
    p = load_profile(profile, ears)
    reqs = [Requirement(f"R-{i}", t) for i, t in enumerate(texts)]
    return [
        (f["rule"], f["match"])
        for r in report(check(reqs, lang, p), p)["requirements"]
        for f in r["findings"]
    ]


def test_merge_cli_exits_0_and_reports_new_summary(tmp_path, capsys):  # C1
    src = tmp_path / "s.md"
    src.write_text("- R-1: The controller shall start quickly.\n")
    results = tmp_path / "r.json"
    main(["check", str(src), "-o", str(results)])
    review = tmp_path / "x.review.json"
    review.write_text('{"reviews": []}')
    capsys.readouterr()
    assert main(["merge", str(results), str(review)]) == 0
    assert "need clarification" in capsys.readouterr().out


def test_merge_of_results_without_profile_does_not_crash(tmp_path):  # I7
    src = tmp_path / "s.md"
    src.write_text("- R-1: The controller shall start quickly.\n")
    results = tmp_path / "r.json"
    main(["check", str(src), "-o", str(results)])
    doc = json.loads(results.read_text())
    del doc["profile"]
    results.write_text(json.dumps(doc))
    review = tmp_path / "x.review.json"
    review.write_text('{"reviews": []}')
    assert main(["merge", str(results), str(review)]) == 0


@pytest.mark.parametrize(
    "lang,text,pattern",
    [
        (
            "de",
            "Wenn die Spannung unter 1,5 V fällt, muss das Steuergerät den Ausgang abschalten.",
            "event",
        ),  # I1
        (
            "en",
            "When the speed exceeds 1,000 rpm, the system shall limit the torque.",
            "event",
        ),  # I1
        ("de", "Die Ausgänge müssen kurzschlussfest sein.", "ubiquitous"),  # I2
        ("en", "The system shall check if the value is valid.", "ubiquitous"),  # I3
        (
            "en",
            "The system shall store the data after each ignition cycle.",
            "ubiquitous",
        ),  # I3
    ],
)
def test_ears_review_regressions(lang, text, pattern):
    assert ears_pattern(text, lang)[0] == pattern


def test_id_prefix_is_not_an_acronym():  # I4
    p = load_profile("customer")
    reqs = [
        Requirement("LH-001", "Das Steuergerät muss starten."),
        Requirement("LH-002", "Das Steuergerät muss gemäß LH-001 starten."),
    ]
    rules = [
        f["rule"]
        for r in report(check(reqs, "de", p), p)["requirements"]
        for f in r["findings"]
    ]
    assert "undefined-acronym" not in rules


def test_switch_states_are_not_acronyms():  # I5
    hits = findings(
        [
            "Der Schalter muss in Stellung AUS oder EIN stehen.",
            "The switch shall be OFF in position ON.",
        ]
    )
    assert not [m for r, m in hits if r == "undefined-acronym"]


@pytest.mark.parametrize(
    "text",
    [
        "The ECU shall provide one I/O port.",
        "The ECU shall support TCP/IP.",
        "See www.example.com/docs for details.",
    ],
)
def test_caps_pairs_and_hosts_are_not_oblique(text):  # I5
    assert not [m for r, m in findings([text], lang="en") if r == "oblique"]


def test_ears_with_profile_that_disables_ears_rule_does_not_crash(tmp_path):  # I6
    f = tmp_path / "p.toml"
    f.write_text('[profile]\nextends = "system"\ndisable = ["ears-nonconforming"]\n')
    hits = findings(
        ["Das System muss X speichern und muss Y speichern."],
        str(f),
        ears=True,
        lang="de",
    )
    assert ("ears-nonconforming", "muss") in hits


@pytest.mark.parametrize("cmd", ["merge", "batches"])
def test_unreadable_results_exit_2_and_stay_untouched(tmp_path, capsys, cmd):
    results = tmp_path / "r.json"
    results.write_text("{broken")
    args = (
        [str(tmp_path / "x.review.json")]
        if cmd == "merge"
        else ["--out", str(tmp_path / "b")]
    )
    assert main([cmd, str(results), *args]) == 2
    assert "error:" in capsys.readouterr().err
    assert results.read_text() == "{broken"
    assert main([cmd, str(tmp_path / "missing.json"), *args]) == 2


@pytest.mark.parametrize(
    "rv",
    [
        {"findings": [{"index": 0, "rule": "vague-term", "verdict": ["confirmed"]}]},
        {"findings": [], "kind": ["requirement"]},
    ],
)
def test_unhashable_verdict_or_kind_is_reported_not_a_crash(tmp_path, rv):
    p = item_only("customer")
    d = report(check([Requirement("R1", "The ECU shall respond fast.")], "en", p), p)
    f = tmp_path / "a.review.json"
    f.write_text(json.dumps({"reviews": [{"key": 0, "id": "R1", **rv}]}))
    _, problems = merge(d, [f])
    assert problems


@pytest.mark.parametrize("cmd", ["merge", "batches"])
def test_json_that_is_not_results_exits_2(tmp_path, capsys, cmd):
    results = tmp_path / "batch-001.json"
    results.write_text('{"reviews": []}')
    args = [str(results)] if cmd == "merge" else ["--out", str(tmp_path / "b")]
    assert main([cmd, str(results), *args]) == 2
    assert "error:" in capsys.readouterr().err


def test_decimal_verdicts_align_per_language(tmp_path):
    p = load_profile("system")
    p.labels = []
    reqs = [
        Requirement("E1", "The supply shall be 1.5 V."),
        Requirement("E2", "The supply shall be 2.5 V."),
        Requirement("E3", "The supply shall be 3,5 V."),
        Requirement("G1", "Die Spannung muss 1,5 V betragen."),
        Requirement("G2", "Die Spannung muss 2,5 V betragen."),
        Requirement("G3", "Die Spannung muss 3.5 V betragen."),
    ]
    d = report(check(reqs, "auto", p), p)
    keys = {
        r["id"]: (k, i)
        for k, r in enumerate(d["requirements"])
        for i, f in enumerate(r["findings"])
        if f["rule"] == "decimal-format"
    }
    assert set(keys) == {"E3", "G3"}
    f = tmp_path / "a.review.json"
    f.write_text(
        json.dumps(
            {
                "reviews": [
                    {
                        "key": keys[rid][0],
                        "id": rid,
                        "findings": [
                            {
                                "index": keys[rid][1],
                                "rule": "decimal-format",
                                "verdict": v,
                            }
                        ],
                    }
                    for rid, v in (("E3", "confirmed"), ("G3", "dismissed"))
                ]
            }
        )
    )
    d, _ = merge(d, [f])
    k, i = keys["G3"]
    assert d["requirements"][k]["findings"][i]["dismissed"] is True


def test_related_is_capped_and_counted():
    from speclint.checks import Result
    from speclint.spec_checks import RELATED, check_spec

    rs = [
        Result(Requirement(f"R{i}", f"The QWZ unit shall send frame {i}."), "en")
        for i in range(10)
    ]
    check_spec(rs, {"undefined-acronym"})
    for key, r in enumerate(rs):
        (f,) = r.findings
        assert len(f.related) == RELATED and f.related_count == 9
        assert key not in [x["key"] for x in f.related]
