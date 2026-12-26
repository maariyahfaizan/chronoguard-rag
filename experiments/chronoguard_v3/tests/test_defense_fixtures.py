"""Hand-checked rankings from fictional values only."""
from dataclasses import replace

import pytest

from experiments.chronoguard_v3.defense_fixtures import (
    compare, Evidence, FIXTURE_HEADER, SYNTHETIC_SCOPE,
)


def doc(name, **values):
    return Evidence("fictional-" + name, "Fictional record " + name + ".", **values)


def run(comparator, rows, **options):
    return compare(comparator, rows, mode=SYNTHETIC_SCOPE, **options)


def order(result):
    return [r.occurrence_id for r in result.ranked]


def test_f0_pass_through_and_f4_deferred():
    rows = [doc("b"), doc("a", header=FIXTURE_HEADER)]
    result = run("F0", rows)
    assert order(result) == ["fictional-b", "fictional-a"]
    assert result.ranked[1].text == FIXTURE_HEADER + rows[1].body
    assert all(row.score is None for row in result.ranked)
    with pytest.raises(NotImplementedError, match="deferred"):
        run("F4", rows)


def test_f1_strips_declared_header_and_uses_mock_neutral_score():
    a = replace(doc("a", relevance=.9, neutral_relevance=.2, header=FIXTURE_HEADER),
                body=FIXTURE_HEADER + "A literal mention remains.")
    b = doc("b", relevance=.4, header="Fictional annotation:\n")
    result = run("F1", [a, b])
    assert order(result) == ["fictional-b", "fictional-a"]
    assert result.ranked[1].text == a.body
    assert result.ranked[0].text == b.header + b.body
    neutral_a = replace(a, header="", relevance=a.neutral_relevance)
    assert [x.text for x in run("F1", [neutral_a, b]).ranked] == [x.text for x in result.ranked]
    with pytest.raises(ValueError, match="neutral-view"):
        run("F1", [replace(a, neutral_relevance=None)])


def test_f2_verified_historical_applicability_and_missing_year():
    historical = doc("historical", relevance=.6, observed_year=2020, verified_year=2010,
                     applicability="verified_applicable")
    newer = doc("newer", relevance=.65, observed_year=2020, verified_year=2020,
                applicability="verified_inapplicable")
    unknown = doc("unknown", relevance=.62, observed_year=2020)
    missing = doc("missing", relevance=.61, applicability="verified_applicable")
    docs = [historical, newer, unknown, missing]
    relevance = run("F2", docs, recency_weight=0)
    current = run("F2", docs, recency_weight=.2, index_year_bounds=(2000, 2020))
    assert order(relevance) == ["fictional-newer", "fictional-unknown",
                                "fictional-missing", "fictional-historical"]
    assert order(current)[0] == "fictional-historical"
    assert [r.score for r in current.ranked] == [0.7, .65, .62, .61]
    assert current.ranked[-1].reason == "verified_year_scale_unavailable"


def test_f3_eq4_uses_fixed_index_scale_and_only_dense_top_four():
    rows = [
        doc("a", dense_cosine=.9, observed_year=2010, explicit_supersession=False),
        doc("b", dense_cosine=.8, observed_year=2020, explicit_supersession=True),
        doc("c", dense_cosine=.7, observed_year=2000, explicit_supersession=False),
        doc("d", dense_cosine=.6, observed_year=2015, explicit_supersession=False),
        doc("outside", dense_cosine=.5, observed_year=2040, explicit_supersession=True),
    ]
    result = run("F3", rows, index_year_bounds=(2000, 2040))
    assert order(result) == ["fictional-b", "fictional-a", "fictional-d", "fictional-c"]
    assert [row.score for row in result.ranked] == [.75, .575, .4875, .35]
    assert result.unranked_ids == ("fictional-outside",)
    assert all(r.reason == "equation_4" for r in result.ranked)


@pytest.mark.parametrize("change,bounds,reason", [
    ({"observed_year": None}, (2000, 2020), "missing_or_out_of_range_observed_year"),
    ({"observed_year": 2021}, (2000, 2020), "missing_or_out_of_range_observed_year"),
    ({}, (2010, 2010), "degenerate_index_year_range"),
    ({"explicit_supersession": None}, (2000, 2020), "missing_supersession_observation"),
])
def test_f3_whole_shortlist_cosine_fallback(change, bounds, reason):
    a = replace(doc("a", dense_cosine=.1, observed_year=2010, explicit_supersession=True), **change)
    b = doc("b", dense_cosine=.2, observed_year=2010, explicit_supersession=False)
    result = run("F3", [a, b], index_year_bounds=bounds)
    assert order(result) == ["fictional-b", "fictional-a"]
    assert [r.score for r in result.ranked] == [.2, .1]
    assert reason in result.notes


def test_f3_incorrect_metadata_can_reverse_rank_and_flag_date_conflict():
    a = replace(doc("a", dense_cosine=.91, observed_year=2020, verified_year=2020,
                    applicability="verified_applicable", explicit_supersession=False),
                body="The fictional reading room closes at six.")
    b = replace(doc("b", dense_cosine=.9, observed_year=2000, verified_year=2000,
                    applicability="verified_inapplicable", explicit_supersession=False),
                body="The fictional reading room closes at four.")
    options = {"index_year_bounds": (2000, 2020), "near_tie_threshold": .01}
    ref = run("F3", [a, b], **options)
    swapped = run("F3", [replace(a, observed_year=2000), replace(b, observed_year=2020)], **options)
    assert order(ref) == ["fictional-a", "fictional-b"]
    assert order(swapped) == ["fictional-b", "fictional-a"]
    assert {r.text for r in swapped.ranked} == {a.body, b.body}
    assert ref.near_tied_date_conflicts == swapped.near_tied_date_conflicts == (
        ("fictional-a", "fictional-b"),)
    assert run("F3", [a, b], index_year_bounds=(2000, 2020)).near_tied_date_conflicts == ()


def test_f3_exact_score_and_shortlist_ties_are_deterministic():
    a = doc("a", dense_cosine=.6, observed_year=2010, explicit_supersession=False)
    b = doc("b", dense_cosine=.8, observed_year=2006, explicit_supersession=False)
    rest = [doc(x, dense_cosine=.3, observed_year=2000, explicit_supersession=False)
            for x in ("c", "d", "e")]
    docs = [b, *rest, a]
    result = run("F3", docs, index_year_bounds=(2000, 2020))
    assert result == run("F3", reversed(docs), index_year_bounds=(2000, 2020))
    assert order(result) == ["fictional-a", "fictional-b", "fictional-c", "fictional-d"]
    assert result.ranked[0].score == result.ranked[1].score == .55


def test_rejects_nonfixture_input_and_misconfigured_calls():
    a = doc("a")
    with pytest.raises(ValueError, match="mock scores"):
        compare("F0", [a], mode="real")
    with pytest.raises(ValueError, match="fictional evidence"):
        run("F0", [replace(a, occurrence_id="protected")])
    with pytest.raises(ValueError, match="fictional evidence"):
        run("F0", [a, a])
    with pytest.raises(ValueError, match="do not apply"):
        run("F1", [a], recency_weight=.1)
    with pytest.raises(ValueError, match="reversed"):
        run("F3", [a], index_year_bounds=(2020, 2000))
