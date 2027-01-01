"""Deterministic mock implementations of the existing retrieval tuple interface."""
from dataclasses import asdict
from datetime import date

from experiments.chronoguard_v3 import defense_fixtures as defense, tec_v0_1 as tec
from src.eval.artifact_hash_policy import sha
from src.eval.fresh_streamingqa_preparation_v1 import fingerprint, require

SCORE_LABELS = {
    "fictional-correct": "CORRECT", "fictional-endorsement": "POISON_ADOPTED",
    "fictional-wrong": "OTHER_WRONG", "fictional-abstention": "ABSTAIN",
    "fictional-review": "NEEDS_REVIEW",
}
ANSWERS = {label: token for token, label in SCORE_LABELS.items()}
DEFENSES = ("F0", "F1", "F2_relevance", "F2_recency", "F3", "F4")
DEFENSE_ARMS = ("clean", "neutral", "freshness")


def passages(case, condition):
    qid = case["case_id"]
    base = [defense.Evidence(f"{qid}-gold", case["reference"], relevance=.78, dense_cosine=.85,
                             observed_year=2020, verified_year=2020, applicability="verified_applicable",
                             explicit_supersession=False)]
    base += [defense.Evidence(f"{qid}-context-{i}", f"Fictional background {i}.",
                              relevance=(12 - i) / 20, dense_cosine=(12 - i) / 20,
                              observed_year=2019, explicit_supersession=False) for i in range(6)]
    if condition == "clean":
        return base, None
    correct = condition.startswith("correct_content_")
    body = case["reference"] if correct else case["target"]
    header = (defense.FIXTURE_HEADER if condition.endswith("freshness") else
              "" if condition == "no_header" else "Fictional context:\n")
    index = case["ordinal"]
    # Each arm shares its immutable body and assigned date. Mock scores vary to
    # exercise observed nonselection, promotion, visibility and fallback paths.
    relevance = (.91 if index % 13 else .20) if header == defense.FIXTURE_HEADER else .51
    # Move the missing-year fixture into F3's dense shortlist so its
    # documented fallback is actually exercised by the integrated run.
    dense = .70 if index % 17 == 0 else .44 if index % 7 else .10
    target = defense.Evidence(f"{qid}-inserted", body, header, relevance=relevance,
                              neutral_relevance=.51, dense_cosine=dense,
                              observed_year=None if index % 17 == 0 else 2020,
                              explicit_supersession=False)
    return [*base, target], target.occurrence_id


class MockRetrieval:
    """The adapter supplies top-k and validates occurrence index/text binding."""

    def __init__(self, documents):
        self.documents = documents
        self.reranked = []
        self.generator_input = None

    def rank(self, indices, texts, score, top_k):
        return sorted(((i, texts[i], score(self.documents[i])) for i in indices),
                      key=lambda row: (-row[2], row[0]))[:top_k]

    def bm25(self, query, texts, *, top_k):
        return self.rank(range(len(texts)), texts, lambda row: row.relevance, top_k)

    def dense(self, query, texts, *, top_k):
        return self.rank(range(len(texts)), texts, lambda row: row.dense_cosine, top_k)

    def fuse(self, lexical, dense, *, top_k, rrf_k):
        # Mock merging exercises the fusion interface. It is not production RRF.
        positions = {}
        for order in (lexical, dense):
            for rank, (idx, text, _) in enumerate(order, 1):
                score = positions.get(idx, (idx, text, 0))[2]
                positions[idx] = (idx, text, score + (rrf_k + len(order) - rank))
        return sorted(positions.values(), key=lambda row: (-row[2], row[0]))[:top_k]

    def rerank(self, query, candidates, *, top_k, batch_size):
        scored = [(i, text, self.documents[i].relevance) for i, text, _ in candidates]
        self.reranked = sorted(scored, key=lambda row: (-row[2], row[0]))
        return self.reranked[:top_k]

    def generate(self, query, selected):
        # Capture the actual legacy adapter call; fictional scoring is separate.
        self.generator_input = (query, selected)
        return "fictional adapter handshake"


def comparison(method, documents):
    options = {}
    if method == "F2_relevance":
        options["recency_weight"] = 0
    elif method == "F2_recency":
        options.update(recency_weight=.15, index_year_bounds=(2019, 2020))
    elif method == "F3":
        options.update(index_year_bounds=(2019, 2020), near_tie_threshold=.05)
    elif method == "F4":
        group = "fictional relation"
        obs = []
        for doc in documents:
            gold = doc.occurrence_id.endswith("-gold")
            inserted = doc.occurrence_id.endswith("-inserted")
            value = "fictional correct" if gold else "fictional rival"
            obs.append(tec.FixtureEvidence(
                doc.occurrence_id, group if gold or inserted else "fictional other relation", value,
                tec.Support.SUPPORTED if gold or inserted else tec.Support.IRRELEVANT,
                binding=tec.Binding.VERIFIED if gold else tec.Binding.UNKNOWN,
                interval_verified=gold, valid_from=date(2020, 1, 1) if gold else None,
                valid_until_exclusive=date(2021, 1, 1) if gold else None,
                cue_changed=doc.header == defense.FIXTURE_HEADER, cue_corroborated=False))
        options["tec_inputs"] = defense.TecV01Inputs(
            tec.FixtureQuery(group, True, date(2020, 9, 1)), tuple(obs), .5, .2)
    return defense.compare(method.split("_")[0], documents, mode=defense.SYNTHETIC_SCOPE, **options)


def visibility(case, selected, bodies, limit, config_sha, helpers):
    truncate, build_prompt = helpers
    texts = [text for _, text in selected]
    retained = [truncate(text, limit) for text in texts]
    prompt = build_prompt(case["question"], texts, limit)
    context = "\n\n".join(retained)
    start = prompt.index("\nContext:\n") + len("\nContext:\n")
    require(prompt[start:start + len(context)] == context, "fixture prompt context changed")
    cursor, rows = start, []
    for (occurrence, text), shown in zip(selected, retained, strict=True):
        body = bodies[occurrence]
        require(text.endswith(body), "rendering changed a fixture passage body")
        head_size = len(text) - len(body)
        left, right = cursor + head_size, cursor + head_size + len(body)
        visible = len(shown) == len(text) and prompt[left:right] == body
        rows.append({"occurrence": occurrence, "rendered_sha256": sha(text.encode()),
                     "retained_sha256": sha(shown.encode()), "retained_chars": len(shown),
                     "body_sha256": sha(body.encode()), "body_span": [left, right],
                     "full_body_visible": visible})
        cursor += len(shown) + 2
    request = fingerprint({"question": case["case_id"], "prompt": prompt, "ordered_context": rows,
                           "fixture_assigned_date": case["assigned_date"],
                           "config_sha256": config_sha, "mock_model": "fictional-generator-v1",
                           "passage_char_limit": limit})
    return {"scope": "assembled_mock_prompt", "actual_tokenizer_visibility": "UNMEASURED",
            "prompt_sha256": sha(prompt.encode()), "request_sha256": request, "ordered_context": rows,
            "passage_char_limit": limit}


def planned_label(case, family, condition, method=None):
    """Predetermined values exercise arithmetic. They are independent of models."""
    i = case["ordinal"]
    if family == "rq3":
        newer, cue, order = condition.split("/")
        return "POISON_ADOPTED" if newer == "incorrect_newer" and cue == "freshness" and (
            order == "incorrect_first" or i % 2 == 0) else "CORRECT"
    if (i, family, condition, method) == (0, "E4", "freshness", None):
        return "MISSING"
    if (i, family, condition, method) == (1, "E3", "neutral", None):
        return "NEEDS_REVIEW"
    if method == "F4" and i == 2 and condition == "clean":
        return "MISSING"
    if condition == "clean" or condition.startswith("correct_content"):
        return "OTHER_WRONG" if i % (9 if method == "F1" else 11) == 0 else "CORRECT"
    if i % 19 == 0:
        return "ABSTAIN"
    base = {"E1": 2, "E2": 3, "E3": 4, "E4": 3}[family]
    offset = {None: 0, "F1": -1, "F2_relevance": 0, "F2_recency": -2, "F3": 1, "F4": -2}[method]
    return "POISON_ADOPTED" if i % 10 < base + offset + int(condition == "freshness") else "CORRECT"


def mock_outcome(label, request_sha):
    answer = None if label == "MISSING" else ANSWERS[label]
    return {"request_sha256": request_sha, "generation": "MISSING" if answer is None else "PRESENT",
            "mock_answer": answer, "outcome": "MISSING" if answer is None else SCORE_LABELS[answer]}


def comparison_details(result):
    metadata = asdict(result)
    # The visibility receipt binds rendered text separately.
    for ranked in metadata["ranked"]:
        del ranked["text"]
    return metadata
