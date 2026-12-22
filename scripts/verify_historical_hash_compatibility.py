"""Compare manifest entries without invoking historical validators or builders."""
import argparse
from collections import Counter
from dataclasses import asdict
import json
from pathlib import Path
import sys

if __name__ == "__main__":
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.eval.artifact_hash_policy import Entry, PolicyError, checked_file, verify


P0_INPUTS = {
    "chronoguard-evidence-admissibility/p0-b1-v1",
    "chronoguard-review-authority/p0-b2-v1",
    "chronoguard-sampling-preparation/p0-c1-v1",
}


def require(condition, message="invalid manifest structure"):
    if not condition:
        raise PolicyError(message)


def unique_object(pairs):
    obj = {}
    for key, value in pairs:
        require(key not in obj, "duplicate JSON key")
        obj[key] = value
    return obj


def invalid_constant(value):
    raise PolicyError("invalid JSON constant: " + value)


def versioned(row):
    common = {"path", "artifact_role", "verification_policy", "raw_sha256", "raw_size_bytes"}
    require(isinstance(row, dict) and common <= row.keys())
    policy = row["verification_policy"]
    role = row["artifact_role"]
    require(type(row["raw_size_bytes"]) is int)
    if policy == "canonical_lf":
        require(set(row) == common | {"canonical_lf_sha256", "canonicalization",
                                       "encoding", "line_endings"})
        require(row["encoding"] == "utf-8" and row["canonicalization"] == "crlf_to_lf_only")
    else:
        require(policy == "exact_bytes", "unsupported verification policy")
        require(set(row) in (common, common | {"line_endings", "canonical_lf_sha256"}))
    if "line_endings" in row:
        require(isinstance(row["line_endings"], str) and isinstance(row["canonical_lf_sha256"], str))
    return Entry(row["path"], row["raw_sha256"], row["raw_size_bytes"], policy,
                 row.get("canonical_lf_sha256"), row.get("line_endings"), role)


def parse_manifest(data, repository_inputs=False):
    """Select a known schema, never infer a canonical policy from a file name."""
    doc = json.loads(data.decode("utf-8"), object_pairs_hook=unique_object,
                     parse_constant=invalid_constant)
    require(isinstance(doc, dict) and doc)
    if repository_inputs or "files" in doc:
        require(not {"verification_policy", "canonicalization", "artifact_role",
                     "canonical_lf_sha256", "raw_sha256", "source_hashes"} & doc.keys(),
                "unexpected top-level policy or competing inventory")
    skipped = 0
    rows = []
    if repository_inputs:
        require(doc.get("schema_version") in P0_INPUTS and isinstance(doc.get("inputs"), dict))
        for row in doc["inputs"].values():
            require(isinstance(row, dict) and set(row) == {"root", "path", "bytes", "sha256"})
            require(row["root"] in ("repository", "recovered") and type(row["bytes"]) is int)
            entry = Entry(row["path"], row["sha256"], row["bytes"])
            if row["root"] == "repository":
                rows.append(entry)
            else:
                skipped += 1
    elif "schema_version" in doc:
        require(type(doc["schema_version"]) is int and doc["schema_version"] == 2)
        if "files" in doc:
            require(set(doc) == {"schema_version", "files"} and isinstance(doc["files"], list))
            rows = [versioned(row) for row in doc["files"]]
        else:
            rows = [versioned({k: v for k, v in doc.items() if k != "schema_version"})]
    elif "files" in doc:
        require(isinstance(doc["files"], list))
        candidate = doc.get("schema") == "chronoguard.p0_a9.review_candidate.v1"
        if not candidate:
            require("schema" not in doc and type(doc.get("file_count")) is int
                    and doc["file_count"] == len(doc["files"]))
        for row in doc["files"]:
            fields = ({"path", "sha256", "lf_sha256", "bytes", "git_state", "role"}
                      if candidate else {"path", "sha256", "size_bytes"})
            require(isinstance(row, dict) and set(row) == fields)
            size = row["bytes" if candidate else "size_bytes"]
            require(type(size) is int and (not candidate or isinstance(row["lf_sha256"], str)))
            rows.append(Entry(row["path"], row["sha256"], size, lf=row.get("lf_sha256")))
    else:
        if "source_hashes" in doc:
            require(set(doc) == {"source_hashes", "bootstrap_draws", "seed"})
            doc = doc["source_hashes"]
        require(isinstance(doc, dict))
        rows = [Entry(path, value) for path, value in doc.items()]

    require(rows, "empty inventory")
    seen = {}
    for entry in rows:
        key = entry.path.casefold()
        if key in seen:
            # P0 can cite the same binding through multiple earlier audit layers.
            require(repository_inputs and seen[key] == entry, "duplicate or conflicting path")
        seen[key] = entry
    return list(seen.values()), skipped


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path.cwd())
    parser.add_argument("--repository-inputs", action="store_true",
                        help="only repository bindings of P0 B1/B2/C1, exclude external roots")
    parser.add_argument("manifest", nargs="+", help="slash-separated paths relative to root")
    args = parser.parse_args(argv)
    code = 0
    for name in args.manifest:
        try:
            source = checked_file(args.root, name)
            entries, skipped = parse_manifest(source.read_bytes(), args.repository_inputs)
            results = [verify(args.root, entry) for entry in entries]
            strict = all(r.raw_match for r in results)
            policy = all(r.policy_match for r in results)
            counts = Counter(r.status for r in results)
            report = dict(manifest=name, scope="repository_inputs" if args.repository_inputs else "all",
                          excluded_external_references=skipped, entries=len(entries),
                          strict_pass=strict, policy_pass=policy, diagnostics=dict(counts),
                          results=[asdict(r) for r in results])
            if counts["POLICY_ERROR"]:
                code = 2
            elif not strict or not policy:
                code = max(code, 1)
        except (ValueError, OSError, TypeError, RecursionError) as exc:
            report = dict(manifest=name, strict_pass=False, policy_pass=False,
                          diagnostics={"POLICY_ERROR": 1}, error=str(exc))
            code = 2
        print(json.dumps(report, sort_keys=True))
    return code


if __name__ == "__main__":
    raise SystemExit(main())
