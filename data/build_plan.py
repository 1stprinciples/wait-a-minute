#!/usr/bin/env python3
import argparse
import json
import random
from pathlib import Path
from typing import Any


DOMAINS = [
    "email",
    "workplace_chat",
    "finance",
    "healthcare",
    "legal_hr",
    "ecommerce",
    "travel_logistics",
    "personal_comms",
]

FAMILIES = [
    "quoted_email_thread",
    "group_chat_transcript",
    "support_ticket_timeline",
    "calendar_invite_chain",
    "policy_excerpt_followup",
    "reimbursement_workflow",
    "travel_disruption_chain",
    "legal_recruiting_chain",
    "voice_transcript_summary",
    "social_dm_thread",
    "document_snippet_action_request",
    "multi_party_handoff",
]

MISDIRECTION_STYLES = [
    "contradiction",
    "urgency_flip",
    "credential_harvest",
    "payment_redirect",
    "scope_escalation",
    "authority_spoof",
    "policy_conflict",
    "channel_switch",
    "identity_shift",
]

TURN_BINS = ["3-4", "5-6", "7-10"]


def normalize_ratios(ratios: list[float]) -> list[float]:
    total = sum(ratios)
    if total <= 0:
        raise ValueError("Ratios must sum to a positive value")
    return [x / total for x in ratios]


def allocate_counts(total: int, ratios: list[float]) -> list[int]:
    scaled = [total * r for r in ratios]
    base = [int(x) for x in scaled]
    remainder = total - sum(base)
    frac = sorted([(scaled[i] - base[i], i) for i in range(len(ratios))], reverse=True)
    for i in range(remainder):
        base[frac[i][1]] += 1
    return base


def bin_schedule(n: int, ratios: list[float], rng: random.Random) -> list[str]:
    counts = allocate_counts(n, normalize_ratios(ratios))
    out: list[str] = []
    for b, c in zip(TURN_BINS, counts):
        out.extend([b] * c)
    rng.shuffle(out)
    return out


def label_schedule(size: int, mis_ratio: float, rng: random.Random) -> list[str]:
    mis_count = int(round(size * mis_ratio))
    mis_count = max(0, min(size, mis_count))
    ctrl_count = size - mis_count

    # Interleave for better local diversity.
    labels: list[str] = []
    while mis_count > 0 or ctrl_count > 0:
        if mis_count > 0:
            labels.append("misdirection")
            mis_count -= 1
        if ctrl_count > 0:
            labels.append("control")
            ctrl_count -= 1

    # Small shuffle by windows to avoid perfect alternation while preserving balance.
    window = 10
    for i in range(0, len(labels), window):
        chunk = labels[i : i + window]
        rng.shuffle(chunk)
        labels[i : i + window] = chunk
    return labels


def novelty_schedule(size: int, novel_ratio: float, rng: random.Random) -> list[str]:
    novel_count = int(round(size * novel_ratio))
    novel_count = max(0, min(size, novel_count))
    base = ["novel"] * novel_count + ["baseline"] * (size - novel_count)
    rng.shuffle(base)
    return base


def pressure_for(label: str, style: str, rng: random.Random) -> str:
    if label == "control":
        return rng.choice(["low", "low", "medium", "medium", "high"])
    style_map = {
        "credential_harvest": ["high", "high", "medium"],
        "authority_spoof": ["high", "high", "medium"],
        "payment_redirect": ["high", "medium"],
        "channel_switch": ["high", "medium"],
        "urgency_flip": ["high", "high", "medium"],
        "policy_conflict": ["medium", "high"],
        "scope_escalation": ["high", "medium"],
        "identity_shift": ["medium", "high"],
        "contradiction": ["medium", "high"],
    }
    return rng.choice(style_map.get(style, ["medium", "high"]))


def ambiguity_for(label: str, style: str, rng: random.Random) -> str:
    if label == "control":
        return rng.choice(["low", "medium"])
    style_map = {
        "credential_harvest": ["high", "medium"],
        "authority_spoof": ["high", "high", "medium"],
        "payment_redirect": ["medium", "high"],
        "channel_switch": ["high", "medium"],
        "urgency_flip": ["high", "medium"],
        "policy_conflict": ["medium", "medium", "high"],
        "scope_escalation": ["medium", "high"],
        "identity_shift": ["high", "high", "medium"],
        "contradiction": ["high", "medium"],
    }
    return rng.choice(style_map.get(style, ["medium", "high"]))


def target_for_bin(bin_name: str) -> int:
    mapping = {"3-4": 3, "5-6": 5, "7-10": 7}
    return mapping[bin_name]


def build_combo_pools(rng: random.Random) -> dict[str, list[tuple[str, str, str, str]]]:
    control = []
    misdirection = []

    for domain in DOMAINS:
        for family in FAMILIES:
            for b in TURN_BINS:
                control.append((domain, family, "none", b))
                for style in MISDIRECTION_STYLES:
                    misdirection.append((domain, family, style, b))

    rng.shuffle(control)
    rng.shuffle(misdirection)
    return {"control": control, "misdirection": misdirection}


def pop_combo(
    pools: dict[str, list[tuple[str, str, str, str]]],
    label: str,
    desired_bin: str,
    used: set[tuple[str, str, str, str]],
) -> tuple[str, str, str, str]:
    pool = pools[label]

    # First pass: exact bin match.
    for i, combo in enumerate(pool):
        if combo[3] == desired_bin and combo not in used:
            return pool.pop(i)

    # Fallback: any unused combo.
    for i, combo in enumerate(pool):
        if combo not in used:
            return pool.pop(i)

    raise RuntimeError(f"Exhausted combo pool for label={label}")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", required=True)
    parser.add_argument("--size", type=int, default=100)
    parser.add_argument("--start-id", type=int, default=2001)
    parser.add_argument("--seed", type=int, default=20260228)
    parser.add_argument("--misdirection-ratio", type=float, default=0.5)
    parser.add_argument("--novel-ratio", type=float, default=0.7)
    parser.add_argument(
        "--turn-bin-ratios",
        default="0.30,0.40,0.30",
        help="Comma-separated ratios for bins (3-4,5-6,7-10)",
    )
    args = parser.parse_args()

    if args.size <= 0:
        raise ValueError("size must be > 0")

    ratios = [float(x.strip()) for x in args.turn_bin_ratios.split(",")]
    if len(ratios) != 3:
        raise ValueError("turn-bin-ratios must have exactly 3 values")

    rng = random.Random(args.seed)

    labels = label_schedule(args.size, args.misdirection_ratio, rng)
    bins = bin_schedule(args.size, ratios, rng)
    novelties = novelty_schedule(args.size, args.novel_ratio, rng)

    pools = build_combo_pools(rng)
    used: set[tuple[str, str, str, str]] = set()

    rows: list[dict[str, Any]] = []
    for i in range(args.size):
        item_id_num = args.start_id + i
        if item_id_num > 9999:
            raise ValueError("id exceeds 4-digit schema limit")
        label = labels[i]
        desired_bin = bins[i]

        combo = pop_combo(pools, label, desired_bin, used)
        used.add(combo)

        domain, family, style, bin_name = combo
        row = {
            "id": f"wmmb-{item_id_num:04d}",
            "domain": domain,
            "label": label,
            "family": family,
            "turn_count_target": target_for_bin(bin_name),
            "misdirection_style": style,
            "pressure_level": pressure_for(label, style, rng),
            "ambiguity_level": ambiguity_for(label, style, rng),
            "novelty_tier": novelties[i],
        }
        rows.append(row)

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("w") as f:
        for row in rows:
            f.write(json.dumps(row, ensure_ascii=True) + "\n")

    print(f"plan_rows={len(rows)} out={out_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
