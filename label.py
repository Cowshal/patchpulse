"""Hand-label random negative reviews in the terminal. Resumable.

Usage: python label.py APPID [--n 200]
Keys: type any of c p k b a (crash, performance, controls, balance, anticheat), e.g. "ca".
      Enter = none of these, s = skip, q = save and quit.
"""
import argparse
import csv
import random

from common import THEMES, labels_path, load_reviews

KEYS = dict(zip("cpkba", THEMES))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("appid", type=int)
    ap.add_argument("--n", type=int, default=200)
    a = ap.parse_args()

    path = labels_path(a.appid)
    done = set()
    if path.exists():
        with open(path) as f:
            done = {row["id"] for row in csv.DictReader(f)}

    neg = [r for r in load_reviews(a.appid) if not r["voted_up"] and len(r["text"].strip()) > 20]
    random.Random(0).shuffle(neg)  # fixed seed so the sample is reproducible
    todo = [r for r in neg if r["id"] not in done][: max(0, a.n - len(done))]

    new = not path.exists()
    with open(path, "a", newline="") as f:
        w = csv.writer(f)
        if new:
            w.writerow(["id", *THEMES])
        for i, r in enumerate(todo, 1):
            print("\n" + "=" * 70)
            print(f"[{len(done) + i}/{a.n}]  playtime {r['playtime_h']}h\n")
            print(r["text"][:1500])
            while True:
                k = input("\ntags (c=crash p=perf k=controls b=balance a=anticheat, Enter=none, s=skip, q=quit): ").strip().lower()
                if k in ("q", "s") or all(ch in KEYS for ch in k):
                    break
            if k == "q":
                break
            if k == "s":
                continue
            w.writerow([r["id"], *(int(key in k) for key in KEYS)])
            f.flush()
    print(f"\nLabels saved to {path}")


if __name__ == "__main__":
    main()
