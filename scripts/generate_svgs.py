import os
import requests
from datetime import datetime

TOKEN = os.environ["GH_TOKEN"]
USERNAME = os.environ.get("USERNAME", "jericho-villadolid")
HEADERS = {"Authorization": f"Bearer {TOKEN}"}

QUERY = """
query($login: String!) {
  user(login: $login) {
    name
    login
    bio
    followers { totalCount }
    repositories(first: 7, ownerAffiliations: OWNER, orderBy: {field: PUSHED_AT, direction: DESC}, isFork: false) {
      totalCount
      nodes {
        name
        description
        stargazerCount
        primaryLanguage { name }
        languages(first: 5, orderBy: {field: SIZE, direction: DESC}) {
          edges { size node { name } }
        }
      }
    }
    contributionsCollection {
      contributionCalendar {
        totalContributions
        weeks {
          contributionDays {
            contributionCount
            date
          }
        }
      }
    }
  }
}
"""

def fetch_data():
    res = requests.post("https://api.github.com/graphql", json={"query": QUERY, "variables": {"login": USERNAME}}, headers=HEADERS)
    res.raise_for_status()
    return res.json()["data"]["user"]

def calc_streaks(weeks):
    days = [d for w in weeks for d in w["contributionDays"]]
    longest = current = running = 0
    for d in days:
        if d["contributionCount"] > 0:
            running += 1
            longest = max(longest, running)
        else:
            running = 0
    for d in reversed(days):
        if d["contributionCount"] > 0:
            current += 1
        elif d["date"] != datetime.utcnow().strftime("%Y-%m-%d"):
            break
    return current, longest

def save_svg(filename, content):
    os.makedirs("assets", exist_ok=True)
    with open(f"assets/{filename}", "w", encoding="utf-8") as f:
        f.write(content.strip())

def build_all(user):
    repos = [
        repo for repo in user["repositories"]["nodes"]
        if repo["name"].casefold() != user["login"].casefold()
    ][:6]
    total_repos = user["repositories"]["totalCount"]
    followers = user["followers"]["totalCount"]
    total_stars = sum(r["stargazerCount"] for r in repos)
    cal = user["contributionsCollection"]["contributionCalendar"]
    total_contribs = cal["totalContributions"]
    weeks = cal["weeks"]
    current_streak, longest_streak = calc_streaks(weeks)

    # Language breakdown
    lang_sizes = {}
    for r in repos:
        for edge in r["languages"]["edges"]:
            name = edge["node"]["name"]
            lang_sizes[name] = lang_sizes.get(name, 0) + edge["size"]
    total_bytes = sum(lang_sizes.values()) or 1
    top_langs = sorted(lang_sizes.items(), key=lambda x: x[1], reverse=True)[:4]
    primary_lang = top_langs[0][0].upper() if top_langs else "CODE"
    now_playing = repos[0]["name"] if repos else "No recent track"

    # 1. Cassette & Tracklist (Top card)
    weekly_totals = [sum(d["contributionCount"] for d in w["contributionDays"]) for w in weeks[-52:]]
    max_w = max(weekly_totals) or 1
    eq_bars_52 = ""
    for i, val in enumerate(weekly_totals):
        h = max(4, int((val / max_w) * 65))
        x = 20 + i * 15.8
        y = 335 - h
        color = "#2B6CB0" if val > 0 else "#1E293B"
        eq_bars_52 += f'<rect x="{x:.1f}" y="{y}" width="11" height="{h}" rx="2" fill="{color}"/>'

    tracklist_rows = ""
    for idx, r in enumerate(repos[:6], 1):
        y = 75 + (idx - 1) * 32
        prefix = "❚❚ " if idx == 1 else "   "
        color = "#4ADE80" if idx == 1 else "#94A3B8"
        tracklist_rows += f'''
        <text x="455" y="{y}" fill="{color}" font-family="monospace" font-size="12" font-weight="bold">{prefix}{idx:02d}</text>
        <text x="505" y="{y}" fill="#F8FAFC" font-family="sans-serif" font-size="14" font-weight="bold">{r["name"][:24]}</text>
        <text x="820" y="{y}" fill="#94A3B8" font-family="monospace" font-size="12" text-anchor="end">★ {r["stargazerCount"]}</text>
        '''

    cassette_svg = f'''<svg width="860" height="370" viewBox="0 0 860 370" xmlns="http://www.w3.org/2000/svg">
      <rect width="860" height="370" rx="12" fill="#0D1117"/>
      <rect x="20" y="20" width="400" height="230" rx="14" fill="#161B22" stroke="#30363D" stroke-width="1.5"/>
      <rect x="38" y="36" width="364" height="135" rx="10" fill="#F4ECD8"/>
      <path d="M38 46 Q38 36 48 36 L392 36 Q402 36 402 46 L402 60 L38 60 Z" fill="#2B6CB0"/>
      <text x="54" y="52" fill="#FFFFFF" font-family="monospace" font-size="11" font-weight="bold">SIDE A · {primary_lang}</text>
      <text x="54" y="92" fill="#1E1E1E" font-family="sans-serif" font-size="22" font-weight="900">{user["login"]}</text>
      <text x="54" y="112" fill="#57534E" font-family="sans-serif" font-size="13">Greatest hits, {datetime.utcnow().year}</text>
      <rect x="95" y="122" width="250" height="38" rx="19" fill="#1C1917"/>
      <circle cx="128" cy="141" r="12" fill="#F4ECD8"/><circle cx="128" cy="141" r="5" fill="#1C1917"/>
      <circle cx="312" cy="141" r="12" fill="#F4ECD8"/><circle cx="312" cy="141" r="5" fill="#1C1917"/>
      <text x="50" y="192" fill="#4ADE80" font-family="monospace" font-size="10" font-weight="bold">▶ NOW PLAYING</text>
      <text x="50" y="212" fill="#FFFFFF" font-family="sans-serif" font-size="14" font-weight="bold">{now_playing}</text>
      <rect x="50" y="224" width="340" height="4" rx="2" fill="#2B6CB0"/>
      <text x="465" y="42" fill="#4ADE80" font-family="monospace" font-size="11" font-weight="bold" letter-spacing="2">TRACKLIST</text>
      {tracklist_rows}
      {eq_bars_52}
      <text x="20" y="355" fill="#8B949E" font-family="monospace" font-size="11">equalizer: 52 weeks of contributions · {total_contribs} total</text>
    </svg>'''
    save_svg("cassette.svg", cassette_svg)

    # 2. Liner Notes
    bio = user["bio"] or f"{primary_lang.title()} developer. Working on {now_playing} right now."
    liner_svg = f'''<svg width="860" height="175" viewBox="0 0 860 175" xmlns="http://www.w3.org/2000/svg">
      <rect width="860" height="175" rx="12" fill="#F4ECD8"/>
      <path d="M0 12 Q0 0 12 0 L848 0 Q860 0 860 12 L860 32 L0 32 Z" fill="#2B6CB0"/>
      <text x="28" y="21" fill="#FFFFFF" font-family="monospace" font-size="11" font-weight="bold" letter-spacing="2">LINER NOTES</text>
      <text x="28" y="75" fill="#1E1E1E" font-family="sans-serif" font-size="28" font-weight="900">{user["login"]}</text>
      <text x="28" y="106" fill="#44403C" font-family="sans-serif" font-size="15">{bio[:75]}</text>
      <text x="28" y="150" fill="#57534E" font-family="monospace" font-size="12">{followers} followers · {total_repos} repositories · ★ {total_stars} stars</text>
    </svg>'''
    save_svg("liner-notes.svg", liner_svg)

    # 3. Side B - The Tracks
    side_b_rows = ""
    for idx, r in enumerate(repos[:6], 1):
        y = 68 + (idx - 1) * 42
        desc = (r["description"] or "")[:52]
        if len(r["description"] or "") > 52:
            desc += "..."
        side_b_rows += f'''
        <text x="28" y="{y}" fill="#78716C" font-family="monospace" font-size="12">{idx:02d}</text>
        <text x="65" y="{y}" fill="#1E1E1E" font-family="sans-serif" font-size="15" font-weight="bold">{r["name"][:22]}</text>
        <text x="280" y="{y}" fill="#57534E" font-family="sans-serif" font-size="13">{desc}</text>
        <text x="830" y="{y}" fill="#2B6CB0" font-family="monospace" font-size="12" font-weight="bold" text-anchor="end">★ {r["stargazerCount"]}</text>
        <line x1="28" y1="{y+14}" x2="832" y2="{y+14}" stroke="#E7DEC8" stroke-width="1"/>
        '''
    tracks_svg = f'''<svg width="860" height="315" viewBox="0 0 860 315" xmlns="http://www.w3.org/2000/svg">
      <rect width="860" height="315" rx="12" fill="#F4ECD8"/>
      <path d="M0 12 Q0 0 12 0 L848 0 Q860 0 860 12 L860 32 L0 32 Z" fill="#2B6CB0"/>
      <text x="28" y="21" fill="#FFFFFF" font-family="monospace" font-size="11" font-weight="bold" letter-spacing="2">SIDE B · THE TRACKS</text>
      {side_b_rows}
    </svg>'''
    save_svg("tracks.svg", tracks_svg)

    # 4. Genres
    genre_rows = ""
    for idx, (lang, size) in enumerate(top_langs):
        y = 68 + idx * 36
        pct = round((size / total_bytes) * 100)
        filled_blocks = round((pct / 100) * 28)
        blocks = ""
        for b in range(28):
            bx = 220 + b * 20
            bcolor = "#2B6CB0" if b < filled_blocks else "#DFD5BE"
            blocks += f'<rect x="{bx}" y="{y-13}" width="16" height="16" rx="3" fill="{bcolor}"/>'
        genre_rows += f'''
        <text x="28" y="{y}" fill="#1E1E1E" font-family="sans-serif" font-size="14" font-weight="bold">{lang}</text>
        {blocks}
        <text x="832" y="{y}" fill="#57534E" font-family="monospace" font-size="12" text-anchor="end">{pct}%</text>
        '''
    genres_height = 55 + max(1, len(top_langs)) * 38
    genres_svg = f'''<svg width="860" height="{genres_height}" viewBox="0 0 860 {genres_height}" xmlns="http://www.w3.org/2000/svg">
      <rect width="860" height="{genres_height}" rx="12" fill="#F4ECD8"/>
      <path d="M0 12 Q0 0 12 0 L848 0 Q860 0 860 12 L860 32 L0 32 Z" fill="#2B6CB0"/>
      <text x="28" y="21" fill="#FFFFFF" font-family="monospace" font-size="11" font-weight="bold" letter-spacing="2">GENRES</text>
      {genre_rows}
    </svg>'''
    save_svg("genres.svg", genres_svg)

    # 5. Equalizer - 26 Weeks
    weeks_26 = weekly_totals[-26:]
    max_26 = max(weeks_26) or 1
    eq_bars_26 = ""
    for i, val in enumerate(weeks_26):
        h = max(4, int((val / max_26) * 120))
        x = 36 + i * 17
        y = 185 - h
        color = "#1E3A8A" if val > max_26 * 0.6 else ("#3B82F6" if val > 0 else "#DFD5BE")
        eq_bars_26 += f'<rect x="{x}" y="{y}" width="11" height="{h}" rx="2" fill="{color}"/>'

    eq_svg = f'''<svg width="860" height="225" viewBox="0 0 860 225" xmlns="http://www.w3.org/2000/svg">
      <rect width="860" height="225" rx="12" fill="#F4ECD8"/>
      <path d="M0 12 Q0 0 12 0 L848 0 Q860 0 860 12 L860 32 L0 32 Z" fill="#2B6CB0"/>
      <text x="28" y="21" fill="#FFFFFF" font-family="monospace" font-size="11" font-weight="bold" letter-spacing="2">EQUALIZER · 26 WEEKS</text>
      {eq_bars_26}
      <text x="520" y="75" fill="#78716C" font-family="monospace" font-size="10" letter-spacing="1.5">ON REPEAT</text>
      <text x="520" y="98" fill="#1E1E1E" font-family="sans-serif" font-size="22" font-weight="900">{current_streak} day{"s" if current_streak != 1 else ""}</text>
      <text x="520" y="128" fill="#78716C" font-family="monospace" font-size="10" letter-spacing="1.5">LONGEST PLAY</text>
      <text x="520" y="151" fill="#1E1E1E" font-family="sans-serif" font-size="22" font-weight="900">{longest_streak} day{"s" if longest_streak != 1 else ""}</text>
      <text x="520" y="181" fill="#78716C" font-family="monospace" font-size="10" letter-spacing="1.5">PLAYS THIS YEAR</text>
      <text x="520" y="204" fill="#1E1E1E" font-family="sans-serif" font-size="22" font-weight="900">{total_contribs}</text>
    </svg>'''
    save_svg("equalizer.svg", eq_svg)

if __name__ == "__main__":
    data = fetch_data()
    build_all(data)