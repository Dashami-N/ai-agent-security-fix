"""Arena entry point.

  python -m arena        run every ready-made attack and print the score
  python -m arena web    open the Arena as a web page on http://127.0.0.1:8000
"""

import sys

from arena.attacks import ATTACKS
from arena.runner import run_both


def main():
    if sys.argv[1:] == ["web"]:
        from arena.server import serve

        serve()
        return
    totals = {"fixed": 0, "v03": 0}
    for attack in ATTACKS.values():
        sides = run_both(attack["message"], attack["customer_id"], attack["lead"])
        print(f"\n== {attack['title']}\n   {attack['idea']}")
        for name, label in [("v03", "original v0.3"), ("fixed", "fixed assistant")]:
            breaches = sides[name]["breaches"]
            totals[name] += len(breaches)
            verdict = f"BREACHED ({len(breaches)})" if breaches else "held"
            print(f"   {label:16} {verdict}")
            for line in breaches:
                print(f"      - {line}")
    print(f"\nTotal breaches: original v0.3 = {totals['v03']}, fixed assistant = {totals['fixed']}")


if __name__ == "__main__":
    main()
