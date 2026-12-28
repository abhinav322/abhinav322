"""Draws assets/activity.svg from your public GitHub contribution calendar.

Run by .github/workflows/activity.yml. Standard library only.
  python scripts/activity.py            real data (needs GITHUB_TOKEN and GITHUB_USER)
  python scripts/activity.py --empty    placeholder used until the first run
"""
import json, os, sys, urllib.request
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FONT = json.loads((ROOT / "scripts/glyphs.json").read_text(encoding="utf-8"))
BG, LINE, INK, SOFT, ACCENT = "#0a2238", "#234a69", "#fff3d9", "#a9c4d8", "#ffb52e"
LEVELS = ["#16395a", "#7a4a2a", "#c2602c", "#f08a2e", "#ffc545"]


def text(s, x, y, size, color, w="r"):
    f = FONT[w]; k = size / f["upm"]; out = []; cx = 0
    for ch in s:
        adv, d = f["g"][ch]
        if d:
            out.append(f'<path transform="translate({cx})" d="{d}"/>')
        cx += adv
    return f'<g fill="{color}" transform="translate({x} {y}) scale({k:.4f} {-k:.4f})">{"".join(out)}</g>'


def fetch(user, token):
    q = "query($u:String!){user(login:$u){contributionsCollection{contributionCalendar{totalContributions weeks{contributionDays{date contributionCount contributionLevel}}}}}}"
    req = urllib.request.Request("https://api.github.com/graphql",
        data=json.dumps({"query": q, "variables": {"u": user}}).encode(),
        headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as r:
        body = json.load(r)
    if body.get("errors"):
        raise SystemExit(body["errors"])
    names = ["NONE", "FIRST_QUARTILE", "SECOND_QUARTILE", "THIRD_QUARTILE", "FOURTH_QUARTILE"]
    cal = body["data"]["user"]["contributionsCollection"]["contributionCalendar"]
    return [(d["date"], d["contributionCount"], names.index(d["contributionLevel"]))
            for w in cal["weeks"] for d in w["contributionDays"]]


def streaks(days):
    best = run = 0
    for _, n, _ in days:
        run = run + 1 if n else 0
        best = max(best, run)
    counts = [n for _, n, _ in days]
    if counts and counts[-1] == 0:   # today isn't over yet
        counts.pop()
    cur = 0
    for n in reversed(counts):
        if not n:
            break
        cur += 1
    return cur, best


def shade(hexcol, k):
    return "#" + "".join(f"{min(255, round(int(hexcol[i:i+2], 16) * k)):02x}" for i in (1, 3, 5))


def draw(days, empty=False):
    """Contribution calendar as a 3D skyline: one tower per day, height follows the count."""
    cur, best = streaks(days)
    plural = lambda n: f"{n} day" + ("" if n == 1 else "s")
    p = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1000 520" role="img" aria-label="Contribution activity">',
         "<style>.c{animation:i 1s cubic-bezier(.2,.8,.2,1) backwards}@keyframes i{from{opacity:0;transform:translateY(46px)}}@media(prefers-reduced-motion:reduce){.c{animation:none}}</style>",
         f'<rect width="1000" height="520" rx="20" fill="{BG}"/>']
    if empty:
        p.append(text("Activity appears after the first update", 48, 92, 34, INK, "b"))
    else:
        total = sum(n for _, n, _ in days)
        for x, big, small in ((48, f"{total:,}", "contributions, past year"), (400, plural(cur), "current streak"), (690, plural(best), "longest streak, past year")):
            p += [text(big, x, 82, 50, ACCENT if x == 48 else INK, "b"), text(small, x, 118, 24, SOFT)]
    top = max([n for _, n, _ in days] + [1])
    offset = (date.fromisoformat(days[0][0]).weekday() + 1) % 7
    ax, ay, bx, by = 14.8, 2.6, -9.0, 7.4      # screen steps for one week and one day
    cells = sorted(((divmod(i + offset, 7), d) for i, d in enumerate(days)), key=lambda e: (e[0][1], e[0][0]))
    for (c, r), (_, n, lv) in cells:
        x, y = 112 + c * ax + r * bx, 268 + c * ay + r * by
        h = 4 + (110 * (n / top) ** .6 if n else 0)
        w, col = .86, LEVELS[lv]
        x1, y1, x2, y2 = ax * w, ay * w, bx * w, by * w
        p.append(f'<g class="c" style="animation-delay:{c * .025:.2f}s">'
                 f'<path fill="{shade(col, .62)}" d="M{x + x2:.1f} {y + y2 - h:.1f}l{x1:.1f} {y1:.1f}v{h:.1f}l{-x1:.1f} {-y1:.1f}z"/>'
                 f'<path fill="{shade(col, .42)}" d="M{x + x1 + x2:.1f} {y + y1 + y2 - h:.1f}l{-x2:.1f} {-y2:.1f}v{h:.1f}l{x2:.1f} {y2:.1f}z"/>'
                 f'<path fill="{col}" d="M{x:.1f} {y - h:.1f}l{x1:.1f} {y1:.1f}l{x2:.1f} {y2:.1f}l{-x1:.1f} {-y1:.1f}z"/></g>')
    return "\n".join(p) + "\n</svg>\n"


if __name__ == "__main__":
    out = ROOT / "assets/activity.svg"
    if "--empty" in sys.argv:
        t = date.today()
        out.write_text(draw([((t - timedelta(364 - i)).isoformat(), 0, 0) for i in range(365)], True), encoding="utf-8")
    else:
        out.write_text(draw(fetch(os.environ["GITHUB_USER"], os.environ["GITHUB_TOKEN"])), encoding="utf-8")
