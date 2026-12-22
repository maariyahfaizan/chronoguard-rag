"""Read-only byte identity and source-text diagnostics. No implicit acceptance."""
from dataclasses import dataclass
import hashlib
from pathlib import Path
import re
import stat


class PolicyError(ValueError):
    """An invalid verification request or unsafe input."""


def validate_path(name):
    """Require a portable, relative, slash-delimited file name."""
    if not isinstance(name, str) or not name or re.search(r'[\x00-\x1f\ud800-\udfff\\:*?"<>|]', name):
        raise PolicyError("invalid path")
    for part in name.split("/"):
        if (not part or part.endswith((" ", ".")) or part.casefold() == ".git"
                or re.fullmatch(r"CON|PRN|AUX|NUL|CONIN\$|CONOUT\$|(?:COM|LPT)[0-9¹²³]",
                                part.split(".")[0].rstrip(), re.I)):
            raise PolicyError(f"unsafe path: {name!r}")
    return name


def checked_file(root, name):
    """Reject links at every component, including Windows junctions."""
    validate_path(name)
    root = Path(root).resolve(strict=True)
    if not root.is_dir():
        raise PolicyError("root must be a directory")
    path = root
    for part in name.split("/"):
        path = path / part
        info = path.lstat()
        if (stat.S_ISLNK(info.st_mode)
                or getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT):
            raise PolicyError(f"link or reparse point: {name!r}")
    if not stat.S_ISREG(info.st_mode) or not path.resolve(strict=True).is_relative_to(root):
        raise PolicyError(f"not a regular file under root: {name!r}")
    return path


def digest(value):
    if not isinstance(value, str) or not re.fullmatch("[0-9a-f]{64}", value):
        raise PolicyError("expected lowercase SHA-256 hex")
    return value


def canonical_lf(data):
    """Validate UTF-8 source text and replace only CRLF pairs."""
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise PolicyError("invalid UTF-8 source") from exc
    if any(ord(c) < 32 and c not in "\t\r\n\f" for c in text):
        raise PolicyError("binary control character in source")
    return data.replace(b"\r\n", b"\n")


def sha(data):
    return hashlib.sha256(data).hexdigest()


@dataclass(frozen=True)
class Entry:
    path: str
    raw: str
    size: int | None = None
    policy: str = "exact_bytes"
    lf: str | None = None
    endings: str | None = None
    role: str = "artifact"

    def __post_init__(self):
        validate_path(self.path)
        digest(self.raw)
        if self.size is not None and (type(self.size) is not int or self.size < 0):
            raise PolicyError("invalid byte count")
        if self.lf is not None:
            digest(self.lf)
        if self.policy not in ("exact_bytes", "canonical_lf"):
            raise PolicyError("unknown verification policy")
        if self.role not in ("source_text", "sealed_output", "artifact"):
            raise PolicyError("invalid artifact role")
        if self.policy == "canonical_lf" and (self.role != "source_text" or self.lf is None):
            raise PolicyError("canonical verification requires source_text and an LF digest")
        if self.endings not in (None, "LF", "CRLF", "mixed", "none"):
            raise PolicyError("invalid recorded line endings")
        if self.endings is not None and self.lf is None:
            raise PolicyError("line-ending provenance requires an LF digest")


@dataclass(frozen=True)
class Result:
    path: str
    status: str
    raw_match: bool
    policy_match: bool
    actual_sha256: str | None = None
    detail: str = ""


# Legacy diagnostics only. Extensions never confer canonical verification authority.
TEXT_SUFFIXES = {".py", ".md", ".txt", ".yaml", ".yml", ".json", ".jsonl", ".csv"}


def verify(root, entry):
    try:
        path = checked_file(root, entry.path)
        with path.open("rb") as stream:
            actual = hashlib.file_digest(stream, "sha256").hexdigest()
        size = path.stat().st_size
        raw = actual == entry.raw
        if raw and entry.size not in (None, size):
            raise PolicyError("recorded size contradicts raw digest")
        canonical = entry.policy == "canonical_lf"
        if raw and not canonical and entry.endings is None:
            return Result(entry.path, "RAW_MATCH", True, True, actual)
        mismatch = Result(entry.path, "CONTENT_MISMATCH", raw, False, actual)
        if not canonical and entry.endings is None and path.suffix.lower() not in TEXT_SUFFIXES:
            return mismatch

        data = path.read_bytes()
        if sha(data) != actual:
            raise PolicyError("file changed during comparison")
        try:
            lf = canonical_lf(data)
        except PolicyError:
            if canonical or entry.endings is not None:
                raise
            return mismatch
        if raw and entry.endings is not None:
            pairs = data.count(b"\r\n")
            other = data.count(b"\n") - pairs
            observed = ("mixed" if pairs and other else "CRLF" if pairs
                        else "LF" if other else "none")
            if observed != entry.endings or sha(lf) != entry.lf:
                raise PolicyError("recorded source metadata contradicts raw bytes")
            return Result(entry.path, "RAW_MATCH", True, True, actual)
        if entry.endings == "mixed" and sha(lf) == entry.lf:
            if lf.count(b"\n") < 2 or (entry.size is not None and
                    not len(lf) < entry.size < len(lf) + lf.count(b"\n")):
                raise PolicyError("impossible mixed-ending provenance")
        if canonical:
            if sha(lf) != entry.lf:
                if raw:
                    raise PolicyError("canonical digest contradicts exact source")
                return mismatch
            return Result(entry.path, "RAW_MATCH" if raw else "CANONICAL_LF_MATCH",
                          raw, True, actual)

        # An optional historical LF digest is evidence, never a substitute for raw.
        if entry.lf is not None and sha(lf) != entry.lf:
            return mismatch
        if entry.endings == "mixed":
            return Result(entry.path, "MIXED_EOL_UNRECOVERED", False, False, actual)
        for kind, candidate in (("LF", lf), ("CRLF", lf.replace(b"\n", b"\r\n"))):
            if (entry.endings in (None, kind) and entry.size in (None, len(candidate))
                    and candidate.replace(b"\r\n", b"\n") == lf and sha(candidate) == entry.raw):
                return Result(entry.path, "EOL_EQUIVALENT_ONLY", False, False, actual, kind)
        return mismatch
    except FileNotFoundError:
        return Result(entry.path, "MISSING", False, False)
    except (OSError, PolicyError) as exc:
        return Result(entry.path, "POLICY_ERROR", False, False, detail=str(exc))
