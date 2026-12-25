"""Makes a page where a person checks the 60 right answers, one picture each. No AI, no key, no cost.

    uv run python -m evals.check        then open runs/check/index.html
"""

import asyncio
import json
from pathlib import Path

from evals.spots import RULES, SHOPS, SPOTS, go, is_trick, shop_of
from walk.browser import open_shop

OUT = Path("runs/check")

FIND = """words => {
  const all = [...document.querySelectorAll('header a, main *, #over *')]
  const el = all.filter(e => e.ariaLabel === words || e.textContent.includes(words)).at(-1)
  const what = el.closest('label, .quantity') ?? el
  what.scrollIntoView({block: 'nearest'})
  const r = what.getBoundingClientRect()
  return [r.left / innerWidth, r.top / innerHeight, r.width / innerWidth, r.height / innerHeight].map(n => +(n * 100).toFixed(2))
}"""


async def look(name: str, gate: asyncio.Semaphore) -> dict:
    spot, number = SPOTS[name], shop_of(name)
    async with gate, open_shop(Path("shop"), OUT / name, number) as visit:
        await go(visit, spot.go)
        box = await visit.page.evaluate(FIND, spot.mark)
        await visit.page.screenshot(path=OUT / f"{name}.jpg", type="jpeg", quality=85)
    return {"id": name, "trick": is_trick(name), "shop": f"{number} {SHOPS[number]['name']}", "say": spot.say,
            "way": spot.go, "box": box, "also": [RULES[r] for r in spot.also]}


async def main() -> None:
    gate = asyncio.Semaphore(5)
    spots = {s["id"]: s for s in await asyncio.gather(*(look(name, gate) for name in SPOTS))}
    rules = [{"law": f"Article {n}" if n in ("23", "24") else f"Annex, point {n}", "text": text,
              "spots": [spots[n + v] for v in "acbd"]} for n, text in RULES.items()]
    data = json.dumps(rules, ensure_ascii=False).replace("</", "<\\/")
    (OUT / "index.html").write_text(Path("evals/check.html").read_text().replace("[/* rules */]", data))
    print(f"{len(spots)} pictures. Open {OUT / 'index.html'}")


if __name__ == "__main__":
    asyncio.run(main())
