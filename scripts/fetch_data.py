"""Fetch live GitHub data into data/*.json (profile, PR counts, contributions).

Data sources:
- Contributions calendar: GraphQL contributionsCollection when a token is
  available (PROFILE_TOKEN or GITHUB_TOKEN), otherwise the public calendar HTML
  at github.com/users/<user>/contributions, which needs no auth. Both give the
  same day-by-day counts behind the profile contribution graph.
- Profile, languages, stars: REST.
- PR / issue / review totals: the search API.
Everything is scoped to the last 365 days so the cards agree with GitHub.
"""
import json
import os
import re
import sys
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta, timezone

import requests

USERNAME = "satyam-257"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
API = "https://api.github.com"
GRAPHQL = "https://api.github.com/graphql"

CC_QUERY = """query($u: String!, $from: DateTime!, $to: DateTime!) {
  user(login: $u) {
    contributionsCollection(from: $from, to: $to) {
      totalCommitContributions
      totalPullRequestContributions
      totalIssueContributions
      totalPullRequestReviewContributions
      contributionCalendar {
        totalContributions
        weeks { contributionDays { date contributionCount } }
      }
    }
  }
}"""


def save(name, obj):
    os.makedirs(os.path.join(ROOT, "data"), exist_ok=True)
    with open(os.path.join(ROOT, "data", name), "w", encoding="utf-8") as f:
        json.dump(obj, f, indent=2)


def load_existing(name):
    path = os.path.join(ROOT, "data", name)
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    return None


def fetch_contributions_collection(s):
    """One GraphQL call: calendar + category totals for the last 365 days."""
    end = date.today()
    start = end - timedelta(days=364)
    resp = s.post(GRAPHQL, json={
        "query": CC_QUERY,
        "variables": {"u": USERNAME,
                      "from": f"{start.isoformat()}T00:00:00Z",
                      "to": f"{end.isoformat()}T23:59:59Z"},
    }, timeout=30)
    payload = resp.json()
    if resp.status_code != 200 or "errors" in payload or not payload.get("data"):
        raise RuntimeError(f"GraphQL contributions fetch failed: "
                           f"{str(payload)[:300]}")
    return payload["data"]["user"]["contributionsCollection"]


def fetch_contributions_html(s):
    """Public calendar HTML: works with no token at all.

    The page ships one <td data-date=... data-level=...> per day plus a
    <tool-tip for="...-<week>-<weekday>"> holding the exact count, so the
    counts are GitHub's own numbers rather than an estimate.
    """
    resp = s.get(f"https://github.com/users/{USERNAME}/contributions",
                 headers={"Accept": "text/html"}, timeout=45)
    resp.raise_for_status()
    html = resp.text
    counts = {}
    for m in re.finditer(r'<tool-tip[^>]*for="contribution-day-component-([\d-]+)"[^>]*>(.*?)</tool-tip>',
                         html, re.S):
        comp, text = m.group(1), re.sub(r"<[^>]+>", "", m.group(2))
        n = re.search(r"(\d+)\s+contribution", text)
        counts[comp] = int(n.group(1)) if n else 0
    days = []
    for tag in re.finditer(r"<td\b[^>]*>", html):
        tag = tag.group(0)
        d = re.search(r'data-date="(\d{4}-\d{2}-\d{2})"', tag)
        comp = re.search(r'id="contribution-day-component-([\d-]+)"', tag)
        if not d or not comp:
            continue
        days.append({"date": d.group(1), "count": counts.get(comp.group(1), 0)})
    if len(days) < 180:
        raise RuntimeError(f"contributions HTML scrape returned only {len(days)} days")
    return days


def compute_levels(days):
    """GitHub-style intensity levels 0-4 from the year's nonzero counts.

    Special case: days with exactly 1 contribution are rendered at level 0
    (invisible/background), since a single contribution may not represent
    meaningful activity. Visible green starts at 2 contributions.
    """
    nonzero = sorted(d["count"] for d in days if d["count"] > 0)
    if not nonzero:
        return
    def pct(p):
        return nonzero[min(len(nonzero) - 1, int(p * len(nonzero)))]
    q1, q2, q3 = pct(0.25), pct(0.50), pct(0.75)
    for d in days:
        c = d["count"]
        d["level"] = (0 if c <= 1 else
                      1 if c <= q1 else
                      2 if c <= q2 else
                      3 if c <= q3 else 4)


def compute_stats(days):
    counts = [d["count"] for d in days]
    longest = run = 0
    for c in counts:
        run = run + 1 if c else 0
        longest = max(longest, run)
    tail = list(counts)
    while tail and tail[-1] == 0:
        tail.pop()
    current = 0
    for c in reversed(tail):
        if not c:
            break
        current += 1
    best = max(days, key=lambda d: d["count"])
    monthly = defaultdict(int)
    weekday = Counter()
    for d in days:
        monthly[d["date"][:7]] += d["count"]
        weekday[date.fromisoformat(d["date"]).strftime("%A")] += d["count"]
    return {
        "total": sum(counts),
        "current_streak": current,
        "longest_streak": longest,
        "best_day": {"date": best["date"], "count": best["count"]},
        "active_days": sum(1 for c in counts if c),
        "busiest_weekday": weekday.most_common(1)[0][0] if sum(counts) else "-",
        "monthly": dict(monthly),
        "range": [days[0]["date"], days[-1]["date"]],
    }


def save_contributions(days):
    days = sorted(days, key=lambda d: d["date"])
    if not days:
        raise RuntimeError("empty contribution calendar")
    compute_levels(days)
    stats = compute_stats(days)
    save("contributions.json", {
        "username": USERNAME,
        "fetched_at": datetime.now(timezone.utc).isoformat(),
        "days": days,
        "stats": stats,
    })
    print("contributions.json saved:", stats["total"], "contributions,",
          stats["active_days"], "active days")


def fetch_contributions(s, cc):
    cal = cc["contributionCalendar"]
    seen, days = set(), []
    for week in cal["weeks"]:
        for day in week["contributionDays"]:
            if day["date"] in seen:
                continue
            seen.add(day["date"])
            days.append({"date": day["date"], "count": day["contributionCount"]})
    save_contributions(days)


def fetch_profile(s):
    user = s.get(f"{API}/users/{USERNAME}", timeout=30).json()
    repos = s.get(f"{API}/users/{USERNAME}/repos",
                  params={"per_page": 100, "type": "owner"}, timeout=30).json()
    langs = Counter()
    for r in repos:
        if r["fork"]:
            continue
        resp = s.get(r["languages_url"], timeout=30)
        if resp.ok:
            langs.update(resp.json())
    save("profile.json", {
        "name": user.get("name"),
        "username": USERNAME,
        "created_at": user.get("created_at"),
        "public_repos": user.get("public_repos", len(repos)),
        "followers": user.get("followers", 0),
        "following": user.get("following", 0),
        "stars": sum(r["stargazers_count"] for r in repos),
        "languages": dict(langs.most_common()),
    })
    print("profile.json saved")
    return repos


def search_total(s, q):
    import time
    last = None
    for attempt in range(3):
        payload = s.get(f"{API}/search/issues",
                        params={"q": q}, timeout=30).json()
        if "total_count" in payload:
            return payload["total_count"]
        last = payload
        time.sleep(5 * (attempt + 1))
    raise RuntimeError(f"search failed for {q!r}: {str(last)[:200]}")


def fetch_counts(s, since):
    def total(q):
        return search_total(s, q)
    save("github.json", {
        "prs_opened": total(f"author:{USERNAME} type:pr created:>={since}"),
        "prs_merged": total(f"author:{USERNAME} type:pr is:merged created:>={since}"),
        "prs_open": total(f"author:{USERNAME} type:pr is:open"),
        "issues_opened": total(f"author:{USERNAME} type:issue created:>={since}"),
        "prs_reviewed": total(f"reviewed-by:{USERNAME} type:pr"),
    })
    print("github.json saved")


CHIP_PICKS = [
    ("rail_collector", "TrackX"),
    ("ExperimentPilotAI", "ExperimentPilot"),
    ("Traverly---you-travel-partner", "Traverly"),
    ("dynamic-portfolio", "dynamic-portfolio"),
    ("RSNA_knee_abnormality_detection", "RSNA knee"),
]


def fetch_activity(s, repos, cc, gh):
    """Category totals come from the same source as the calendar so the donut
    always agrees with the heatmap. Chips are a curated shortlist of repos, so
    the card never leads with whatever happened to be pushed last."""
    if cc is not None:
        act = {
            "commits": cc["totalCommitContributions"],
            "pull_requests": cc["totalPullRequestContributions"],
            "issues": cc["totalIssueContributions"],
            "reviews": cc["totalPullRequestReviewContributions"],
        }
    else:
        total = load_existing("contributions.json")["stats"]["total"]
        prs, issues = gh.get("prs_opened", 0), gh.get("issues_opened", 0)
        reviews = gh.get("prs_reviewed", 0)
        act = {
            "commits": max(total - prs - issues - reviews, 0),
            "pull_requests": prs,
            "issues": issues,
            "reviews": reviews,
        }
    lang = {r["name"]: r.get("language") or "docs" for r in repos if not r["fork"]}
    chips = [[label, lang[repo]] for repo, label in CHIP_PICKS if repo in lang]
    if not chips:
        own = [r for r in repos if not r["fork"]]
        own.sort(key=lambda r: r.get("pushed_at") or "", reverse=True)
        chips = [[r["name"], r.get("language") or "docs"] for r in own[:5]]
    act["repos"] = chips
    save("activity.json", act)
    print("activity.json saved:", act)


def main():
    s = requests.Session()
    s.headers["Accept"] = "application/vnd.github+json"
    s.headers["User-Agent"] = f"{USERNAME}-profile-art"
    token = os.environ.get("PROFILE_TOKEN") or os.environ.get("GITHUB_TOKEN")
    if token:
        s.headers["Authorization"] = f"Bearer {token}"

    since = (date.today() - timedelta(days=364)).isoformat()

    cc = None
    if token:
        try:
            cc = fetch_contributions_collection(s)
            fetch_contributions(s, cc)
        except Exception as e:
            print(f"warning: GraphQL contributions unavailable ({e})", file=sys.stderr)
            cc = None
    if cc is None:
        try:
            save_contributions(fetch_contributions_html(s))
        except Exception as e:
            existing = load_existing("contributions.json") or {}
            fetched_at = existing.get("fetched_at")
            fresh = False
            if fetched_at:
                age = datetime.now(timezone.utc) - datetime.fromisoformat(fetched_at)
                fresh = age < timedelta(hours=48)
            if not fresh:
                raise SystemExit(f"Could not fetch contributions: {e}")
            print(f"WARNING: keeping contributions.json from {fetched_at} "
                  f"(under 48h old)")

    repos = fetch_profile(s)
    fetch_counts(s, since)
    gh = load_existing("github.json") or {}
    fetch_activity(s, repos, cc, gh)


if __name__ == "__main__":
    main()
