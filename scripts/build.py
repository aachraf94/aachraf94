"""Draws every image of the profile README as animated SVG, from live GitHub data.

Standard library only:  GITHUB_TOKEN=... python scripts/build.py
"""
import collections
import datetime as dt
import json
import math
import os
import random
import urllib.request
from html import escape
from pathlib import Path

LOGIN = "aachraf94"
OUT = Path(__file__).resolve().parent.parent / "assets"

# Raw data is bronze, cleaned data is silver, decisions are gold.
THEMES = {
    "dark": dict(ink="#e6edf3", mute="#9aa4af", line="#30363d", card="#161b22", tile="#1c232c",
                 bronze="#d08a5a", silver="#a9bdce", gold="#f5c451",
                 gold2="#ffdd8a", gold3="#d9a42e", silver2="#c9d8e4", silver3="#8198ac", shade=(.72, .5)),
    "light": dict(ink="#1f2328", mute="#59636e", line="#d1d9e0", card="#f6f8fa", tile="#eaeef2",
                  bronze="#b0602f", silver="#6b8299", gold="#d09000",
                  gold2="#e5a80f", gold3="#b57a00", silver2="#8199ae", silver3="#556b80", shade=(.84, .68)),
}
FONT = "-apple-system,BlinkMacSystemFont,'Segoe UI','Noto Sans',Helvetica,Arial,sans-serif"
EASE = "cubic-bezier(.2,.8,.2,1)"


# ---------------------------------------------------------------- GitHub data

def graphql(query):
    req = urllib.request.Request(
        "https://api.github.com/graphql", json.dumps({"query": query}).encode(),
        {"Authorization": "Bearer " + os.environ["GITHUB_TOKEN"], "User-Agent": "profile-readme"})
    with urllib.request.urlopen(req, timeout=30) as res:
        body = json.load(res)
    if body.get("errors"):
        raise SystemExit(body["errors"])
    return body["data"]


def fetch():
    cal = "contributionCalendar{weeks{contributionDays{date contributionCount}}}"
    today = dt.datetime.now(dt.timezone.utc).date()
    first = graphql(f'{{user(login:"{LOGIN}"){{createdAt}}}}')["user"]["createdAt"]
    years = "".join(
        f'y{y}:contributionsCollection(from:"{y}-01-01T00:00:00Z",to:"{y}-12-31T23:59:59Z"){{{cal}}}'
        for y in range(int(first[:4]), today.year + 1))
    data = graphql(f'''{{
      user(login:"{LOGIN}"){{ {years}
        repositories(ownerAffiliations:OWNER,isFork:false,privacy:PUBLIC,first:100){{
          totalCount nodes{{primaryLanguage{{name}}}} }} }}
      merged:search(type:ISSUE,query:"author:{LOGIN} is:pr is:merged is:public"){{issueCount}} }}''')
    user = data["user"]
    days = {}
    for key, value in user.items():
        if key.startswith("y"):
            for week in value["contributionCalendar"]["weeks"]:
                for d in week["contributionDays"]:
                    date = dt.date.fromisoformat(d["date"])
                    if date.year == int(key[1:]) and date <= today:
                        days[date] = d["contributionCount"]
    best = run = 0
    for date in sorted(days):
        run = run + 1 if days[date] else 0
        best = max(best, run)
    langs = collections.Counter(
        r["primaryLanguage"]["name"] for r in user["repositories"]["nodes"] if r["primaryLanguage"])
    return dict(days=days, today=today, total=sum(days.values()), streak=best,
                year=sum(n for d, n in days.items() if (today - d).days < 365),
                repos=user["repositories"]["totalCount"], merged=data["merged"]["issueCount"], langs=langs)


# ---------------------------------------------------------------- SVG helpers

def svg(w, h, t, label, body, css=""):
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-label="{escape(label)}">
<style>
text{{font-family:{FONT};fill:{t["ink"]}}}
.m{{fill:{t["mute"]}}}.b{{font-weight:700}}.s{{font-weight:600}}
.rise{{animation:rise .8s {EASE} both}}
@keyframes rise{{from{{opacity:0;transform:translateY(14px)}}}}
{css}
@media (prefers-reduced-motion:reduce){{*{{animation:none!important}}.fly{{display:none}}}}
</style>
{body}
</svg>
'''


def text(x, y, s, size=14, cls="", anchor="start", extra=""):
    return f'<text x="{x:g}" y="{y:g}" font-size="{size}" class="{cls}" text-anchor="{anchor}" {extra}>{escape(str(s))}</text>'


def rect(x, y, w, h, r=0, fill="none", stroke=None, extra=""):
    line = f' stroke="{stroke}"' if stroke else ""
    return f'<rect x="{x:g}" y="{y:g}" width="{w:g}" height="{h:g}" rx="{r:g}" fill="{fill}"{line} {extra}/>'


def shade(color, k):
    return "#" + "".join(f"{int(int(color[i:i + 2], 16) * k):02x}" for i in (1, 3, 5))


def packets(path, color, dur, n, size=6, start=0.0):
    """Small squares of data travelling along a path."""
    out = ""
    for i in range(n):
        begin = f"{start - dur * i / n - dur:.2f}s"
        out += (f'<rect class="fly" x="{-size / 2}" y="{-size / 2}" width="{size}" height="{size}" rx="1.5" fill="{color}">'
                f'<animateMotion dur="{dur}s" begin="{begin}" repeatCount="indefinite" path="{path}"/>'
                f'<animate attributeName="opacity" values="0;1;1;0" keyTimes="0;.12;.88;1" dur="{dur}s" begin="{begin}" repeatCount="indefinite"/></rect>')
    return out


def counter(x, y, value, size, color):
    """A number whose digits roll into place."""
    cell, high, out = size * .6, size * 1.15, ""
    for i, ch in enumerate(f"{value:,}"):
        if not ch.isdigit():
            out += f'<text x="{x + size * .02:.1f}" y="{y}" font-size="{size}" class="b" style="fill:{color}">{ch}</text>'
            x += size * .26
            continue
        n, cid = int(ch), f"c{int(x)}-{int(y)}"
        reel = "".join(
            f'<text x="{x + cell / 2:.1f}" y="{y + (k - n) * high:.1f}" font-size="{size}" class="b" text-anchor="middle" style="fill:{color}">{k}</text>'
            for k in range(n + 1))
        out += (f'<clipPath id="{cid}"><rect x="{x - 2:.1f}" y="{y - size * .86:.1f}" width="{cell + 4:.1f}" height="{size * 1.02:.1f}"/></clipPath>'
                f'<g clip-path="url(#{cid})"><g class="reel" style="--h:{n * high:.0f}px;animation-delay:{.3 + i * .12:.2f}s">{reel}</g></g>')
        x += cell
    return out


REEL = f"@keyframes reel{{from{{transform:translateY(var(--h))}}}}.reel{{animation:reel 1.8s {EASE} both}}"


# ---------------------------------------------------------------- 1. Name

GLYPHS = {
    "A": "01110 10001 10001 11111 10001 10001 10001", "B": "11110 10001 10001 11110 10001 10001 11110",
    "C": "01111 10000 10000 10000 10000 10000 01111", "D": "11110 10001 10001 10001 10001 10001 11110",
    "E": "11111 10000 10000 11110 10000 10000 11111", "F": "11111 10000 10000 11110 10000 10000 10000",
    "H": "10001 10001 10001 11111 10001 10001 10001", "I": "111 010 010 010 010 010 111",
    "K": "10001 10010 10100 11000 10100 10010 10001", "L": "10000 10000 10000 10000 10000 10000 11111",
    "R": "11110 10001 10001 11110 10100 10010 10001",
}


def hero(t, m, _):
    rnd = random.Random(94)
    w, h = (420, 304) if m else (860, 420)
    pitch = 6.7 if m else 13.6
    size = pitch * .84
    left, top = (12, 40) if m else (20, 52)
    out = ""

    # Raw data that never made it into the name keeps drifting around it.
    for _i in range(26 if m else 60):
        s = rnd.uniform(2, 4 if m else 6)
        x, y = rnd.uniform(4, w - 8), rnd.uniform(4, h - 8)
        if y > top + pitch * 14 and x < w * .8:  # keep the text readable
            y = rnd.uniform(4, top + pitch * 6)
            x = rnd.uniform(w * .62, w - 8)
        out += (f'<rect class="dust" x="{x:.0f}" y="{y:.0f}" width="{s:.1f}" height="{s:.1f}" rx="1" '
                f'fill="{t["bronze"]}" style="--x:{rnd.uniform(-30, 30):.0f}px;--y:{rnd.uniform(-22, 14):.0f}px;'
                f'animation-duration:{rnd.uniform(7, 15):.1f}s;animation-delay:-{rnd.uniform(0, 14):.1f}s"/>')

    for row, (word, tones) in enumerate((("ACHRAF", ("gold", "gold", "gold2", "gold3")),
                                         ("ABDELKEBIR", ("silver", "silver", "silver2", "silver3")))):
        col = 0
        for letter in word:
            bits = GLYPHS[letter].split()
            for c in range(len(bits[0])):
                x, cells = left + (col + c) * pitch, ""
                for r in range(7):
                    if bits[r][c] == "0":
                        continue
                    y = top + row * pitch * 8.6 + r * pitch
                    cells += (f'<rect class="px" x="{x:.1f}" y="{y:.1f}" width="{size:.1f}" height="{size:.1f}" rx="{size * .22:.1f}" fill="{t[rnd.choice(tones)]}" '
                              f'style="--x:{rnd.uniform(-20, w + 10) - x:.0f}px;--y:{rnd.uniform(-10, h) - y:.0f}px;--r:{rnd.randint(-260, 260)}deg;'
                              f'animation-delay:{(col + c) * .013 + rnd.uniform(0, .35):.2f}s"/>')
                out += f'<g class="wave" style="animation-delay:{4.5 + (col + c) * .045 + row * .25:.2f}s">{cells}</g>'
            col += len(bits[0]) + 1

    y = top + pitch * 15.6 + (34 if m else 48)
    fs = 13.5 if m else 23
    x = left
    for i, (role, width) in enumerate((("Data Engineer", 6.75), ("BI Engineer", 5.6), ("Data Analyst", 6.1), ("Data Scientist", 6.75))):
        delay = 2.4 + i * .18
        out += (f'<g class="rise" style="animation-delay:{delay:.2f}s">{text(x, y, role, fs, "b")}'
                f'<rect class="bar" x="{x}" y="{y + fs * .5:.1f}" width="{width * fs * .93:.0f}" height="{2 if m else 3}" rx="1.5" fill="{t["gold"]}" style="animation-delay:{4 + i * 2}s"/></g>')
        x += width * fs + (12 if m else 34)
    fs2 = 13 if m else 16
    y += 38 if m else 46
    lines = ["I turn raw data into decisions."]
    lines += ["Computer engineer from ESI Algiers,", "now a student at Polytech Lyon."] if m else [
        "Computer engineer from ESI Algiers, now a student at Polytech Lyon."]
    for i, line in enumerate(lines):
        out += text(left, y + i * fs2 * 1.6, line, fs2, "rise " + ("s" if i == 0 else "m"), extra=f'style="animation-delay:{3 + i * .15:.2f}s"')
    css = f'''
.px,.dust{{transform-box:fill-box;transform-origin:center}}
.px{{animation:land 3s cubic-bezier(.6,0,.15,1) both}}
@keyframes land{{0%{{transform:translate(var(--x),var(--y)) rotate(var(--r)) scale(.2);fill:{t["bronze"]};opacity:0}}
18%{{opacity:1}}38%{{transform:translate(calc(var(--x)*.9),calc(var(--y)*.86)) rotate(calc(var(--r)*.6)) scale(.62);fill:{t["bronze"]}}}
72%{{fill:{t["silver"]}}}}}
.wave{{animation:wave 8s ease-in-out infinite}}
@keyframes wave{{0%,9%,100%{{transform:none}}4%{{transform:translateY({-5 if m else -11}px)}}}}
.dust{{opacity:.45;animation:drift 10s ease-in-out infinite alternate}}
@keyframes drift{{from{{transform:translate(var(--x),var(--y)) rotate(-60deg);opacity:.12}}to{{transform:none;opacity:.6}}}}
.bar{{transform-box:fill-box;transform-origin:left;animation:bar 8s ease-in-out infinite backwards}}
@keyframes bar{{0%{{transform:scaleX(0)}}12%,34%{{transform:scaleX(1);transform-origin:left}}35%{{transform-origin:right}}46%,100%{{transform:scaleX(0);transform-origin:right}}}}'''
    return svg(w, h, t, "Achraf Abdelkebir. Data Engineer, BI Engineer, Data Analyst, Data Scientist. I turn raw data into decisions.", out, css)


# ---------------------------------------------------------------- 2. LOGIQ

def logiq(t, m, _):
    w, h = (420, 700) if m else (860, 430)
    out = text(12 if m else 20, 34, "LOGIQ", 26 if m else 30, "b")
    sub = ["The decision platform I built for", "Yalidine Express, from source to dashboard"]
    if m:
        out += text(12, 58, sub[0], 14, "m") + text(12, 77, sub[1], 14, "m")
    else:
        out += text(130, 33, " ".join(sub), 16, "m")

    def node(x, y, nw, nh, title, note, color, delay):
        g = rect(x, y, nw, nh, 10, t["card"], t["line"]) + rect(x, y + 12, 3, nh - 24, 1.5, color)
        g += text(x + 16, y + (24 if note else nh / 2 + 5), title, 15, "s")
        for i, line in enumerate(note):
            g += text(x + 16, y + 43 + i * 17, line, 12.5, "m")
        return f'<g class="rise" style="animation-delay:{delay}s">{g}</g>'

    if m:
        src = [(12, 100, 190, 58), (218, 100, 190, 58)]
        etl, dwh = (85, 210, 250, 78), (85, 345, 250, 150)
        outs = [(12, 560, 126, 62), (147, 560, 126, 62), (282, 560, 126, 62)]
        mid = lambda b: (b[0] + b[2] / 2, b[1])
        end = lambda b: (b[0] + b[2] / 2, b[1] + b[3])
        curve = lambda a, b: f"M{a[0]:g} {a[1]:g}C{a[0]:g} {(a[1] + b[1]) / 2:g} {b[0]:g} {(a[1] + b[1]) / 2:g} {b[0]:g} {b[1]:g}"
    else:
        src = [(20, 105, 176, 62), (20, 245, 176, 62)]
        etl, dwh = (258, 160, 172, 94), (486, 118, 150, 178)
        outs = [(694, 82, 146, 62), (694, 176, 146, 62), (694, 270, 146, 62)]
        mid = lambda b: (b[0], b[1] + b[3] / 2)
        end = lambda b: (b[0] + b[2], b[1] + b[3] / 2)
        curve = lambda a, b: f"M{a[0]:g} {a[1]:g}C{(a[0] + b[0]) / 2:g} {a[1]:g} {(a[0] + b[0]) / 2:g} {b[1]:g} {b[0]:g} {b[1]:g}"
    links = [(curve(end(s), mid(etl)), "bronze", 2.6, 5) for s in src]
    links += [(curve(end(etl), mid(dwh)), "silver", 1.5, 5)]
    links += [(curve(end(dwh), mid(o)), "gold", 2.4, 4) for o in outs]
    for i, (p, color, dur, n) in enumerate(links):
        out += f'<path d="{p}" fill="none" stroke="{t["line"]}" stroke-width="2"/>' + packets(p, t[color], dur, n, 7, i * .37)

    out += node(*src[0], "Parcel delivery", ["operational API"], t["bronze"], .1)
    out += node(*src[1], "Dedicated transport", ["operational API"], t["bronze"], .2)
    out += node(*etl, "Dagster ETL", ["incremental, tested,", "refreshed every night"], t["silver"], .4)

    # The warehouse: one bar per dimension around seven facts.
    x, y, nw, nh = dwh
    g = rect(x, y, nw, nh, 10, t["card"], t["line"]) + text(x + 16, y + 26, "Data warehouse", 15, "s")
    cols = 16 if m else 9
    cell = (nw - 32) / cols
    for i in range(62):
        cx, cy = x + 16 + (i % cols) * cell, y + 40 + (i // cols) * cell
        color = t["gold"] if i < 7 else t["silver"]
        g += rect(cx, cy, cell - 3, cell - 3, 2, color, extra=f'class="blk" style="animation-delay:{.8 + i * .035:.2f}s,{4 + (i * 37 % 62) * .13:.2f}s"')
    g += text(x + 16, y + nh - 13, "7 facts, 55 dimensions", 11.5 if not m else 13, "m")
    out += f'<g class="rise" style="animation-delay:.6s">{g}</g>'

    labels = [("30 KPIs", "drill-down"), ("Alerts", "app and email"), ("AI assistant", "plain questions")]
    for i, (o, (title, note)) in enumerate(zip(outs, labels)):
        out += node(*o, title, [note], t["gold"], .9 + i * .12)
    if not m:
        ox, oy = outs[0][0] + 96, outs[0][1] + 32
        for i, b in enumerate((9, 15, 12, 22)):
            out += rect(ox + i * 10, oy - b, 7, b, 1.5, t["gold"], extra=f'class="kpi" style="animation-delay:-{i * .7}s"')
        out += f'<circle class="ping" cx="{outs[1][0] + 126}" cy="{outs[1][1] + 19}" r="5" fill="{t["bronze"]}"/>'

    facts = [("~13 M", "parcels"), ("~30.5 M", "events"), ("0", "integrity violations")]
    fy = 668 if m else 392
    fx = 12 if m else 20
    for i, (big, small) in enumerate(facts):
        bw = len(big) * (10.5 if m else 14) + (4 if m else 8)
        out += (f'<text x="{fx}" y="{fy}"><tspan font-size="{18 if m else 26}" class="b" style="fill:{t["gold"]}">{big}</tspan>'
                f'<tspan dx="{5 if m else 8}" font-size="{12.5 if m else 15}" class="m">{small}</tspan></text>')
        fx += bw + len(small) * (7 if m else 8) + (12 if m else 26)
    note = "Validated on a synthetic production-scale dataset"
    out += text(12 if m else 20, fy + 22, note, 12.5, "m")
    css = f'''
.blk{{transform-box:fill-box;transform-origin:center;animation:pop .5s {EASE} backwards,blink 8s ease-in-out infinite}}
@keyframes pop{{from{{transform:scale(0)}}}}@keyframes blink{{0%,8%,100%{{opacity:1}}4%{{opacity:.35}}}}
.kpi{{transform-box:fill-box;transform-origin:bottom;animation:kpi 2.8s ease-in-out infinite alternate}}@keyframes kpi{{from{{transform:scaleY(.4)}}}}
.ping{{transform-box:fill-box;transform-origin:center;animation:ping 1.6s ease-in-out infinite}}@keyframes ping{{50%{{transform:scale(1.5);opacity:.5}}}}'''
    return svg(w, h, t, "LOGIQ: two operational APIs feed a nightly Dagster ETL, a PostgreSQL warehouse with 7 facts and 55 dimensions, then 30 KPIs, alerts and an AI assistant.", out, css)


# ---------------------------------------------------------------- 3. Activity

def city(t, m, d):
    """One tower per week, one row per year: the latest year stands at the back."""
    w, h = (420, 484) if m else (860, 560)
    years = sorted({date.year for date in d["days"]}, reverse=True)
    week = collections.Counter()
    for date, n in d["days"].items():
        week[date.year, min((date.timetuple().tm_yday - 1) // 7, 51)] += n
    a = (w - (24 if m else 40)) / (52 + len(years))
    b = a * .46
    ox, oy = (12 if m else 20) + len(years) * a, 186 if m else 92
    peak, tall, k = max(max(week.values()), 1), 60 if m else 104, .86
    flat, towers = "", ""
    this_week = (d["today"].timetuple().tm_yday - 1) // 7

    def top(x, y, z):
        return f"M{x:.1f} {y - z:.1f}l{a * k:.1f} {b * k:.1f}l{-a * k:.1f} {b * k:.1f}l{-a * k:.1f} {-b * k:.1f}z"

    for wk in range(52):
        for row, year in enumerate(years):
            if year == d["today"].year and wk > this_week:
                continue
            n = week[year, wk]
            x, y = ox + (wk - row) * a, oy + (wk + row) * b
            if not n:
                flat += top(x, y, 0)
                continue
            level = math.sqrt(n / peak)
            z = 5 + level * tall
            color = t["bronze"] if level < .3 else t["silver"] if level < .5 else t["gold"]
            delay = f"{.2 + wk * .03 + row * .08:.2f}s"
            sides = (f'<path d="M{x - a * k:.1f} {y + b * k - z:.1f}l{a * k:.1f} {b * k:.1f}v{z:.1f}l{-a * k:.1f} {-b * k:.1f}z" fill="{shade(color, t["shade"][0])}"/>'
                     f'<path d="M{x + a * k:.1f} {y + b * k - z:.1f}l{-a * k:.1f} {b * k:.1f}v{z:.1f}l{a * k:.1f} {-b * k:.1f}z" fill="{shade(color, t["shade"][1])}"/>')
            towers += (f'<g class="side" style="animation-delay:{delay}">{sides}</g>'
                       f'<g class="roof" style="--z:{z:.1f}px;animation-delay:{delay}"><path d="{top(x, y, z)}" fill="{color}"/>'
                       f'<path class="scan" d="{top(x, y, z)}" fill="#fff" opacity="0" style="animation-delay:{3 + wk * .06:.2f}s"/></g>')
    out = f'<path d="{flat}" fill="{t["tile"]}"/>' + towers

    stats = [(d["total"], "contributions since 2022"), (d["year"], "in the last 12 months"),
             (d["merged"], "merged pull requests"), (d["streak"], "days, longest streak")]
    if m:
        spots = [(12, 44, 38), (218, 44, 38), (12, 112, 38), (218, 112, 38)]
    else:
        spots = [(510, 50, 50), (694, 50, 50), (20, 360, 50), (210, 360, 50)]
    for (value, label), (x, y, s) in zip(stats, spots):
        out += counter(x, y, value, s, t["ink"]) + text(x, y + (20 if m else 24), label, 13 if m else 14, "m")

    if not m:
        out += text(20, 428, "Each tower is one week, private work included.", 14, "m")
        out += text(20, 449, f"One row per year, from {years[-1]} in front to {years[0]} at the back.", 14, "m")

    # Main language of each public repository.
    top5 = d["langs"].most_common(5)
    total = sum(d["langs"].values())
    top5.append(("Other", total - sum(n for _, n in top5)))
    colors = [t["gold"], t["silver"], t["bronze"], t["gold3"], t["silver3"], t["line"]]
    x0, bw, by = (12, w - 24, h - 86) if m else (20, w - 40, h - 62)
    out += text(x0, by - 14, f"Main language of my {d['repos']} public repositories", 14, "s")
    x = x0
    bars = ""
    for i, ((name, n), color) in enumerate(zip(top5, colors)):
        seg = bw * n / total
        bars += rect(x, by, max(seg - 3, 1), 12, 3, color)
        x += seg
        lx = x0 + (i % 3) * 135 if m else x0 + i * 138
        ly = by + 36 + (i // 3) * 22 if m else by + 38
        out += rect(lx, ly - 10, 10, 10, 2.5, color) + text(lx + 16, ly, f"{name.replace('Jupyter Notebook', 'Jupyter')} {n}", 13, "m")
    out += f'<g class="fill">{bars}</g>'
    css = REEL + f'''
.side{{transform-box:fill-box;transform-origin:bottom;animation:grow 1.1s {EASE} backwards}}@keyframes grow{{from{{transform:scaleY(0)}}}}
.roof{{animation:roof 1.1s {EASE} backwards}}@keyframes roof{{from{{transform:translateY(var(--z))}}}}
.scan{{animation:scan 7s linear infinite}}@keyframes scan{{0%,8%,100%{{opacity:0}}3%{{opacity:.6}}}}
.fill{{transform-box:fill-box;transform-origin:left;animation:fill 1.6s {EASE} .4s backwards}}@keyframes fill{{from{{transform:scaleX(0)}}}}'''
    return svg(w, h, t, f"GitHub activity: {d['total']} contributions since 2022, {d['year']} in the last 12 months, {d['merged']} merged pull requests, longest streak {d['streak']} days.", out, css)


# ---------------------------------------------------------------- 4. Skills

DIMS = [("dim_warehouse", ["PostgreSQL, Oracle", "Star, snowflake", "Data Vault, SCD"]),
        ("dim_pipeline", ["Dagster, Talend", "Pentaho, Alteryx", "Spark"]),
        ("dim_bi", ["Power BI, DAX", "Power Query (M)", "Tableau, Excel"]),
        ("dim_ml", ["Python, pandas, R", "PyTorch, scikit-learn", "LLM, RAG"]),
        ("dim_software", ["TypeScript, Next.js", "Django, Express", "Redis, Socket.IO"]),
        ("dim_ops", ["Docker, Nginx", "GitHub Actions", "Linux, Bash"])]


def schema(t, m, _):
    w, h = (420, 534) if m else (860, 470)
    tw, th = (180, 122) if m else (212, 128)
    if m:
        fact = (110, 278, 200, 104)
        pos = [(12, 4), (228, 4), (12, 138), (228, 138), (12, 402), (228, 402)]
    else:
        fact = (320, 146, 220, 178)
        pos = [(20, 14), (20, 171), (20, 328), (628, 14), (628, 171), (628, 328)]
    cx, cy = fact[0] + fact[2] / 2, fact[1] + fact[3] / 2
    lines, tables = "", ""
    for i, ((name, rows), (x, y)) in enumerate(zip(DIMS, pos)):
        if m:
            left, upper = x < 200, y < 300
            gx = 201 if left else 219
            sy, ty = y + th / 2, fact[1] if upper else fact[1] + fact[3]
            sx = x + tw if left else x
            path = f"M{sx} {sy:g}H{gx}V{ty:g}"
        else:
            left = x < 300
            sx, tx = (x + tw, fact[0]) if left else (x, fact[0] + fact[2])
            sy, ty = y + th / 2, cy + (i % 3 - 1) * 44
            mx = (sx + tx) / 2
            path = f"M{sx} {sy:g}C{mx} {sy:g} {mx} {ty:g} {tx} {ty:g}"
        lines += f'<path class="draw" pathLength="1" d="{path}" fill="none" stroke="{t["silver3"]}" stroke-width="1.6" style="animation-delay:{.5 + i * .12:.2f}s"/>'
        lines += packets(path, t["gold"], 3, 2, 7, i * .5)
        g = rect(x, y, tw, th, 10, t["card"], t["line"])
        g += f'<path d="M{x} {y + 34}V{y + 10}a10 10 0 0 1 10-10h{tw - 20}a10 10 0 0 1 10 10v24z" fill="{t["silver"]}" fill-opacity=".2"/>'
        g += text(x + 14, y + 22, name, 14.5, "b")
        for r, row in enumerate(rows):
            g += text(x + 14, y + 56 + r * (24 if m else 26), row, 13.5 if m else 15, "rise", extra=f'style="animation-delay:{.7 + i * .12 + r * .1:.2f}s"')
        tables += f'<g class="rise" style="animation-delay:{i * .12:.2f}s">{g}</g>'
    x, y, fw, fh = fact
    g = f'<rect class="halo" x="{x - 6}" y="{y - 6}" width="{fw + 12}" height="{fh + 12}" rx="17" fill="none" stroke="{t["gold"]}" stroke-width="2"/>'
    g += rect(x, y, fw, fh, 12, t["gold"])
    dark = 'style="fill:#1f1600"'
    body = ["Turn raw data", "into decisions"] if m else ["Turn raw data", "into decisions", "", "Arabic, French, English"]
    g += text(cx, y + (36 if m else 40), "fact_achraf", 21 if m else 25, "b", "middle", dark)
    for i, line in enumerate(body):
        g += text(cx, y + (62 if m else 74) + i * (21 if m else 23), line, 15 if i < 2 else 14, "", "middle", dark)
    css = f'''
.draw{{stroke-dasharray:1;animation:draw 1.2s ease-out backwards}}@keyframes draw{{from{{stroke-dashoffset:1}}}}
.halo{{transform-box:fill-box;transform-origin:center;animation:halo 3s ease-out infinite}}@keyframes halo{{from{{transform:scale(.97);opacity:.9}}to{{transform:scale(1.09,1.12);opacity:0}}}}'''
    label = "My skills as a star schema. " + ". ".join(n[4:] + ": " + ", ".join(r) for n, r in DIMS)
    return svg(w, h, t, label, lines + tables + g, css)


# ---------------------------------------------------------------- 5. Project cards

def card(t, title, lines, art, css, label):
    body = rect(.75, .75, 408.5, 248.5, 14, t["card"], t["line"], 'stroke-width="1.5"') + art
    body += text(22, 186, title, 20, "b")
    for i, line in enumerate(lines):
        body += text(22, 210 + i * 20, line, 14, "m")
    return svg(410, 250, t, label, body, css)


def bacstage(t):
    rnd = random.Random(7)
    art = ""
    # Videos on the left are ranked by predicted engagement on the right.
    for i in range(24):
        x, bar = 24 + i * 15.2, 14 + 98 * (i / 23) ** 1.7
        art += rect(x, 144 - bar, 10, bar, 3, t["gold"] if i > 18 else t["silver"] if i > 9 else t["bronze"],
                    extra=f'class="b1" style="--s:{rnd.uniform(12, 105) / bar:.2f};"')
    art += f'<g class="play"><circle cx="58" cy="52" r="25" fill="{t["gold"]}"/><path d="M51 40l20 12-20 12z" fill="#1f1600"/></g>'
    css = '''.b1{transform-box:fill-box;transform-origin:bottom;animation:sort 7s cubic-bezier(.7,0,.2,1) infinite}
@keyframes sort{0%,12%{transform:scaleY(var(--s))}38%,88%{transform:none}100%{transform:scaleY(var(--s))}}
.play{transform-box:fill-box;transform-origin:center;animation:beat 3.5s ease-in-out infinite}@keyframes beat{50%{transform:scale(1.09)}}'''
    return card(t, "BacStage", ["Predicts engagement of 10,000 course videos.", "Best capstone, Samsung Innovation Campus"], art, css,
                "BacStage: predicts the engagement of about 10,000 course videos. Best capstone project, Samsung Innovation Campus.")


def woms(t):
    art = '<clipPath id="k"><rect x="2" y="2" width="406" height="152" rx="13"/></clipPath><g clip-path="url(#k)">'
    for i in range(9):
        r = 18 + i * 21
        art += f'<ellipse class="topo" cx="{150 + i * 7}" cy="{84 - i * 2}" rx="{r * 1.35:.0f}" ry="{r * .72:.0f}" fill="none" stroke="{t["silver3"]}" stroke-opacity=".5" style="animation-delay:{i * .12:.2f}s" transform="rotate(-9 150 84)"/>'
    for i, (x, y, c) in enumerate(((96, 62, "gold"), (168, 96, "gold"), (236, 50, "bronze"), (310, 104, "gold"), (352, 46, "gold"))):
        art += (f'<circle class="sonar" cx="{x}" cy="{y}" r="24" fill="none" stroke="{t[c]}" stroke-width="2" style="animation-delay:-{i * .7:.1f}s"/>'
                f'<circle cx="{x}" cy="{y}" r="6" fill="{t[c]}"/>')
    art += "</g>"
    css = '''.sonar{transform-box:fill-box;transform-origin:center;animation:sonar 3s ease-out infinite}@keyframes sonar{from{transform:scale(.2);opacity:1}to{transform:scale(1.3);opacity:0}}
.topo{animation:topo 6s ease-in-out infinite}@keyframes topo{50%{stroke-opacity:1}}'''
    return card(t, "WOMS", ["Oil well maps, analytics and live incident", "alerts, for Sonatrach"], art, css,
                "WOMS: oil well maps, analytics and live incident alerts, for Sonatrach.")


def welllog(t):
    def curve(phase, base, i0, i1):
        pts = []
        for i in range(i0, i1 + 1):
            y = base + 15 * math.sin(i * .21 + phase) + 9 * math.sin(i * .53 + phase * 2) + 4 * math.sin(i * 1.3)
            pts.append(f"{22 + i * 3.66:.1f} {y:.1f}")
        return "M" + "L".join(pts)
    art = "".join(f'<path d="M{22 + i * 61} 20V148" stroke="{t["line"]}"/>' for i in range(7))
    art += f'<path d="{curve(0, 52, 0, 100)}" fill="none" stroke="{t["silver"]}" stroke-width="2.5"/>'
    art += f'<path d="{curve(1.7, 112, 0, 34)}{curve(1.7, 112, 70, 100)}" fill="none" stroke="{t["bronze"]}" stroke-width="2.5"/>'
    gap = curve(1.7, 112, 34, 70)
    art += f'<path d="{gap}" fill="none" stroke="{t["mute"]}" stroke-width="1.5" stroke-dasharray="2 6"/>'
    art += f'<path class="mend" pathLength="1" d="{gap}" fill="none" stroke="{t["gold"]}" stroke-width="4" stroke-linecap="round"/>'
    css = '''.mend{stroke-dasharray:1 2;animation:mend 6s ease-in-out infinite}@keyframes mend{0%,8%{stroke-dashoffset:1.05;opacity:1}50%,88%{stroke-dashoffset:0;opacity:1}98%{stroke-dashoffset:0;opacity:0}100%{stroke-dashoffset:1.05;opacity:0}}'''
    return card(t, "Well log reconstruction", ["Six models compared to rebuild missing curves.", "The best one runs in a Streamlit app"], art, css,
                "Well log reconstruction at Sonatrach: six models compared to rebuild missing curves, the best one deployed in a Streamlit app.")


def charity(t):
    heart = ["0110110", "1111111", "1111111", "0111110", "0011100", "0001000"]
    art, s = "", 18
    for r, row in enumerate(heart):
        for c, bit in enumerate(row):
            if bit == "1":
                dist = math.hypot(c - 3, r - 2)
                tone = t["gold2"] if (c, r) in ((1, 1), (2, 1)) else t["gold"] if dist < 2.3 else t["bronze"]
                art += rect(142 + c * s, 28 + r * s, s - 3, s - 3, 4, tone, extra=f'class="hp" style="animation-delay:{dist * .09:.2f}s"')
    rnd = random.Random(3)
    for i in range(14):
        side = rnd.choice((rnd.uniform(24, 118), rnd.uniform(290, 384)))
        art += rect(side, rnd.uniform(60, 140), 7, 7, 2, t["silver"], extra=f'class="up" style="animation-delay:-{rnd.uniform(0, 5):.1f}s"')
    css = '''.hp{transform-box:fill-box;transform-origin:center;animation:hb 1.9s ease-in-out infinite}@keyframes hb{0%,36%,100%{transform:none}10%{transform:scale(1.22)}20%{transform:scale(.95)}28%{transform:scale(1.1)}}
.up{animation:up 5s linear infinite}@keyframes up{from{transform:translateY(30px);opacity:0}30%{opacity:.8}to{transform:translateY(-70px);opacity:0}}'''
    return card(t, "Cœur Espoir", ["Open-source website for charities: donations,", "volunteers, stock and public impact figures"], art, css,
                "Cœur Espoir: an open-source website for charities with donations, volunteers, stock and public impact figures.")


# ---------------------------------------------------------------- 6. Path

# lane, date, title, details (newest first, like git log)
PATH = [
    (0, "Sep 2026", "Polytech Lyon", "engineering school, student"),
    (0, "Jun 2026", "ESI Algiers", "computer engineering degree, with honours"),
    (2, "Jan 2026", "Code213", "Data Science and BI coach"),
    (2, "Dec 2025", "Sonatrach", "data scientist intern"),
    (2, "Oct 2025", "Samsung Innovation Campus", "AI intern, best capstone project"),
    (1, "Sep 2025", "LOGIQ", "data and BI engineer, for Yalidine Express"),
    (1, "Oct 2024", "Ourquilane, Yalidine group", "software engineer and data analyst"),
    (1, "Jul 2024", "Ourquilane, Yalidine group", "software engineering intern"),
    (3, "Jan 2022", "Scientific Club of ESI", "from member to vice president"),
    (0, "Sep 2021", "ESI Algiers", "first day of computer science"),
]


def journey(t, m, _):
    rh, gap, x0, y0 = (52, 21, 24, 84) if m else (46, 28, 36, 88)
    w, h = 420 if m else 860, y0 + rh * len(PATH) - 14
    colors = [t["gold"], t["silver"], t["bronze"], t["silver3"]]

    def at(lane, row):
        return x0 + lane * gap, y0 + row * rh

    def branch(lane, fork, first, merge):
        """Leaves main at row `fork`, runs up its lane and merges back at row `merge`."""
        (ax, ay), (bx, by), (cx, cy) = at(0, fork), at(lane, first), at(0, merge)
        return (f"M{ax} {ay}C{ax} {ay - rh * .6:.0f} {bx} {ay - rh * .3:.0f} {bx} {ay - rh * .9:.0f}V{cy + rh * .9:.0f}"
                f"C{bx} {cy + rh * .3:.0f} {cx} {cy + rh * .6:.0f} {cx} {cy}")

    x, top = at(0, 0)
    lanes = [(f"M{x} {at(0, 9)[1]}V{top}", 0, 0), (branch(3, 9, 8, 1), 3, .3), (branch(1, 8, 7, 1), 1, .7), (branch(2, 5, 4, 1), 2, 1.3)]
    out = text(12 if m else 20, 34, "My path, as a git log", 22 if m else 26, "b")
    for i, (d, lane, delay) in enumerate(lanes[::-1]):
        out += f'<path class="draw" pathLength="1" d="{d}" fill="none" stroke="{colors[lane]}" stroke-width="3" stroke-linecap="round" style="animation-delay:{delay}s"/>'
        out += packets(d, t["ink"], 7 - lane, 2, 6, i * .8)
    tx = x0 + 3 * gap + (24 if m else 34)
    for row, (lane, date, title, details) in enumerate(PATH):
        cx, cy = at(lane, row)
        delay = f'style="animation-delay:{.3 + (len(PATH) - row) * .16:.2f}s"'
        if row == 0:
            out += f'<circle class="head" cx="{cx}" cy="{cy}" r="11" fill="none" stroke="{t["gold"]}" stroke-width="2"/>'
        out += f'<circle class="dot" cx="{cx}" cy="{cy}" r="7" fill="{t["card"]}" stroke="{colors[lane]}" stroke-width="3.5" {delay}/>'
        if m:
            out += f'<g class="rise" {delay}>{text(tx, cy - 2, title, 15, "s")}{text(tx, cy + 16, f"{date}, {details}", 12.5, "m")}</g>'
        else:
            out += (f'<g class="rise" {delay}>{text(tx, cy + 5, date, 14, "m")}<text x="{tx + 84}" y="{cy + 5}"><tspan font-size="16.5" class="s">{title}</tspan>'
                    f'<tspan dx="12" font-size="15" class="m">{details}</tspan></text></g>')
    css = f"""
.draw{{stroke-dasharray:1;animation:draw 2.2s ease-in-out backwards}}@keyframes draw{{from{{stroke-dashoffset:1}}}}
.dot,.head{{transform-box:fill-box;transform-origin:center}}
.dot{{animation:pop .6s {EASE} backwards}}@keyframes pop{{from{{transform:scale(0)}}}}
.head{{animation:head 2.2s ease-out infinite}}@keyframes head{{from{{transform:scale(.6);opacity:1}}to{{transform:scale(1.7);opacity:0}}}}"""
    return svg(w, h, t, "My path. " + ". ".join(f"{d}: {a}, {b}" for _, d, a, b in PATH), out, css)


# ---------------------------------------------------------------- 7. Rotating sphere

TOOLS = ("Python SQL R Java Kotlin TypeScript JavaScript PostgreSQL MySQL Oracle MongoDB Redis Dagster Talend Pentaho Alteryx Spark "
         "Power_BI DAX Tableau Excel Streamlit Plotly PyTorch TensorFlow scikit-learn Hugging_Face pandas RAG Django Next.js Express "
         "Angular Prisma Docker Nginx Git Linux").split()


def sphere(t):
    """A real 3D rotation made of two cosine movements, a quarter turn apart."""
    size, radius, turn, tilt = 410, 150, 26, .3
    out = ""
    for i, k in enumerate((-.75, -.4, 0, .4, .75)):
        ry = radius * math.sqrt(1 - k * k)
        out += (f'<ellipse cx="205" cy="{205 + k * radius * math.cos(tilt):.0f}" rx="{ry:.0f}" ry="{ry * math.sin(tilt):.0f}" fill="none" stroke="{t["line"]}" '
                f'stroke-dasharray="2 7" stroke-linecap="round" stroke-width="2" class="lat"/>')
    for i, name in enumerate(TOOLS):
        v = 1 - 2 * (i + .5) / len(TOOLS)
        ring, phase = math.sqrt(1 - v * v), (i * .381966) % 1
        rx, dy = radius * ring, radius * ring * math.sin(tilt)
        a, b = -turn * phase, -turn * ((phase + .25) % 1)
        now_x, now_z = -math.cos(phase * 2 * math.pi), -math.cos((phase + .25) * 2 * math.pi)
        color = t[("gold", "silver", "bronze")[i % 3]]
        out += (f'<g transform="translate(205 {205 - v * radius * math.cos(tilt) + 5:.0f})"><g class="sx" style="--r:{rx:.0f}px;--n:{now_x * rx:.0f}px;animation-delay:{a:.2f}s">'
                f'<g class="sz" style="--d:{dy:.0f}px;--m:{now_z * dy:.0f}px;--o:{.6 + now_z * .4:.2f};animation-delay:{b:.2f}s">'
                f'<text class="s" font-size="16" text-anchor="middle" style="fill:{color}">{name.replace("_", " ")}</text></g></g></g>')
    css = f"""
.sx{{transform:translateX(var(--n));animation:sx {turn / 2}s cubic-bezier(.364,0,.636,1) infinite alternate}}
@keyframes sx{{from{{transform:translateX(calc(var(--r)*-1))}}to{{transform:translateX(var(--r))}}}}
.sz{{transform:translateY(var(--m));opacity:var(--o);animation:sz {turn / 2}s cubic-bezier(.364,0,.636,1) infinite alternate}}
@keyframes sz{{from{{transform:translateY(calc(var(--d)*-1)) scale(.55);opacity:.16}}to{{transform:translateY(var(--d)) scale(1.2);opacity:1}}}}
.lat{{animation:lat 3s linear infinite}}@keyframes lat{{to{{stroke-dashoffset:-18}}}}"""
    frame = rect(.75, .75, size - 1.5, size - 1.5, 14, t["card"], t["line"], 'stroke-width="1.5"')
    return svg(size, size, t, "The tools I use: " + ", ".join(TOOLS).replace("_", " "), frame + out, css)


# ---------------------------------------------------------------- 8. Year ring

def ring(t, d):
    size, c, inner = 410, 205, 84
    days = [d["today"] - dt.timedelta(days=364 - i) for i in range(365)]
    counts = [d["days"].get(day, 0) for day in days]
    peak, active = max(max(counts), 1), sum(n > 0 for n in counts)
    out = ""
    for i, (day, n) in enumerate(zip(days, counts)):
        angle = i / 365 * 360
        level = (n / peak) ** .45
        length = 3 + level * 78 if n else 2
        color = t["line"] if not n else t["bronze"] if level < .34 else t["silver"] if level < .52 else t["gold"]
        out += (f'<g transform="rotate({angle:.2f} {c} {c})"><rect class="ray" x="{c - 1:.0f}" y="{c - inner - length:.1f}" width="2.3" height="{length:.1f}" rx="1.1" fill="{color}" '
                f'style="animation-delay:{.2 + i * .004:.2f}s,{3 + i * 9 / 365:.2f}s"/></g>')
        if day.day == 1:
            a = math.radians(angle + 13)
            out += text(c + 184 * math.sin(a), c - 184 * math.cos(a) + 4, day.strftime("%b"), 12.5, "m", "middle")
    out += f'<g class="hand"><path d="M{c} {c - inner + 6}V{c - inner - 84}" stroke="{t["ink"]}" stroke-width="2" stroke-linecap="round"/><circle cx="{c}" cy="{c - inner + 6}" r="4" fill="{t["ink"]}"/></g>'
    width = len(str(active)) * 58 * .6
    out += counter(c - width / 2, c + 8, active, 58, t["ink"])
    out += text(c, c + 34, "active days", 15, "s", "middle") + text(c, c + 54, "in the last year", 13, "m", "middle")
    css = REEL + f"""
.ray{{transform-box:fill-box;transform-origin:bottom;animation:ray .9s {EASE} backwards,ping 9s linear infinite}}
@keyframes ray{{from{{transform:scaleY(0)}}}}@keyframes ping{{0%{{transform:scaleY(1.18)}}5%,100%{{transform:none}}}}
.hand{{transform-origin:{c}px {c}px;animation:hand 9s linear 3s infinite}}@keyframes hand{{to{{transform:rotate(360deg)}}}}"""
    frame = rect(.75, .75, size - 1.5, size - 1.5, 14, t["card"], t["line"], 'stroke-width="1.5"')
    return svg(size, size, t, f"My last year as a ring, one ray per day: {active} active days.", frame + out, css)


# ---------------------------------------------------------------- 9. Breakout

def breakout(t, m, d):
    """Plays a real game on the last year of contributions, then draws the recording."""
    rnd = random.Random(94)
    w, h, weeks = (420, 330, 26) if m else (860, 370, 53)
    cell = (w - (24 if m else 40)) / weeks
    left, top, gapless = 12 if m else 20, 62, cell - (2.5 if m else 3)
    floor, r, speed = h - 26, 5 if m else 6, 520 if m else 760
    paddle_w = 62 if m else 92
    sunday = d["today"] - dt.timedelta(days=(d["today"].weekday() + 1) % 7)
    start = sunday - dt.timedelta(weeks=weeks - 1)
    grid = {(c, k): d["days"].get(start + dt.timedelta(days=c * 7 + k), 0) for c in range(weeks) for k in range(7)
            if start + dt.timedelta(days=c * 7 + k) <= d["today"]}
    bricks = {key for key, n in grid.items() if n}
    peak = max(max(grid.values()), 1)

    def centre(key):
        return left + key[0] * cell + gapless / 2, top + key[1] * cell + gapless / 2

    balls = [dict(x=w * f, y=floor - 40 - i * 70, vx=0, vy=speed, log=[]) for i, f in enumerate((.3, .5, .7))]
    for b in balls:
        b["log"].append((0, b["x"], b["y"]))
    hits, catches, now, step = {}, [(0, w / 2)], 0.0, 1 / 400
    while bricks and now < 70:
        now += step
        for b in balls:
            b["x"] += b["vx"] * step
            b["y"] += b["vy"] * step
            turned = False
            if (b["x"] < r and b["vx"] < 0) or (b["x"] > w - r and b["vx"] > 0):
                b["vx"], turned = -b["vx"], True
            if b["y"] < top - 14 and b["vy"] < 0:
                b["vy"], turned = -b["vy"], True
            if b["y"] > floor - r and b["vy"] > 0:
                near = sorted(bricks, key=lambda q: abs(centre(q)[0] - b["x"]))[:max(12, len(bricks) // 3)]
                tx, ty = centre(rnd.choice(near)) if near else (w / 2, top)
                dist = math.hypot(tx - b["x"], ty - b["y"])
                b["vx"], b["vy"], turned = speed * (tx - b["x"]) / dist, speed * (ty - b["y"]) / dist, True
                catches.append((now, b["x"]))
            col, row = int((b["x"] - left) // cell), int((b["y"] - top) // cell)
            for key in ((col, row), (col - 1, row), (col + 1, row), (col, row - 1), (col, row + 1)):
                if key not in bricks:
                    continue
                cx, cy = centre(key)
                dx, dy = b["x"] - cx, b["y"] - cy
                if abs(dx) < gapless / 2 + r * .8 and abs(dy) < gapless / 2 + r * .8:
                    bricks.discard(key)
                    hits[key] = now
                    if abs(dx) > abs(dy):
                        b["vx"] = math.copysign(b["vx"], dx)
                    else:
                        b["vy"] = math.copysign(b["vy"], dy)
                    turned = True
                    break
            if turned:
                b["log"].append((now, b["x"], b["y"]))
    end = now
    total = end + 2.6  # time for the bricks to come back
    for b in balls:
        b["log"].append((end, b["x"], b["y"]))
    dur = f'dur="{total:.2f}s" repeatCount="indefinite"'

    def track(name, points):
        points = points + [(total, points[-1][1])]
        return (f'<animate attributeName="{name}" {dur} values="{";".join(f"{v:.0f}" for _, v in points)}" '
                f'keyTimes="{";".join(f"{min(k / total, 1):.5f}".rstrip("0").rstrip(".") for k, _ in points)}"/>')

    out = text(12 if m else 20, 34, "Breakout on my contributions" if m else "Breakout, played on my last year of contributions", 20 if m else 26, "b")
    for key, n in grid.items():
        cx, cy = centre(key)
        x, y = cx - gapless / 2, cy - gapless / 2
        out += rect(x, y, gapless, gapless, 3, t["tile"])
        if not n:
            continue
        level = (n / peak) ** .45
        color = t["bronze"] if level < .34 else t["silver"] if level < .52 else t["gold"]
        anim = ""
        if key in hits:
            k = hits[key] / total
            back = (end + .5 + key[0] / weeks * 1.6) / total
            anim = (f'<animate attributeName="opacity" {dur} values="1;1;0;0;1;1" keyTimes="0;{k:.4f};{min(k + .12 / total, back):.4f};{back:.4f};{min(back + .3 / total, .9999):.4f};1"/>')
        out += f'<rect class="bk" x="{x:.1f}" y="{y:.1f}" width="{gapless:.1f}" height="{gapless:.1f}" rx="3" fill="{color}">{anim}</rect>'
        if key in hits:
            k = hits[key] / total
            out += (f'<circle class="fly" cx="{cx:.0f}" cy="{cy:.0f}" r="0" fill="none" stroke="{color}" stroke-width="2" opacity="0">'
                    f'<animate attributeName="r" {dur} values="3;3;{cell * 1.3:.0f};3" keyTimes="0;{k:.4f};{min(k + .45 / total, .9999):.4f};1"/>'
                    f'<animate attributeName="opacity" {dur} values="0;0;.9;0;0" keyTimes="0;{k:.4f};{min(k + .03 / total, .9998):.4f};{min(k + .45 / total, .9999):.4f};1"/></circle>')
    keep = [catches[0]]
    for c in catches[1:]:
        if c[0] - keep[-1][0] > .02:
            keep.append(c)
    limit = paddle_w / 2 + 4
    slide = [(k, min(max(x, limit), w - limit) - paddle_w / 2) for k, x in keep]
    out += f'<rect class="fly" x="{w / 2 - paddle_w / 2}" y="{floor}" width="{paddle_w}" height="8" rx="4" fill="{t["ink"]}">{track("x", slide)}</rect>'
    for b in balls:
        out += (f'<circle class="fly" r="{r}" cx="{b["x"]:.0f}" cy="{b["y"]:.0f}" fill="{t["gold2"]}">'
                f'{track("cx", [(k, x) for k, x, _ in b["log"]])}{track("cy", [(k, y) for k, _, y in b["log"]])}</circle>')
    breakout.stats = dict(seconds=round(end), cleared=len(hits), left=len(bricks), bounces=[len(b["log"]) for b in balls])
    css = "@media (prefers-reduced-motion:reduce){.bk{opacity:1!important}}"
    return svg(w, h, t, "A game of Breakout played on my last year of GitHub contributions.", out, css)



def button(t, label):
    w = 150
    body = rect(1, 1, w - 2, 42, 21, t["card"], t["line"], 'stroke-width="1.5"')
    body += f'<rect class="run" pathLength="1" x="1" y="1" width="{w - 2}" height="42" rx="21" fill="none" stroke="{t["gold"]}" stroke-width="2"/>'
    body += text(w / 2, 27, label, 15, "s", "middle")
    css = ".run{stroke-dasharray:.22 .78;animation:run 4s linear infinite}@keyframes run{to{stroke-dashoffset:-1}}"
    return svg(w, 44, t, label, body, css)


def main():
    data = fetch()
    OUT.mkdir(exist_ok=True)
    for theme, t in THEMES.items():
        for name, draw in dict(hero=hero, logiq=logiq, activity=city, skills=schema, journey=journey, breakout=breakout).items():
            for m in (False, True):
                (OUT / f"{name}{'-mobile' if m else ''}-{theme}.svg").write_text(draw(t, m, data), encoding="utf-8", newline="\n")
        for name, draw in dict(bacstage=bacstage, woms=woms, welllog=welllog, charity=charity, sphere=sphere,
                               ring=lambda t: ring(t, data)).items():
            (OUT / f"{name}-{theme}.svg").write_text(draw(t), encoding="utf-8", newline="\n")
        for name in ("Portfolio", "LinkedIn", "Kaggle"):
            (OUT / f"{name.lower()}-{theme}.svg").write_text(button(t, name), encoding="utf-8", newline="\n")
    print({k: v for k, v in data.items() if k != "days"}, breakout.stats)


if __name__ == "__main__":
    main()
