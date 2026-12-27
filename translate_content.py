"""Translate content/en-IN.json into the other 9 Indian languages with Sarvam Translate.
Run with SARVAM_API_KEY in the environment. Never writes the key to disk.
"""
import json, os, sys, time, copy
from concurrent.futures import ThreadPoolExecutor, as_completed
from sarvamai import SarvamAI

LANGS = ["bn-IN", "ta-IN", "te-IN", "gu-IN", "kn-IN", "ml-IN", "mr-IN", "pa-IN", "od-IN"]
ROOT = os.path.dirname(os.path.abspath(__file__))
CONTENT = os.path.join(ROOT, "content")

def flatten(obj, prefix=""):
    out = []
    if isinstance(obj, dict):
        for k, v in obj.items():
            # Keep stable identifiers and language codes unchanged.
            if k in {"id", "lang"}:
                continue
            out.extend(flatten(v, f"{prefix}.{k}" if prefix else k))
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            out.extend(flatten(v, f"{prefix}[{i}]"))
    elif isinstance(obj, str):
        out.append((prefix, obj))
    return out

def set_path(obj, path, value):
    # supports dot keys and [i] list indices
    parts = []
    for chunk in path.split("."):
        if "[" in chunk:
            name, rest = chunk.split("[", 1)
            if name:
                parts.append(name)
            for idx in rest.rstrip("]").split("]["):
                parts.append(int(idx))
        else:
            parts.append(chunk)
    cur = obj
    for p in parts[:-1]:
        cur = cur[p]
    cur[parts[-1]] = value

def chunks(items, max_chars=1700):
    batch, size = [], 0
    for path, text in items:
        add = len(text) + 12
        if batch and size + add > max_chars:
            yield batch; batch, size = [], 0
        batch.append((path, text)); size += add
    if batch:
        yield batch

def translate_batch(client, items, target):
    payload = {f"k{i}": text for i, (_, text) in enumerate(items)}
    s = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
    r = client.text.translate(input=s, source_language_code="en-IN", target_language_code=target,
                              model="sarvam-translate:v1", mode="formal", numerals_format="international")
    txt = getattr(r, "translated_text", "") or "{}"
    txt = txt.strip()
    if txt.startswith("```"):
        txt = txt.split("\n", 1)[1] if "\n" in txt else txt
        if txt.rstrip().endswith("```"):
            txt = txt.rstrip()[:-3]
    out = json.loads(txt)
    result = {}
    for i, (path, original) in enumerate(items):
        val = out.get(f"k{i}")
        if not isinstance(val, str) or not val.strip():
            raise ValueError(f"missing translation for {path}")
        result[path] = val
    return result

def translate_plain(client, text, target):
    for attempt in range(3):
        try:
            r = client.text.translate(input=text, source_language_code="en-IN", target_language_code=target,
                                      model="sarvam-translate:v1", mode="formal", numerals_format="international")
            out = (getattr(r, "translated_text", "") or "").strip()
            if out:
                return out
        except Exception:
            pass
        time.sleep(1.0 + attempt)
    raise ValueError("plain translation failed")


def main():
    key = os.environ.get("SARVAM_API_KEY", "").strip()
    if not key:
        print("SARVAM_API_KEY missing"); sys.exit(2)
    client = SarvamAI(api_subscription_key=key)
    en = json.load(open(os.path.join(CONTENT, "en-IN.json"), encoding="utf-8"))
    only = sys.argv[1:]
    for lang in (only or LANGS):
        target = os.path.join(CONTENT, f"{lang}.json")
        if os.path.exists(target):
            try:
                if json.load(open(target, encoding="utf-8")).get("lang") == lang:
                    print(f"{lang}: already done"); continue
            except Exception:
                pass
        doc = copy.deepcopy(en); doc["lang"] = lang
        items = [(p, t) for p, t in flatten(en) if p != "lang" and t.strip()]
        done = 0; total = len(items); errors = 0
        batches = list(chunks(items))
        def run(batch):
            try:
                return translate_batch(client, batch, lang)
            except json.JSONDecodeError:
                # The model occasionally returns malformed JSON; translate each string plainly.
                out = {}
                for path, text in batch:
                    out[path] = translate_plain(client, text, lang)
                return out
            except Exception:
                for attempt in range(3):
                    try:
                        return translate_batch(client, batch, lang)
                    except Exception:
                        time.sleep(1.0 + attempt)
                out = {}
                for path, text in batch:
                    out[path] = translate_plain(client, text, lang)
                return out
                with ThreadPoolExecutor(max_workers=4) as ex:
            futures = [ex.submit(run, b) for b in batches]

            for fut in as_completed(futures):
                try:
                    tr = fut.result()
                    for p, v in tr.items():
                        set_path(doc, p, v)
                    done += len(tr)
                except Exception as e:
                    errors += 1
                    print(f"{lang}: FAILED batch: {type(e).__name__} {str(e)[:200]}")

        if errors == 0 and done == total:
            with open(target, "w", encoding="utf-8") as f:
                json.dump(doc, f, ensure_ascii=False, indent=2)
            print(f"{lang}: SUCCESS {done}/{total} -> {target}")
        else:
            print(
                f"{lang}: INCOMPLETE {done}/{total}, "
                f"errors={errors}. File not saved."
            )


if __name__ == "__main__":
    main()
