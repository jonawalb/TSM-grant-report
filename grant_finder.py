#!/usr/bin/env python3
"""
Taiwan Security Monitor — Grant Finder
Searches Grants.gov API + curated foundation databases for funding
related to security studies, Taiwan/China, Indo-Pacific, and disinformation.
"""

import json
import csv
import requests
from datetime import datetime
from pathlib import Path
from dataclasses import dataclass, field, asdict
from typing import Optional

# ─── Configuration ───────────────────────────────────────────────

GRANTS_GOV_API = "https://api.grants.gov/v1/api/search2"

SEARCH_KEYWORDS = [
    "Taiwan security",
    "Indo-Pacific security",
    "China security studies",
    "disinformation",
    "information warfare",
    "deterrence Asia Pacific",
    "Taiwan Strait",
    "foreign influence operations",
    "great power competition Asia",
    "democratic resilience disinformation",
    "cognitive warfare",
    "China military",
    "Indo-Pacific defense",
    "cross-strait relations",
]

# Agencies likely to fund security/IR research
RELEVANT_AGENCIES = [
    "DOD",       # Department of Defense (Minerva etc.)
    "DOS",       # Department of State
    "USAID",     # USAID
    "NSF",       # National Science Foundation
    "DHS",       # Homeland Security
    "DOJ",       # Department of Justice
    "ODNI",      # Office of the Director of National Intelligence
]

# Curated list of foundations/programs (not on Grants.gov)
CURATED_OPPORTUNITIES = [
    {
        "source": "Smith Richardson Foundation",
        "program": "International Security & Foreign Policy Program",
        "description": "Annual competition: three $60,000 research grants for projects addressing U.S. national security strategy and foreign policy.",
        "url": "https://www.srf.org/programs/international-security-foreign-policy/",
        "apply_url": "https://www.srf.org/apply-now/",
        "relevance": "Directly funds security studies, great power competition, defense strategy",
        "amount": "$60,000",
        "cycle": "Annual (rolling review)",
    },
    {
        "source": "Smith Richardson Foundation",
        "program": "Strategy & Policy Fellows Program",
        "description": "Supports early-career scholars working on U.S. international security and foreign policy challenges.",
        "url": "https://www.srf.org/programs/international-security-foreign-policy/strategy-policy-fellows-program/",
        "apply_url": "https://www.srf.org/apply-now/",
        "relevance": "Early-career fellowship for security/foreign policy research",
        "amount": "Varies",
        "cycle": "Annual",
    },
    {
        "source": "Minerva Research Initiative (DoD)",
        "program": "Minerva Research Initiative",
        "description": "DoD program funding university-based social science research on areas of strategic importance including security, deterrence, and influence operations.",
        "url": "https://minerva.defense.gov/",
        "apply_url": "https://minerva.defense.gov/",
        "relevance": "Funds research on deterrence, information operations, great power competition",
        "amount": "Up to $1.5M over 3 years",
        "cycle": "Annual BAA",
    },
    {
        "source": "Carnegie Corporation of New York",
        "program": "International Peace and Security Program",
        "description": "Supports research on nuclear policy, technology and international security, and the geopolitical implications of emerging technologies.",
        "url": "https://www.carnegie.org/programs/international-peace-and-security/",
        "apply_url": "https://www.carnegie.org/grants/apply/",
        "relevance": "Nuclear security, technology competition, great power dynamics",
        "amount": "Varies ($50K-$500K typical)",
        "cycle": "Rolling / by invitation",
    },
    {
        "source": "Stanton Foundation",
        "program": "Nuclear Security Fellowship",
        "description": "Supports research fellowships at think tanks and universities focused on nuclear security policy.",
        "url": "https://thestantonfoundation.org/",
        "apply_url": "https://thestantonfoundation.org/",
        "relevance": "Nuclear deterrence, extended deterrence, security competition",
        "amount": "Fellowship stipend + research funds",
        "cycle": "Annual",
    },
    {
        "source": "Global Taiwan Institute",
        "program": "GTI Research Grants / Taiwan Scholarship",
        "description": "Supports field research in Taiwan and policy research on cross-strait relations, Taiwan security, and U.S.-Taiwan policy.",
        "url": "https://globaltaiwan.org/",
        "apply_url": "https://globaltaiwan.org/",
        "relevance": "Directly Taiwan-focused security and policy research",
        "amount": "Varies",
        "cycle": "Rolling",
    },
    {
        "source": "National Endowment for Democracy (NED)",
        "program": "Research Grants — Countering Authoritarian Influence",
        "description": "Funds research on democratic resilience, countering disinformation, and authoritarian influence operations globally.",
        "url": "https://www.ned.org/",
        "apply_url": "https://www.ned.org/apply-for-grant/",
        "relevance": "Disinformation, foreign influence, democratic resilience — directly relevant",
        "amount": "$20K-$100K typical",
        "cycle": "Rolling",
    },
    {
        "source": "Taiwan Foundation for Democracy (TFD)",
        "program": "Research Grants on Democracy and Human Rights in the Indo-Pacific",
        "description": "Supports international research on democracy, human rights, and governance in the Asia-Pacific region.",
        "url": "https://www.tfd.org.tw/",
        "apply_url": "https://www.tfd.org.tw/",
        "relevance": "Taiwan-based funder for democracy/governance research in Indo-Pacific",
        "amount": "Varies",
        "cycle": "Annual",
    },
    {
        "source": "AFOSR (Air Force Office of Scientific Research)",
        "program": "Trust and Influence Program",
        "description": "Funds basic research on influence, persuasion, deception, trust, and cognitive security.",
        "url": "https://www.afrl.af.mil/AFOSR/",
        "apply_url": "https://www.grants.gov/",
        "relevance": "Cognitive warfare, disinformation, influence operations — foundational research",
        "amount": "Varies ($100K-$500K)",
        "cycle": "Open BAA",
    },
    {
        "source": "Office of Naval Research (ONR)",
        "program": "Computational Social Science & Information Warfare",
        "description": "Funds research on social media analysis, disinformation detection, computational approaches to information warfare.",
        "url": "https://www.onr.navy.mil/",
        "apply_url": "https://www.grants.gov/",
        "relevance": "Information warfare, disinformation analysis, computational methods",
        "amount": "Varies",
        "cycle": "Open BAA",
    },
]


@dataclass
class GrantResult:
    source: str
    title: str
    agency: str
    status: str
    open_date: str
    close_date: str
    url: str
    keyword_matched: str
    opp_number: str = ""
    description: str = ""


def search_grants_gov(keyword: str, rows: int = 25) -> list[dict]:
    """Search Grants.gov API for a keyword."""
    payload = {
        "keyword": keyword,
        "oppStatuses": "posted|forecasted",
        "rows": rows,
    }
    try:
        resp = requests.post(
            GRANTS_GOV_API,
            json=payload,
            headers={"Content-Type": "application/json"},
            timeout=30,
        )
        resp.raise_for_status()
        data = resp.json()
        return data.get("data", {}).get("oppHits", [])
    except Exception as e:
        print(f"  [ERROR] API call failed for '{keyword}': {e}")
        return []


def is_relevant(title: str) -> bool:
    """Quick relevance filter on title text."""
    title_lower = title.lower()
    relevance_terms = [
        "taiwan", "china", "indo-pacific", "pacific", "asia",
        "disinformation", "information", "influence", "cognitive",
        "security", "defense", "defence", "deterrence", "military",
        "foreign policy", "strategic", "geopolitical", "counterintelligence",
        "intelligence", "cyber", "warfare", "conflict", "diplomacy",
        "great power", "competition", "democracy", "authoritarian",
    ]
    return any(term in title_lower for term in relevance_terms)


def run_grants_gov_search() -> list[GrantResult]:
    """Run all keyword searches against Grants.gov."""
    print("=" * 60)
    print("  GRANTS.GOV API SEARCH")
    print("=" * 60)

    seen_ids: set[str] = set()
    results: list[GrantResult] = []

    for kw in SEARCH_KEYWORDS:
        print(f"\n  Searching: '{kw}' ...", end=" ")
        hits = search_grants_gov(kw)
        new_count = 0

        for hit in hits:
            opp_id = hit.get("id", "")
            if opp_id in seen_ids:
                continue

            title = hit.get("title", "")
            if not is_relevant(title):
                continue

            seen_ids.add(opp_id)
            new_count += 1
            results.append(GrantResult(
                source="Grants.gov",
                title=title,
                agency=hit.get("agencyName", hit.get("agencyCode", "Unknown")),
                status=hit.get("oppStatus", "Unknown"),
                open_date=hit.get("openDate", "N/A"),
                close_date=hit.get("closeDate", "N/A"),
                url=f"https://www.grants.gov/search-results-detail/{opp_id}",
                keyword_matched=kw,
                opp_number=hit.get("number", ""),
            ))

        print(f"found {len(hits)} hits, {new_count} new relevant")

    return results


def format_curated() -> list[dict]:
    """Format curated opportunities for the report."""
    return CURATED_OPPORTUNITIES


def save_results(grants_gov: list[GrantResult], curated: list[dict], output_dir: Path) -> Path:
    """Save results to CSV and JSON."""
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    output_dir.mkdir(parents=True, exist_ok=True)

    # Save Grants.gov results as CSV
    csv_path = output_dir / f"grants_gov_results_{timestamp}.csv"
    if grants_gov:
        with open(csv_path, "w", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=list(asdict(grants_gov[0]).keys()))
            writer.writeheader()
            for g in grants_gov:
                writer.writerow(asdict(g))
        print(f"\n  Grants.gov CSV: {csv_path}")

    # Save combined report as JSON
    report = {
        "generated": datetime.now().isoformat(),
        "search_keywords": SEARCH_KEYWORDS,
        "grants_gov_count": len(grants_gov),
        "curated_count": len(curated),
        "grants_gov_results": [asdict(g) for g in grants_gov],
        "curated_opportunities": curated,
    }
    json_path = output_dir / f"full_report_{timestamp}.json"
    with open(json_path, "w") as f:
        json.dump(report, f, indent=2)
    print(f"  Full report JSON: {json_path}")

    # Save human-readable summary
    summary_path = output_dir / f"GRANT_SUMMARY_{timestamp}.md"
    with open(summary_path, "w") as f:
        f.write("# Taiwan Security Monitor — Grant Search Results\n\n")
        f.write(f"**Generated**: {datetime.now().strftime('%Y-%m-%d %H:%M')}\n\n")
        f.write(f"**Keywords searched**: {', '.join(SEARCH_KEYWORDS)}\n\n")
        f.write("---\n\n")

        f.write(f"## Grants.gov Results ({len(grants_gov)} found)\n\n")
        if grants_gov:
            for i, g in enumerate(grants_gov, 1):
                f.write(f"### {i}. {g.title}\n")
                f.write(f"- **Agency**: {g.agency}\n")
                f.write(f"- **Status**: {g.status}\n")
                f.write(f"- **Open**: {g.open_date} | **Close**: {g.close_date}\n")
                f.write(f"- **Opp #**: {g.opp_number}\n")
                f.write(f"- **Matched keyword**: {g.keyword_matched}\n")
                f.write(f"- **Link**: [{g.url}]({g.url})\n\n")
        else:
            f.write("*No matching opportunities found on Grants.gov.*\n\n")

        f.write("---\n\n")
        f.write(f"## Curated Foundations & Programs ({len(curated)} listed)\n\n")
        for i, c in enumerate(curated, 1):
            f.write(f"### {i}. {c['source']} — {c['program']}\n")
            f.write(f"- **Description**: {c['description']}\n")
            f.write(f"- **Relevance**: {c['relevance']}\n")
            f.write(f"- **Amount**: {c['amount']}\n")
            f.write(f"- **Cycle**: {c['cycle']}\n")
            f.write(f"- **Info**: [{c['url']}]({c['url']})\n")
            f.write(f"- **Apply**: [{c['apply_url']}]({c['apply_url']})\n\n")

    print(f"  Summary (Markdown): {summary_path}")
    return summary_path


def main():
    print("\n" + "=" * 60)
    print("  TAIWAN SECURITY MONITOR — GRANT FINDER")
    print("  Security Studies | Taiwan/China | Indo-Pacific | Disinfo")
    print("=" * 60)

    # 1. Search Grants.gov
    gov_results = run_grants_gov_search()

    # 2. Curated foundations
    curated = format_curated()

    # 3. Save everything
    print("\n" + "=" * 60)
    print("  SAVING RESULTS")
    print("=" * 60)

    output_dir = Path(__file__).parent / "output"
    summary_path = save_results(gov_results, curated, output_dir)

    # 4. Print summary
    print("\n" + "=" * 60)
    print("  SUMMARY")
    print("=" * 60)
    print(f"  Grants.gov matches:     {len(gov_results)}")
    print(f"  Curated opportunities:  {len(curated)}")
    print(f"  Total:                  {len(gov_results) + len(curated)}")
    print(f"\n  Full report: {summary_path}")
    print("=" * 60 + "\n")


if __name__ == "__main__":
    main()
