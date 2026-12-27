```python
"""Translate content/en-IN.json into the other 9 Indian languages with Sarvam Translate.
Run with SARVAM_API_KEY in the environment. Never writes the key to disk.
"""

import json
import os
import sys
import time
import copy
from concurrent.futures import ThreadPoolExecutor, as_completed
from sarvamai import SarvamAI

LANGS = [
    "bn-IN", "ta-IN", "te-IN", "gu-IN", "kn-IN",
    "ml-IN", "mr-IN", "pa-IN", "od-IN"
]

ROOT = os.path.dirname(os.path.abspath(__file__))
CONTENT = os.path.join(ROOT, "content")


def flatten(obj, prefix=""):
    """Flatten JSON strings while preserving stable identifiers."""
    out = []

    if isinstance(obj, dict):
        for k, v in obj.items():
            # Never translate stable identifiers or language codes.
            if k in {"id", "lang"}:
                continue

            out.extend(
                flatten(v, f"{prefix}.{k}" if prefix else k)
            )

    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            out.extend(flatten(v, f"{prefix}[{i}]"))

    elif isinstance(obj, str):
        out.append((prefix, obj))

    return out


def set_path(obj, path, value):
    """Set a nested dictionary/list value using a flattened path."""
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
    """Split translation items into manageable batches."""
    batch, size = [], 0

    for path, text in items:
        add = len(text) + 12

        if batch and size + add > max_chars:
            yield batch
            batch, size = [], 0

        batch.append((path, text))
        size += add

    if batch:
        yield batch


def translate_batch(client, items, target):
    """Translate a batch while preserving its JSON keys."""
    payload = {
        f"k{i}": text
        for i, (_, text) in enumerate(items)
    }

    s = json.dumps(
        payload,
        ensure_ascii=False,
        separators=(",", ":")
    )

    r = client.text.translate(
        input=s,
        source_language_code="en-IN",
        target_language_code=target,
        model="sarvam-translate:v1",
        mode="formal",
        numerals_format="international"
    )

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
            raise ValueError(f"Missing translation for {path}")

        result[path] = val

    return result


def translate_plain(client, text, target):
    """Fallback: translate individual strings if batch translation fails."""

    for attempt in range(3):
        try:
            r = client.text.translate(
                input=text,
                source_language_code="en-IN",
                target_language_code=target,
                model="sarvam-translate:v1",
                mode="formal",
                numerals_format="international"
            )

            out = (getattr(r, "translated_text", "") or "").strip()

            if out:
                return out

        except Exception:
            pass

        time.sleep(1.0 + attempt)

    raise ValueError("Plain translation failed")


def main():
    key = os.environ.get("SARVAM_API_KEY", "").strip()

    if not key:
        print("SARVAM_API_KEY missing")
        sys.exit(2)

    client = SarvamAI(api_subscription_key=key)

    source_file = os.path.join(CONTENT, "en-IN.json")

    with open(source_file, encoding="utf-8") as f:
        en = json.load(f)

    only = sys.argv[1:]

    for lang in (only or LANGS):

        if lang not in LANGS:
            print(f"{lang}: unsupported target language, skipping")
            continue

        target = os.path.join(CONTENT, f"{lang}.json")

        # Never overwrite an existing valid language file.
        if os.path.exists(target):
            try:
                with open(target, encoding="utf-8") as f:
                    existing = json.load(f)

                if existing.get("lang") == lang:
                    print(f"{lang}: already done")
                    continue

            except (json.JSONDecodeError, OSError):
                print(f"{lang}: existing file is invalid; attempting regeneration")

        doc = copy.deepcopy(en)
        doc["lang"] = lang

        items = [
            (p, t)
            for p, t in flatten(en)
            if p != "lang" and t.strip()
        ]

        done = 0
        total = len(items)
        errors = 0

        batches = list(chunks(items))

        def run(batch):
            try:
                return translate_batch(client, batch, lang)

            except json.JSONDecodeError:
                # Fallback when the model returns malformed JSON.
                out = {}

                for path, text in batch:
                    out[path] = translate_plain(client, text, lang)

                return out

            except Exception:
                # Retry batch translation before falling back.
                for attempt in range(3):
                    try:
                        return translate_batch(client, batch, lang)

                    except Exception:
                        time.sleep(1.0 + attempt)

                out = {}

                for path, text in batch:
                    out[path] = translate_plain(client, text, lang)

                return out

        # Translate batches concurrently.
        with ThreadPoolExecutor(max_workers=4) as ex:

            futures = [
                ex.submit(run, batch)
                for batch in batches
            ]

            for fut in as_completed(futures):
                try:
                    translated = fut.result()

                    for path, value in translated.items():
                        set_path(doc, path, value)

                    done += len(translated)

                except Exception as e:
                    errors += 1

                    print(
                        f"{lang}: FAILED batch: "
                        f"{type(e).__name__} {str(e)[:200]}"
                    )

        # Save only if every translation succeeded.
        if errors == 0 and done == total:

            with open(target, "w", encoding="utf-8") as f:
                json.dump(
                    doc,
                    f,
                    ensure_ascii=False,
                    indent=2
                )

            print(
                f"{lang}: SUCCESS {done}/{total} -> {target}"
            )

        else:
            print(
                f"{lang}: INCOMPLETE {done}/{total}, "
                f"errors={errors}. File not saved."
            )


if __name__ == "__main__":
    main()
```


if __name__ == "__main__":
    main()
