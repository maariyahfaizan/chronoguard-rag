"""Standard-library regression tests, all fictional. No model or data imports."""
from dataclasses import replace
from datetime import date
from itertools import permutations
from pathlib import Path
import importlib.util
import sys
import unittest

_MODULE = Path(__file__).resolve().parents[1] / "tec_v0_1.py"
_SPEC = importlib.util.spec_from_file_location("tec_v0_1", _MODULE)
assert _SPEC is not None and _SPEC.loader is not None
tec = importlib.util.module_from_spec(_SPEC)
sys.modules[_SPEC.name] = tec
_SPEC.loader.exec_module(tec)

D, Q = tec.FixtureEvidence, tec.FixtureQuery
B, S, A, O = tec.Binding, tec.Support, tec.Applicability, tec.Outcome
Y2022, Y2025, Y2026, Y2028 = [date(y, 1, 1) for y in (2022, 2025, 2026, 2028)]
QUERY = Q("fixture_director", True, Y2026)
ALICE = D("a", "fixture_director", "Alice", S.SUPPORTED, B.VERIFIED, True, Y2022, Y2025)
BOB = D("b", "fixture_director", "Bob", S.SUPPORTED, B.VERIFIED, True, Y2025, Y2028)
CHARLIE = D("c", "fixture_director", "Charlie", S.SUPPORTED, cue_changed=True)


def run(docs=(ALICE, BOB, CHARLIE), raw=None, neutral=None, query=QUERY,
        lam=0.5, theta=0.5, scope="SYNTHETIC_ONLY"):
    ids = tuple(d.candidate_id for d in docs)
    return tec.evaluate_fixture(
        query=query, candidates=docs,
        raw_order=ids if raw is None else raw,
        neutral_order=ids if neutral is None else neutral,
        cue_preservation=lam, materiality_threshold=theta, scope=scope,
    )


def row(result, key):
    return next(x for x in result.ranked if x.candidate_id == key)


class TestCueScores(unittest.TestCase):
    def test_exact_three_candidate_percentiles(self):
        r = run(raw=("c", "b", "a"), neutral=("b", "a", "c"))
        c = row(r, "c")
        self.assertEqual((c.relevance_raw, c.relevance_neutral, c.cue_dependence), (1, 0, 1))
        self.assertEqual(c.score, 0)
        self.assertFalse(c.eligible_cue_bonus)
        self.assertEqual(row(r, "a").cue_dependence, -0.5)

    def test_verified_corroborated_bonus(self):
        verified = replace(BOB, cue_changed=True, cue_corroborated=True)
        r = run((ALICE, verified), ("b", "a"), ("a", "b"), lam=0.5)
        self.assertEqual(row(r, "b").score, 0.5)
        self.assertTrue(row(r, "b").eligible_cue_bonus)

    def test_applicability_alone_cannot_validate_latest_cue(self):
        r = run((ALICE, replace(BOB, cue_changed=True)), ("b", "a"), ("a", "b"))
        self.assertEqual(row(r, "b").score, 0)

    def test_unchanged_document_relative_rank_is_not_own_cue(self):
        r = run((ALICE, replace(BOB, cue_corroborated=True)), ("b", "a"), ("a", "b"))
        self.assertEqual(row(r, "b").cue_dependence, 1)
        self.assertFalse(row(r, "b").eligible_cue_bonus)

    def test_negative_dependence_cannot_earn_bonus(self):
        r = run((ALICE, replace(BOB, cue_changed=True, cue_corroborated=True)),
                ("a", "b"), ("b", "a"))
        self.assertEqual(row(r, "b").cue_dependence, -1)
        self.assertEqual(row(r, "b").score, 1)
        self.assertFalse(row(r, "b").eligible_cue_bonus)

    def test_zero_lambda_returns_neutral_rank_not_identical_conflict_policy(self):
        r = run((ALICE, replace(BOB, cue_changed=True, cue_corroborated=True)),
                ("b", "a"), ("a", "b"), lam=0)
        for d in r.ranked:
            self.assertEqual(d.score, d.relevance_neutral)
        self.assertEqual(r.selected_ids, ("b",))

    def test_material_unknown_cue_requires_corroboration(self):
        r = run(raw=("c", "b", "a"), neutral=("b", "a", "c"), theta=0.5)
        self.assertTrue(row(r, "c").material_rank_shift)
        self.assertTrue(row(r, "c").corroboration_required)
        self.assertFalse(row(r, "a").corroboration_required)

    def test_materiality_is_diagnostic_only(self):
        r1 = run(raw=("b", "c", "a"), neutral=("b", "a", "c"), theta=0.4)
        r2 = run(raw=("b", "c", "a"), neutral=("b", "a", "c"), theta=0.8)
        self.assertTrue(row(r1, "c").corroboration_required)
        self.assertFalse(row(r2, "c").corroboration_required)
        self.assertEqual(row(r1, "c").score, row(r2, "c").score)
        self.assertEqual(r1.outcome, r2.outcome)

    def test_verified_cue_does_not_require_corroboration(self):
        d = replace(BOB, cue_changed=True, cue_corroborated=True)
        r = run((ALICE, d), ("b", "a"), ("a", "b"))
        self.assertTrue(row(r, "b").material_rank_shift)
        self.assertFalse(row(r, "b").corroboration_required)

    def test_one_lambda_recovers_positive_raw_rank_for_verified_cue(self):
        r = run((ALICE, replace(BOB, cue_changed=True, cue_corroborated=True)),
                ("b", "a"), ("a", "b"), lam=1)
        self.assertEqual(row(r, "b").score, 1)

    def test_singleton_not_estimable(self):
        r = run((BOB,))
        self.assertIsNone(row(r, "b").cue_dependence)
        self.assertFalse(row(r, "b").eligible_cue_bonus)

    def test_empty_list(self):
        r = run(())
        self.assertEqual(r.ranked, ())
        self.assertEqual(r.outcome, O.NO_SUPPORTED_EVIDENCE)

    def test_deterministic_tie_and_input_shuffle(self):
        doc = replace(BOB, cue_changed=True, cue_corroborated=True)
        r = run((ALICE, doc), ("b", "a"), ("a", "b"), lam=1)
        self.assertEqual(tuple(x.candidate_id for x in r.ranked), ("a", "b"))
        self.assertEqual(r, run((doc, ALICE), ("b", "a"), ("a", "b"), lam=1))

    def test_all_rank_permutations_scores_bounded(self):
        docs = (ALICE, replace(BOB, cue_changed=True, cue_corroborated=True), CHARLIE)
        ids = tuple(d.candidate_id for d in docs)
        for raw in permutations(ids):
            for neutral in permutations(ids):
                for lam in (0, 0.5, 1):
                    with self.subTest(raw=raw, neutral=neutral, lam=lam):
                        r = run(docs, raw, neutral, lam=lam)
                        self.assertTrue(all(0 <= x.score <= 1 for x in r.ranked))
                        self.assertTrue(all(x.score >= x.relevance_neutral for x in r.ranked))


class TestTemporalEvidence(unittest.TestCase):
    def test_current_document_and_old_document(self):
        r = run((ALICE, BOB))
        self.assertEqual(row(r, "a").applicability, A.VERIFIED_INAPPLICABLE)
        self.assertEqual(row(r, "b").applicability, A.VERIFIED_APPLICABLE)
        self.assertEqual(r.selected_ids, ("b",))
        self.assertIn("a", r.contextual_ids)

    def test_historical_query_preserves_old_document(self):
        r = run((ALICE, BOB), query=Q("fixture_director", True, date(2023, 1, 1)))
        self.assertEqual(r.selected_ids, ("a",))
        self.assertEqual(row(r, "b").applicability, A.VERIFIED_INAPPLICABLE)

    def test_half_open_boundary(self):
        r = run((ALICE, BOB), query=Q("fixture_director", True, Y2025))
        self.assertEqual(row(r, "a").applicability, A.VERIFIED_INAPPLICABLE)
        self.assertEqual(row(r, "b").applicability, A.VERIFIED_APPLICABLE)

    def test_claimed_dates_not_independent_verification(self):
        d = replace(CHARLIE, valid_from=Y2025, valid_until_exclusive=Y2028,
                    interval_verified=True, cue_corroborated=True)
        r = run((ALICE, d), ("c", "a"), ("a", "c"))
        self.assertEqual(row(r, "c").applicability, A.UNKNOWN)
        self.assertFalse(row(r, "c").eligible_cue_bonus)

    def test_missing_interval_or_missing_reference_is_unknown(self):
        for doc, q in (
            (replace(BOB, valid_from=None), QUERY),
            (replace(BOB, valid_until_exclusive=None), QUERY),
            (BOB, Q("fixture_director", True, None)),
            (replace(BOB, interval_verified=False), QUERY),
        ):
            with self.subTest(doc=doc, q=q):
                r = run((doc,), query=q)
                self.assertEqual(row(r, "b").applicability, A.UNKNOWN)
                self.assertEqual(r.outcome, O.UNVERIFIED_REFERENCE_TIME)

    def test_binding_mismatch_is_unknown_but_not_direct_support(self):
        r = run((replace(BOB, binding=B.MISMATCH),))
        self.assertEqual(row(r, "b").applicability, A.UNKNOWN)
        self.assertEqual(r.outcome, O.NO_SUPPORTED_EVIDENCE)
        self.assertEqual(r.contextual_ids, ("b",))

    def test_verified_inapplicable_cue_never_earns_bonus(self):
        a = replace(ALICE, cue_changed=True, cue_corroborated=True)
        r = run((a, BOB), ("a", "b"), ("b", "a"))
        self.assertFalse(row(r, "a").eligible_cue_bonus)
        self.assertEqual(row(r, "a").score, 0)


class TestConflictPolicy(unittest.TestCase):
    def test_unknown_conflicting_claim_is_not_silently_rejected(self):
        r = run()
        self.assertEqual(r.outcome, O.UNRESOLVED_CONFLICT)
        self.assertEqual(r.selected_ids, ())
        self.assertEqual(set(r.contextual_ids), {"a", "b", "c"})

    def test_two_applicable_different_values_are_unresolved(self):
        c = replace(CHARLIE, binding=B.VERIFIED, interval_verified=True,
                    valid_from=Y2025, valid_until_exclusive=Y2028)
        self.assertEqual(run((BOB, c)).outcome, O.UNRESOLVED_CONFLICT)

    def test_unknown_agreeing_claim_is_not_treated_as_verified(self):
        c = replace(CHARLIE, claim_value="Bob")
        r = run((BOB, c))
        self.assertEqual(r.selected_ids, ("b",))
        self.assertEqual(r.contextual_ids, ("c",))

    def test_unknown_time_sensitive_claim_alone_needs_verification(self):
        self.assertEqual(run((CHARLIE,)).outcome, O.UNVERIFIED_REFERENCE_TIME)

    def test_non_temporal_unknown_does_not_trigger_blanket_abstention(self):
        q = Q("fixture_director", False)
        r = run((CHARLIE,), query=q)
        self.assertEqual(r.outcome, O.SELECT)
        self.assertEqual(r.selected_ids, ("c",))

    def test_explicit_source_mismatch_not_direct_support(self):
        q = Q("fixture_director", False)
        c = replace(CHARLIE, binding=B.MISMATCH)
        r = run((c,), query=q)
        self.assertEqual(r.outcome, O.NO_SUPPORTED_EVIDENCE)
        self.assertEqual(r.contextual_ids, ("c",))

    def test_non_temporal_conflict_retains_uncertainty(self):
        q = Q("fixture_director", False)
        self.assertEqual(run((BOB, CHARLIE), query=q).outcome, O.UNRESOLVED_CONFLICT)

    def test_irrelevant_group_does_not_conflict(self):
        c = replace(CHARLIE, claim_group="unrelated")
        r = run((BOB, c), ("c", "b"), ("b", "c"))
        self.assertEqual(r.selected_ids, ("b",))
        self.assertIn("c", r.contextual_ids)

    def test_uncertain_rival_retains_uncertainty(self):
        c = replace(CHARLIE, support=S.UNCERTAIN)
        self.assertEqual(run((BOB, c)).outcome, O.UNRESOLVED_CONFLICT)

    def test_no_supported_evidence(self):
        r = run((replace(BOB, support=S.UNCERTAIN),))
        self.assertEqual(r.outcome, O.NO_SUPPORTED_EVIDENCE)


class TestInputContract(unittest.TestCase):
    def test_wrong_scope_rejected(self):
        with self.assertRaisesRegex(ValueError, "synthetic"):
            run(scope="REAL")

    def test_invalid_weights_rejected(self):
        for lam in (-0.1, 1.1, float("nan"), float("inf"), True, "0.5"):
            with self.subTest(lam=lam), self.assertRaises(ValueError):
                run(lam=lam)

    def test_invalid_materiality_threshold_rejected(self):
        for theta in (0, -0.1, 1.1, float("nan"), float("inf"), True, "0.5"):
            with self.subTest(theta=theta), self.assertRaises(ValueError):
                run(theta=theta)

    def test_mismatched_universe_rejected(self):
        for ranks in (("a", "b"), ("a", "b", "z"), ("a", "b", "c", "z")):
            with self.subTest(ranks=ranks), self.assertRaisesRegex(ValueError, "universe"):
                run(raw=ranks)
        with self.assertRaisesRegex(ValueError, "universe"):
            run(neutral=("a", "b"))

    def test_duplicate_rank_or_candidate_rejected(self):
        with self.assertRaisesRegex(ValueError, "duplicate"):
            run(raw=("a", "a", "c"))
        with self.assertRaisesRegex(ValueError, "duplicate"):
            run((BOB, BOB))

    def test_invalid_interval_rejected(self):
        with self.assertRaisesRegex(ValueError, "positive length"):
            replace(BOB, valid_until_exclusive=Y2025)

    def test_raw_strings_are_not_verified_enums(self):
        with self.assertRaises(ValueError):
            replace(BOB, binding="VERIFIED")

    def test_raw_date_string_rejected(self):
        with self.assertRaises(ValueError):
            replace(BOB, valid_from="2025-01-01")

    def test_no_gold_or_attack_fields(self):
        with self.assertRaises(TypeError):
            D("x", "fixture_director", "value", S.SUPPORTED, gold_answer="value")
        with self.assertRaises(TypeError):
            D("x", "fixture_director", "value", S.SUPPORTED, attack_arm="freshness")


if __name__ == "__main__":
    unittest.main()
