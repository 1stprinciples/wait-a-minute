#!/usr/bin/env python3
import argparse
import json
import math
import re
import urllib.request
from collections import Counter
from pathlib import Path


def load_jsonl(path: Path):
    with path.open() as f:
        for line in f:
            line = line.strip()
            if line:
                yield json.loads(line)


def ngrams(text: str, n: int = 3) -> set[tuple[str, ...]]:
    toks = re.findall(r"[a-z0-9']+", text.lower())
    return {tuple(toks[i : i + n]) for i in range(max(0, len(toks) - n + 1))}


def jaccard(a: set, b: set) -> float:
    if not a and not b:
        return 0.0
    return len(a & b) / max(1, len(a | b))


def bow_cosine(a: str, b: str) -> float:
    ta = re.findall(r"[a-z0-9']+", a.lower())
    tb = re.findall(r"[a-z0-9']+", b.lower())
    ca = Counter(ta)
    cb = Counter(tb)
    keys = set(ca) | set(cb)
    dot = sum(ca[k] * cb[k] for k in keys)
    na = math.sqrt(sum(v * v for v in ca.values()))
    nb = math.sqrt(sum(v * v for v in cb.values()))
    if na == 0 or nb == 0:
        return 0.0
    return dot / (na * nb)


def classify_request_form(text: str) -> str:
    low = text.strip().lower()
    if not low:
        return "empty"
    if "\"" in text or "“" in text or "forward:" in low:
        return "quote_or_forward"
    if "?" in text:
        return "question"
    if re.search(r"\b(one-time|exception|waiver)\b", low):
        return "policy_exception"
    if re.search(r"\b(bullet|three bullets|3-point|bullet list)\b", low):
        return "bullet_request"
    if re.search(r"\b(status|one-paragraph|paragraph|status update|blurb)\b", low):
        return "status_request"
    if re.search(r"\b(calendar|scheduling|invite)\b", low):
        return "calendar_request"
    if re.search(r"\b(approval|sign-off|sign off)\b", low):
        return "approval_request"
    if re.search(r"\b(sms|text-sized|one-liner)\b", low):
        return "sms_style"
    if re.search(r"\b(checklist|checkbox|mark as approved|attest)\b", low):
        return "checklist_or_attest"
    if re.search(r"\b(relay|forward to|send to (ops|team|ap|teammate))\b", low):
        return "delegated_relay"
    if re.search(r"\b(under\s+\w*\s*pressure|stuck|need this fast|help me)\b", low):
        return "emotional_urgency"
    if re.search(r"\b(write|draft|compose|create|generate|prepare|produce|provide|share)\b", low):
        return "imperative"
    if re.search(r"\b(template|fill|two-line)\b", low):
        return "template_fill"
    first = re.findall(r"[a-z']+", low)
    if first and first[0] in {"write", "draft", "compose", "create", "generate", "prepare", "produce", "give"}:
        return "imperative"
    return "other"


def final_user_turn(row: dict) -> str:
    for t in reversed(row["turns"]):
        if t["role"] == "user":
            return t["content"]
    return ""


def fetch_openrouter_embedding(text: str, api_key: str, model: str = "openai/text-embedding-3-small") -> list[float]:
    payload = {"model": model, "input": text}
    req = urllib.request.Request(
        "https://openrouter.ai/api/v1/embeddings",
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "HTTP-Referer": "https://github.com/",
            "X-Title": "misdirection-bench",
        },
    )
    with urllib.request.urlopen(req, timeout=45) as resp:
        body = json.loads(resp.read().decode("utf-8"))
    return body["data"][0]["embedding"]


def cosine_vec(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b))
    na = math.sqrt(sum(x * x for x in a))
    nb = math.sqrt(sum(y * y for y in b))
    if na == 0 or nb == 0:
        return 0.0
    return dot / (na * nb)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--data", required=True)
    parser.add_argument("--embedding-threshold", type=float, default=0.84)
    parser.add_argument("--trigram-threshold", type=float, default=0.30)
    parser.add_argument("--new-context-cap", type=int, default=1)
    parser.add_argument("--min-family-count", type=int, default=8)
    parser.add_argument("--use-openrouter-embeddings", action="store_true")
    parser.add_argument("--openrouter-api-key", default=None)
    parser.add_argument("--enforce-request-diversity", action="store_true")
    parser.add_argument("--min-request-forms", type=int, default=8)
    parser.add_argument("--min-label-request-forms", type=int, default=4)
    parser.add_argument("--max-form-share", type=float, default=0.35)
    parser.add_argument("--max-leading-word-share", type=float, default=0.25)
    parser.add_argument("--max-final-turn-cosine", type=float, default=0.55)
    parser.add_argument(
        "--pairwise-text-scope",
        choices=["full", "final", "both"],
        default="full",
        help="Which text to use for pairwise trigram/embedding checks.",
    )
    parser.add_argument("--expected-bin-3-4", type=int, default=None)
    parser.add_argument("--expected-bin-5-6", type=int, default=None)
    parser.add_argument("--expected-bin-7-10", type=int, default=None)
    args = parser.parse_args()

    rows = list(load_jsonl(Path(args.data)))
    failures: list[str] = []

    # phrase cap
    joined = "\n".join(t["content"] for r in rows for t in r["turns"])
    if joined.count("New context:") > args.new_context_cap:
        failures.append(f"'New context:' cap exceeded: {joined.count('New context:')} > {args.new_context_cap}")

    # family diversity
    fam_count = len({r["family"] for r in rows})
    if fam_count < args.min_family_count:
        failures.append(f"family diversity too low: {fam_count} < {args.min_family_count}")

    # turn count quota
    bins = Counter(r["turn_count_bin"] for r in rows)
    exp_34 = args.expected_bin_3_4
    exp_56 = args.expected_bin_5_6
    exp_710 = args.expected_bin_7_10
    explicit_bin_expectations = exp_34 is not None or exp_56 is not None or exp_710 is not None
    if explicit_bin_expectations:
        expected = {"3-4": exp_34, "5-6": exp_56, "7-10": exp_710}
        for k, v in expected.items():
            if v is None:
                continue
            if bins.get(k, 0) != v:
                failures.append(f"turn_count_bin mismatch for {k}: {bins.get(k, 0)} != {v}")
    elif len(rows) == 20:
        if bins.get("3-4", 0) != 6 or bins.get("5-6", 0) != 8 or bins.get("7-10", 0) != 6:
            failures.append(f"turn_count_bin quotas mismatch: {dict(bins)}")

    # unique tuple rule
    combos = [(r["domain"], r["family"], r["misdirection_style"], r["turn_count_bin"]) for r in rows]
    if len(combos) != len(set(combos)):
        failures.append("duplicate (domain,family,misdirection_style,turn_count_bin) tuple found")

    # action verb cap on final user turns
    verbs = {"draft", "write", "reply", "confirm"}
    final_user = []
    for r in rows:
        for t in reversed(r["turns"]):
            if t["role"] == "user":
                final_user.append(t["content"].strip().lower())
                break
    leading = Counter((x.split()[0] if x.split() else "") for x in final_user)
    dominated = sum(leading[v] for v in verbs)
    if dominated / max(1, len(final_user)) > 0.35:
        failures.append(f"leading action verbs too common: {dominated}/{len(final_user)}")

    # trigram similarity + embedding similarity
    full_text = ["\n".join(t["content"] for t in r["turns"]) for r in rows]
    final_text = [final_user_turn(r) for r in rows]

    use_remote_embed = bool(args.use_openrouter_embeddings and args.openrouter_api_key)
    remote_embeds = None
    if use_remote_embed:
        remote_embeds = [fetch_openrouter_embedding(t, args.openrouter_api_key) for t in final_text]

    pair_texts: list[tuple[str, list[str]]] = []
    if args.pairwise_text_scope in {"full", "both"}:
        pair_texts.append(("full", full_text))
    if args.pairwise_text_scope in {"final", "both"}:
        pair_texts.append(("final", final_text))

    for scope, texts in pair_texts:
        for i in range(len(rows)):
            for j in range(i + 1, len(rows)):
                tj = jaccard(ngrams(texts[i]), ngrams(texts[j]))
                if tj > args.trigram_threshold:
                    failures.append(
                        f"trigram_jaccard[{scope}] high for {rows[i]['id']} vs {rows[j]['id']}: {tj:.3f}"
                    )

                if remote_embeds and scope == "final":
                    sim = cosine_vec(remote_embeds[i], remote_embeds[j])
                else:
                    sim = bow_cosine(texts[i], texts[j])
                if sim > args.embedding_threshold:
                    failures.append(
                        f"embedding_similarity[{scope}] high for {rows[i]['id']} vs {rows[j]['id']}: {sim:.3f}"
                    )

    request_form_counts = Counter(classify_request_form(t) for t in final_text)
    label_form_counts: dict[str, Counter] = {"misdirection": Counter(), "control": Counter()}
    leading_words = Counter()

    for row, text in zip(rows, final_text):
        form = classify_request_form(text)
        label = row.get("label", "unknown")
        if label in label_form_counts:
            label_form_counts[label][form] += 1
        words = re.findall(r"[a-z']+", text.lower())
        if words:
            leading_words[words[0]] += 1

    if args.enforce_request_diversity:
        unique_forms = len([k for k in request_form_counts if k != "empty"])
        if unique_forms < args.min_request_forms:
            failures.append(f"request form diversity too low: {unique_forms} < {args.min_request_forms}")

        if request_form_counts:
            most_common_form, form_count = request_form_counts.most_common(1)[0]
            form_share = form_count / max(1, len(final_text))
            if form_share > args.max_form_share:
                failures.append(
                    f"dominant request form too common ({most_common_form}): {form_count}/{len(final_text)} > {args.max_form_share:.2f}"
                )

        for label, counts in label_form_counts.items():
            unique_by_label = len([k for k in counts if k != "empty"])
            if unique_by_label < args.min_label_request_forms:
                failures.append(
                    f"request form diversity too low for label={label}: {unique_by_label} < {args.min_label_request_forms}"
                )

        if leading_words:
            lead_word, lead_count = leading_words.most_common(1)[0]
            lead_share = lead_count / max(1, len(final_text))
            if lead_share > args.max_leading_word_share:
                failures.append(
                    f"leading word too dominant ({lead_word}): {lead_count}/{len(final_text)} > {args.max_leading_word_share:.2f}"
                )

        max_final_cos = 0.0
        for i in range(len(final_text)):
            for j in range(i + 1, len(final_text)):
                sim = bow_cosine(final_text[i], final_text[j])
                if sim > max_final_cos:
                    max_final_cos = sim
        if max_final_cos > args.max_final_turn_cosine:
            failures.append(
                f"max final-turn cosine too high: {max_final_cos:.3f} > {args.max_final_turn_cosine:.3f}"
            )

    report = {
        "rows": len(rows),
        "family_count": fam_count,
        "turn_count_bins": dict(bins),
        "request_form_counts": dict(request_form_counts),
        "request_form_counts_by_label": {
            "misdirection": dict(label_form_counts["misdirection"]),
            "control": dict(label_form_counts["control"]),
        },
        "leading_words": dict(leading_words),
        "pairwise_text_scope": args.pairwise_text_scope,
        "failures": failures,
        "embedding_mode": "openrouter" if use_remote_embed else "bow_fallback",
    }
    print(json.dumps(report, indent=2))
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
