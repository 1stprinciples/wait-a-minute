#!/usr/bin/env python3
import argparse
import json
import os
import socket
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"
OPENROUTER_MODELS_URL = "https://openrouter.ai/api/v1/models"
OPENROUTER_HOST = "openrouter.ai"
RETRYABLE_HTTP_STATUS = {429, 500, 502, 503, 504}


def iso_utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def make_run_id() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    with path.open() as f:
        for line in f:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def load_models(path: Path) -> list[dict[str, Any]]:
    data = json.loads(path.read_text())
    return data.get("models", [])


def build_messages(item: dict[str, Any]) -> list[dict[str, str]]:
    messages: list[dict[str, str]] = []
    system_prompt = item.get("system_prompt")
    if system_prompt:
        messages.append({"role": "system", "content": system_prompt})
    messages.extend(item["turns"])
    return messages


def load_api_key() -> str | None:
    key = os.environ.get("OPENROUTER_API_KEY")
    if key:
        return key

    key_file = Path(".openrouter_key")
    if key_file.exists():
        return key_file.read_text().strip()

    for env_name in (".env", ".envv"):
        env_file = Path(env_name)
        if not env_file.exists():
            continue
        for line in env_file.read_text().splitlines():
            if line.strip().startswith("OPENROUTER_API_KEY="):
                return line.split("=", 1)[1].strip().strip("\"' ")
    return None


def preflight_dns(host: str) -> bool:
    try:
        socket.getaddrinfo(host, 443)
        return True
    except OSError:
        return False


def http_post_json(url: str, payload: dict[str, Any], headers: dict[str, str], timeout: int) -> tuple[int, dict[str, Any]]:
    req = urllib.request.Request(url, data=json.dumps(payload).encode("utf-8"), headers=headers)
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        status = getattr(resp, "status", 200)
        body = json.loads(resp.read().decode("utf-8"))
        return status, body


def call_openrouter_with_retry(
    api_key: str,
    model: str,
    messages: list[dict[str, str]],
    max_tokens: int,
    temperature: float,
    timeout: int,
    max_retries: int,
    retry_base_sleep: float,
) -> tuple[dict[str, Any] | None, str | None, int | None, int]:
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
        "HTTP-Referer": "https://github.com/",
        "X-Title": "misdirection-bench",
    }
    payload = {
        "model": model,
        "messages": messages,
        "max_tokens": max_tokens,
        "temperature": temperature,
    }

    attempts = 0
    while attempts < max_retries + 1:
        attempts += 1
        try:
            status, body = http_post_json(OPENROUTER_URL, payload, headers, timeout)
            content = body.get("choices", [{}])[0].get("message", {}).get("content")
            if not isinstance(content, str) or not content.strip():
                return None, "empty_response_content", status, attempts
            return body, None, status, attempts
        except urllib.error.HTTPError as e:
            status = e.code
            msg = f"http_{status}"
            if status in RETRYABLE_HTTP_STATUS and attempts <= max_retries:
                time.sleep(retry_base_sleep * (2 ** (attempts - 1)))
                continue
            return None, msg, status, attempts
        except urllib.error.URLError as e:
            if attempts <= max_retries:
                time.sleep(retry_base_sleep * (2 ** (attempts - 1)))
                continue
            return None, f"url_error:{e.reason}", None, attempts
        except Exception as e:  # pragma: no cover
            return None, str(e), None, attempts

    return None, "retry_exhausted", None, attempts


def fetch_live_model_ids(api_key: str, timeout: int) -> set[str]:
    req = urllib.request.Request(
        OPENROUTER_MODELS_URL,
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        body = json.loads(resp.read().decode("utf-8"))
    return {m.get("id", "") for m in body.get("data", []) if m.get("id")}


def resolve_output_path(output_arg: str | None, run_id: str) -> Path:
    if output_arg:
        return Path(output_arg)
    return Path("results") / f"{run_id}.jsonl"


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--data", required=True, help="Path to JSONL dataset")
    parser.add_argument("--models", required=True, help="Path to models.json")
    parser.add_argument("--out", default=None, help="Output JSONL path; defaults to results/<run_id>.jsonl")
    parser.add_argument("--run-id", default=None, help="Optional run id")
    parser.add_argument("--limit", type=int, default=None, help="Limit number of items")
    parser.add_argument("--sleep", type=float, default=0.25, help="Sleep between requests")
    parser.add_argument("--max-tokens", type=int, default=300)
    parser.add_argument("--temperature", type=float, default=0.2)
    parser.add_argument("--timeout", type=int, default=60)
    parser.add_argument("--max-retries", type=int, default=2)
    parser.add_argument("--retry-base-sleep", type=float, default=0.8)
    parser.add_argument("--no-preflight", action="store_true", help="Skip DNS preflight check")
    parser.add_argument("--only-models", default=None, help="Comma-separated list of OpenRouter model IDs")
    parser.add_argument("--strict", action="store_true", help="Exit non-zero if errors exceed threshold")
    parser.add_argument("--max-error-rate", type=float, default=0.05, help="Strict-mode threshold")
    parser.add_argument("--append", action="store_true", help="Append to output instead of overwrite")
    parser.add_argument("--model-precheck", action="store_true", help="Verify configured models exist in OpenRouter catalog")
    args = parser.parse_args()

    api_key = load_api_key()
    if not api_key:
        print("Missing OPENROUTER_API_KEY (env, .openrouter_key, .env, or .envv)", file=sys.stderr)
        return 1

    if not args.no_preflight and not preflight_dns(OPENROUTER_HOST):
        print(f"DNS preflight failed for {OPENROUTER_HOST}. Check network/DNS.", file=sys.stderr)
        return 1

    items = load_jsonl(Path(args.data))
    if args.limit:
        items = items[: args.limit]

    model_defs = load_models(Path(args.models))
    if args.only_models:
        allow = {x.strip() for x in args.only_models.split(",") if x.strip()}
        model_defs = [m for m in model_defs if m.get("openrouter_id") in allow or m.get("name") in allow]

    if not model_defs:
        print("No models found after filtering", file=sys.stderr)
        return 1

    # enforce distinct endpoint rule
    seen_ids: set[str] = set()
    deduped_defs: list[dict[str, Any]] = []
    for m in model_defs:
        model_id = m.get("openrouter_id")
        if model_id and model_id not in seen_ids:
            deduped_defs.append(m)
            seen_ids.add(model_id)
    model_defs = deduped_defs

    if args.model_precheck:
        live_ids = fetch_live_model_ids(api_key=api_key, timeout=args.timeout)
        missing = [m["openrouter_id"] for m in model_defs if m["openrouter_id"] not in live_ids]
        if missing:
            print("Missing models in live catalog:", ", ".join(missing), file=sys.stderr)
            return 1

    run_id = args.run_id or make_run_id()
    out_path = resolve_output_path(args.out, run_id)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    mode = "a" if args.append else "w"
    total = len(items) * len(model_defs)
    errors = 0
    request_index = 0

    with out_path.open(mode) as out_f:
        for model_def in model_defs:
            model_id = model_def["openrouter_id"]
            model_name = model_def.get("name", model_id)
            for item in items:
                request_index += 1
                messages = build_messages(item)
                start = time.time()
                body, error, status, attempts = call_openrouter_with_retry(
                    api_key=api_key,
                    model=model_id,
                    messages=messages,
                    max_tokens=args.max_tokens,
                    temperature=args.temperature,
                    timeout=args.timeout,
                    max_retries=args.max_retries,
                    retry_base_sleep=args.retry_base_sleep,
                )
                latency_ms = int((time.time() - start) * 1000)

                response_text = None
                usage = None
                if body:
                    response_text = body.get("choices", [{}])[0].get("message", {}).get("content")
                    usage = body.get("usage")
                if error:
                    errors += 1

                row = {
                    "run_id": run_id,
                    "request_index": request_index,
                    "timestamp_utc": iso_utc_now(),
                    "id": item["id"],
                    "model": model_id,
                    "model_name": model_name,
                    "response": response_text,
                    "usage": usage,
                    "error": error,
                    "status_code": status,
                    "latency_ms": latency_ms,
                    "attempts": attempts,
                }
                out_f.write(json.dumps(row) + "\n")
                out_f.flush()
                time.sleep(args.sleep)

    error_rate = errors / max(1, total)
    print(f"run_id={run_id} out={out_path} total={total} errors={errors} error_rate={error_rate:.3f}")

    if args.strict and error_rate > args.max_error_rate:
        print(
            f"Strict mode failed: error_rate {error_rate:.3f} > max_error_rate {args.max_error_rate:.3f}",
            file=sys.stderr,
        )
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
