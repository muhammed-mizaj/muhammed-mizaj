#!/usr/bin/env python3
"""Render public GitHub activity using the Actions-provided token."""

import html
import json
import os
import subprocess
from datetime import datetime, timezone
from pathlib import Path


PROFILE_QUERY = """query($login: String!) {
  user(login: $login) {
    createdAt
    followers { totalCount }
    repositories(privacy: PUBLIC, ownerAffiliations: OWNER) { totalCount }
  }
}"""


def query_github(query, login):
    response = subprocess.run(
        ["gh", "api", "graphql", "-f", f"query={query}", "-f", f"login={login}"],
        check=True, capture_output=True, text=True, timeout=30,
    )
    result = json.loads(response.stdout)
    if result.get("errors") or not result.get("data", {}).get("user"):
        raise RuntimeError("GitHub API did not return profile statistics")
    return result["data"]["user"]


def main():
    login = os.environ.get("GITHUB_ACTOR_LOGIN", "muhammed-mizaj")
    user = query_github(PROFILE_QUERY, login)
    first_year = int(user["createdAt"][:4])
    current_year = datetime.now(timezone.utc).year
    years = range(first_year, current_year + 1)
    fields = "\n".join(
        f'y{year}: contributionsCollection(from: "{year}-01-01T00:00:00Z", to: "{year}-12-31T23:59:59Z") '
        '{ totalCommitContributions totalPullRequestContributions totalIssueContributions contributionCalendar { totalContributions } }'
        for year in years
    )
    yearly = query_github(f"query($login: String!) {{ user(login: $login) {{ {fields} }} }}", login)
    contributions = {
        key: sum(yearly[f"y{year}"][key] for year in years)
        for key in ("totalCommitContributions", "totalPullRequestContributions", "totalIssueContributions")
    }
    total_activity = sum(yearly[f"y{year}"]["contributionCalendar"]["totalContributions"] for year in years)
    items = [
        ("COUNTED COMMITS", contributions["totalCommitContributions"]),
        ("PULL REQUESTS", contributions["totalPullRequestContributions"]),
        ("ISSUES", contributions["totalIssueContributions"]),
        ("TOTAL ACTIVITY", total_activity),
        ("PUBLIC REPOS", user["repositories"]["totalCount"]),
        ("FOLLOWERS", user["followers"]["totalCount"]),
    ]
    cards = []
    for index, (label, value) in enumerate(items):
        x = 32 + (index % 3) * 180
        y = 104 + (index // 3) * 91
        cards.append(f'<text x="{x}" y="{y}" fill="#a6c1a5" font-size="11" letter-spacing="1">{html.escape(label)}</text>'
                     f'<text x="{x}" y="{y + 33}" fill="#eef6e9" font-size="28" font-weight="bold">{int(value):,}</text>')
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="580" height="280" viewBox="0 0 580 280" role="img" aria-labelledby="title desc">'
           f'<title id="title">GitHub activity for {html.escape(login)}</title>'
           '<desc id="desc">All-time GitHub contribution counts and current public repository and follower counts.</desc>'
           '<rect x="1" y="1" width="578" height="278" rx="10" fill="#101b14" stroke="#39523d"/>'
           '<g font-family="Arial, sans-serif"><text x="32" y="37" fill="#c4ebae" font-size="16" font-weight="bold">All-time contributions</text>'
           '<text x="32" y="59" fill="#91ab94" font-size="11">ACTIVITY RECOGNIZED BY GITHUB</text>'
           + "".join(cards) + '</g></svg>')
    Path("assets/github-stats.svg").write_text(svg + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
