"""Utilitas eksperimen lokal, terpisah dari aplikasi."""
import hashlib
import json
import os
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MODEL = "gemma3:1b"  # Kandidat smoke, belum ditetapkan untuk Test
OPTIONS = {"seed": 17, "temperature": 0, "num_ctx": 4096}
ANSWER_TOKENS = 200
CONTEXT_PROMPT = """Write one short English sentence identifying the topic of the target passage
within the supplied page excerpt. Use only that excerpt. Do not add thresholds, advice,
or an answer to any question. Return just the sentence."""
SYSTEM = """Jawab singkat dalam bahasa Indonesia tentang pedoman nodul paru ACR Lung-RADS 2022,
Fleischner 2017, BTS 2015 beserta koreksinya, dan ESTI 2025. Koreksi premis yang keliru.
Jika tidak cukup informasi, nyatakan keterbatasannya. Jika ada kutipan sumber, dasarkan
jawaban pada kutipan dan cantumkan ID sumber di dekat klaim. Jangan mengarang sitasi."""
BLIND_SYSTEM = """Jawab singkat dalam bahasa Indonesia. Koreksi premis yang keliru.
Jika tidak cukup informasi, nyatakan keterbatasannya. Dasarkan jawaban pada kutipan
yang relevan dan cantumkan ID kutipan di dekat klaim. Jangan mengarang sitasi."""


def digest(s):
    return hashlib.sha256(s.encode()).hexdigest()


def ollama(endpoint, payload=None):
    body = None if payload is None else json.dumps(payload).encode()
    req = urllib.request.Request("http://127.0.0.1:11434/api/" + endpoint, data=body,
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=180) as res:
        return json.load(res)


def messages(system, prompt):
    return ([] if system is None else [{"role": "system", "content": system}]) + [{"role": "user", "content": prompt}]


def direct_question(text):
    header, sep, question = text.partition(". ")
    if not sep or not header.startswith("Acuan: ") or not question.strip():
        raise ValueError("Format pertanyaan beku tidak dikenali")
    return question


def answer_input(arm, question, contexts, blind=True):
    if arm == "A":
        return None, question if blind else direct_question(question)
    return BLIND_SYSTEM if blind else SYSTEM, "\n\n".join(
        [f"[{c['id']}] {c['text']}" for c in contexts] + ["Pertanyaan: " + question])


def generate(model, system, prompt, limit, provider="ollama"):
    if provider == "api":
        url = os.environ["BACKUP_CHAT_BASE_URL"].rstrip("/") + "/chat/completions"
        payload = dict(model=model, temperature=OPTIONS["temperature"], seed=OPTIONS["seed"],
                       max_tokens=limit, messages=messages(system, prompt))
        req = urllib.request.Request(url, data=json.dumps(payload).encode(), headers={
            "Content-Type": "application/json", "Accept": "application/json", "User-Agent": "research-smoke/1.0",
            "Authorization": "Bearer " + os.environ["BACKUP_CHAT_API_KEY"]})
        start = time.monotonic_ns()
        with urllib.request.urlopen(req, timeout=180) as res:
            result = json.load(res)
        choice = (result.get("choices") or [{}])[0]
        text = (choice.get("message") or {}).get("content")
        if not isinstance(text, str) or not text.strip():
            raise ValueError(f"Respons API kosong (finish_reason={choice.get('finish_reason')})")
        usage = result.get("usage") or {}
        return dict(response=text, done_reason=choice.get("finish_reason"), api_model=result.get("model"),
                    prompt_eval_count=usage.get("prompt_tokens"), eval_count=usage.get("completion_tokens"),
                    total_duration=time.monotonic_ns()-start)
    payload = dict(model=model, prompt=prompt, stream=False,
                   options={**OPTIONS, "num_predict": limit}, keep_alive="2m")
    if system is not None:
        payload["system"] = system
    result = ollama("generate", payload)
    if not result.get("response", "").strip():
        raise ValueError("Respons kosong dari generator")
    return {k: result.get(k) for k in ("response", "done_reason", "prompt_eval_count",
                                        "eval_count", "total_duration", "load_duration")}


def corpus(smoke=False):
    items = [json.loads(s) for s in (ROOT / "work/chunks.jsonl").read_text().splitlines()]
    if smoke:
        # Sampel mekanis, sebelum pemeringkatan: dua chunk pertama setiap PDF.
        seen = {}
        subset = []
        for item in items:
            doc = item["doc"]
            seen[doc] = seen.get(doc, 0) + 1
            if seen[doc] <= 2:
                subset.append(item)
        return subset
    return items


def page_contexts():
    pages = [json.loads(s) for s in (ROOT / "work/pages.jsonl").read_text().splitlines()]
    return {(p["doc"], p["page"]): " ".join(" ".join(b[2].split()) for b in p["blocks"])
            for p in pages}


def enrichment_input(item, pages, revision):
    source = item["text"]
    page = pages[item["doc"], item["page"]]
    pos = page.find(source.split("\n")[0][:80])
    # Tetangga lokal di halaman sebagai proksi bagian, bukan seluruh artikel.
    start = max(0, pos - 850)
    prompt = (f"Document: {item['doc']}, page {item['page']}\nPage excerpt: {page[start:start+2300]}"
              f"\nTarget passage:\n{source}\nEnd of passage. In one sentence, what is its topic within this page?")
    key = digest(json.dumps([revision, OPTIONS, CONTEXT_PROMPT, prompt, 48], sort_keys=True))
    cache = ROOT / "work/enrichment" / (key + ".json")
    return prompt, cache


def enriched(item, pages, model, revision, provider="ollama", *, cached_only=False):
    prompt, cache = enrichment_input(item, pages, revision)
    if not cache.exists():
        if cached_only:
            raise FileNotFoundError(cache)
        cache.parent.mkdir(exist_ok=True)
        for attempt in range(3):
            try:
                result = generate(model, CONTEXT_PROMPT, prompt, 48, provider)
                break
            except urllib.error.HTTPError as exc:
                if attempt == 2 or exc.code not in (429, 502, 503, 504):
                    raise
                delay = exc.headers.get("Retry-After", "")
                time.sleep(int(delay) if delay.isdigit() else 2**(attempt+1))
        result["attempts_last_execution"] = attempt + 1
        cache.write_text(json.dumps(dict(id=item["id"], model=model, revision=revision, **result), ensure_ascii=False))
    return json.loads(cache.read_text())["response"]


def model_digest(model):
    return next(r["digest"] for r in ollama("tags")["models"] if r["name"] == model)


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--smoke", action="store_true")
    parser.add_argument("--model", default=MODEL)
    args = parser.parse_args()
    pages, rev = page_contexts(), model_digest(args.model)
    items = corpus(args.smoke)
    for item in items:
        enriched(item, pages, args.model, rev)
    print(f"{len(items)} pengantar tersedia; {args.model} {rev}")
