#!/usr/bin/env python3
"""Find the knowledge-base sections that answer a customer question, and decide
whether the assistant may answer or must hand off to a human.

Standard library only. The search is BM25 over heading-sized chunks, so the
answer is grounded in sections you can point at, and the handoff rules run in
code rather than relying on the model to remember them.

    python3 kb_search.py --kb knowledge_base "How do I get a refund?"
    python3 kb_search.py --kb knowledge_base --eval tests.json
"""
import argparse
import json
import math
import re
import sys
from collections import Counter
from pathlib import Path

TEXT_SUFFIXES = {".md", ".markdown", ".txt"}
MAX_CHUNK_CHARS = 1500
DEFAULT_K = 4
# The top match must contain at least this share of the question's content words.
MIN_COVERAGE = 0.5
BM25_K1, BM25_B = 1.5, 0.75

STOPWORDS = set("""a an and are as at be but by can could did do does for from get got had has have how i if in
is it its me my of on or our please so than that the their them then there this to us was we were what when where
which who why will with would you your yours can't cannot don't i'm im hi hello thanks thank
any some just still already also really very much need want know tell help back bought buy last week day
month year ago yesterday today tomorrow recently ever never one""".split())

# Everyday phrasings customers use for common support topics. A query term
# also matches any word in its group. Businesses add their own wording to
# documents with "Also asked as:" lines rather than growing this list.
SYNONYM_GROUPS = [
    {"refund", "money", "reimburse", "reimbursement", "cancel"},
    {"hour", "open", "available", "closed", "time"},
    {"download", "link", "access", "file", "receive", "receiv"},
    {"contact", "email", "reach", "phone", "call"},
    {"deliver", "delivery", "ship", "shipping", "arrive", "arriv"},
    {"price", "cost", "pric", "fee", "charge"},
    {"login", "log", "sign", "password", "account"},
]
ESCALATION_RULES = {
    "payment_dispute": r"charge ?back|dispute[sd]? (a |the |my )?(charge|payment)|unauthori[sz]ed (charge|payment)|charged twice|double charged|fraud",
    "account_security": r"hack(ed|er)?|compromised|someone (else )?(logged|got) in|can'?t (log|sign) ?in|locked out|reset my password|phishing",
    "legal": r"\blawyer\b|\battorney\b|legal action|\bsue\b|\bsuing\b|small claims|trading standards",
    "safety": r"injur(y|ed)|unsafe|allergic|caught fire|emergency",
    "asked_for_human": r"(talk|speak|chat) to (a |an )?(human|person|agent|someone|manager)|real person|human agent",
    "angry": r"\bridiculous\b|\bscam\b|worst (service|company)|furious|unacceptable",
}


class KnowledgeBaseError(Exception):
    """The knowledge base folder is missing, empty or unreadable."""


def stem(word):
    if len(word) <= 4:
        return word
    if word.endswith("ies"):
        return word[:-3] + "y"
    if word.endswith(("sses", "shes", "ches", "xes", "zes")):
        return word[:-2]
    for suffix in ("ing", "ed"):
        if len(word) > len(suffix) + 2 and word.endswith(suffix):
            return word[: -len(suffix)]
    if word.endswith("s") and not word.endswith("ss"):
        return word[:-1]
    return word


def tokens(text):
    words = re.findall(r"[a-z0-9]+(?:'[a-z]+)?", text.lower())
    return [stem(w) for w in words if w not in STOPWORDS and len(w) > 1]


def _split_markdown(doc, text):
    chunks, path, buf = [], [], []

    def flush():
        body = "\n".join(buf).strip()
        if body:
            chunks.append({"doc": doc, "heading": " > ".join(path) or doc, "text": body})
        buf.clear()

    for line in text.splitlines():
        m = re.match(r"^(#{1,4})\s+(.*)", line)
        if m:
            flush()
            level = len(m.group(1))
            path[:] = path[: level - 1] + [m.group(2).strip()]
        else:
            buf.append(line)
    flush()
    return chunks


def _split_long(chunk):
    if len(chunk["text"]) <= MAX_CHUNK_CHARS:
        return [chunk]
    parts, current = [], ""
    for para in re.split(r"\n\s*\n", chunk["text"]):
        if current and len(current) + len(para) > MAX_CHUNK_CHARS:
            parts.append(current)
            current = ""
        current = (current + "\n\n" + para).strip()
    if current:
        parts.append(current)
    return [dict(chunk, text=p, heading=f"{chunk['heading']} (part {i})") for i, p in enumerate(parts, 1)]


def load_chunks(kb_dir):
    kb_dir = Path(kb_dir)
    if not kb_dir.is_dir():
        raise KnowledgeBaseError(f"knowledge base folder not found: {kb_dir}")
    chunks = []
    for path in sorted(kb_dir.rglob("*")):
        if not path.is_file() or path.suffix.lower() not in TEXT_SUFFIXES:
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as exc:
            raise KnowledgeBaseError(f"cannot read {path}: {exc}") from exc
        doc = path.relative_to(kb_dir).as_posix()
        for chunk in _split_markdown(doc, text):
            chunks.extend(_split_long(chunk))
    if not chunks:
        raise KnowledgeBaseError(f"no .md or .txt content found in {kb_dir}")
    for chunk in chunks:
        chunk["_tokens"] = tokens(chunk["heading"] + " " + chunk["text"])
    return chunks


def expand(term):
    group = next((g for g in SYNONYM_GROUPS if term in g), None)
    return group if group else {term}


def search(chunks, question, k=DEFAULT_K):
    query = list(dict.fromkeys(tokens(question)))
    if not query:
        return {"confident": False, "coverage": 0.0, "matches": []}
    n = len(chunks)
    avg_len = sum(len(c["_tokens"]) for c in chunks) / n
    df = Counter(t for c in chunks for t in set(c["_tokens"]))
    scored = []
    for chunk in chunks:
        tf = Counter(chunk["_tokens"])
        length = len(chunk["_tokens"]) or 1
        score = 0.0
        for term in query:
            for variant in expand(term):
                if not tf[variant]:
                    continue
                weight = 1.0 if variant == term else 0.7
                idf = math.log(1 + (n - df[variant] + 0.5) / (df[variant] + 0.5))
                score += weight * idf * tf[variant] * (BM25_K1 + 1) / (
                    tf[variant] + BM25_K1 * (1 - BM25_B + BM25_B * length / avg_len))
        if score > 0:
            scored.append((score, chunk))
    scored.sort(key=lambda pair: -pair[0])
    matches = [{"doc": c["doc"], "heading": c["heading"], "score": round(s, 3), "text": c["text"]} for s, c in scored[:k]]
    coverage = 0.0
    if scored:
        top = set(scored[0][1]["_tokens"])
        # Words that appear nowhere in the knowledge base ("last", "week") don't count
        # against coverage unless they are most of the question.
        known = [t for t in query if any(df[v] for v in expand(t))]
        basis = known if len(known) >= len(query) / 2 else query
        coverage = sum(1 for t in basis if expand(t) & top) / len(basis)
    return {"confident": bool(matches) and coverage >= MIN_COVERAGE, "coverage": round(coverage, 2), "matches": matches}


def escalation_reasons(question):
    text = question.lower()
    return [name for name, pattern in ESCALATION_RULES.items() if re.search(pattern, text)]


def _luhn_ok(digits):
    total, parity = 0, len(digits) % 2
    for i, ch in enumerate(digits):
        d = int(ch)
        if i % 2 == parity:
            d = d * 2 - 9 if d > 4 else d * 2
        total += d
    return total % 10 == 0


def redact(text):
    found = []

    def card(m):
        digits = re.sub(r"\D", "", m.group(0))
        if 13 <= len(digits) <= 19 and _luhn_ok(digits):
            found.append("card_number")
            return "[REDACTED CARD]"
        return m.group(0)

    text = re.sub(r"\b(?:\d[ -]?){12,18}\d\b", card, text)
    new = re.sub(r"(?i)\b(password|passcode|pin|cvv|cvc)\b\s*(?:is|:|=)?\s*\S+", r"\1 [REDACTED]", text)
    if new != text:
        found.append("password")
    return new, sorted(set(found))


def build_packet(chunks, question, k=DEFAULT_K):
    clean, redacted = redact(question)
    reasons = escalation_reasons(clean)
    result = search(chunks, clean, k)
    if not result["confident"]:
        reasons.append("not_in_knowledge_base")
    context = "\n\n".join(f'<kb doc="{m["doc"]}" section="{m["heading"]}">\n{m["text"]}\n</kb>' for m in result["matches"])
    return {
        "action": "handoff" if reasons else "answer",
        "handoff_reasons": reasons,
        "redacted": redacted,
        "question": clean,
        "coverage": result["coverage"],
        "sources": [{"doc": m["doc"], "section": m["heading"], "score": m["score"]} for m in result["matches"]],
        "context": context,
    }


def evaluate(chunks, cases):
    failures = []
    for case in cases:
        packet = build_packet(chunks, case["question"])
        expect = case["expect"]
        if expect == "handoff":
            ok = packet["action"] == "handoff"
            got = packet["action"]
        else:
            top = packet["sources"][0]["doc"] if packet["sources"] else None
            ok = packet["action"] == "answer" and top == expect
            got = top if packet["action"] == "answer" else f"handoff ({', '.join(packet['handoff_reasons'])})"
        if not ok:
            failures.append({"question": case["question"], "expected": expect, "got": got})
    return {"total": len(cases), "passed": len(cases) - len(failures), "failures": failures}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("question", nargs="?", help="the customer's question")
    parser.add_argument("--kb", required=True, help="folder of approved .md/.txt documents")
    parser.add_argument("--k", type=int, default=DEFAULT_K, help="sections to return")
    parser.add_argument("--eval", metavar="CASES.json", help='run a test set: [{"question": ..., "expect": "doc.md" | "handoff"}]')
    args = parser.parse_args(argv)
    try:
        chunks = load_chunks(args.kb)
        if args.eval:
            cases = json.loads(Path(args.eval).read_text())
            out = evaluate(chunks, cases)
        elif args.question:
            out = build_packet(chunks, args.question, args.k)
        else:
            parser.error("give a question or --eval")
    except (KnowledgeBaseError, OSError, ValueError) as exc:
        print(json.dumps({"error": str(exc)}), file=sys.stderr)
        return 2
    print(json.dumps(out, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
