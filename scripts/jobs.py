"""Collect open tech jobs in India from the public job boards of companies.

    python scripts/jobs.py check                    check companies.json
    python scripts/jobs.py check --new-since REF    the same, and read the boards added since REF
    python scripts/jobs.py update                   read every board, then write jobs.json and README.md

Only the title, the place, the date and the link of a job are kept. The Python standard library is enough.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import subprocess
import sys
import time
import urllib.error
import urllib.request
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import quote, urlsplit

ROOT = Path(__file__).resolve().parent.parent
COMPANIES, JOBS, README = ROOT / "companies.json", ROOT / "jobs.json", ROOT / "README.md"
MAX_AGE_DAYS = 90
ROWS = 100  # in one table
PER_COMPANY = 8  # in one table, so that one employer does not fill it
RETRY_AFTER = (2, 5, 15)
INDIA_TIME = dt.timezone(dt.timedelta(hours=5, minutes=30))

SECTIONS = [
    ("starters", "Internships and Early Career", "Internships, trainee jobs, and jobs for new graduates or for people with up to three years of experience."),
    ("ai", "AI and Machine Learning", "AI engineers, machine learning, data science and research."),
    ("data", "Data and Analytics", "Data engineers, analysts and business intelligence."),
    ("software", "Software Engineering", "Backend, frontend, mobile, DevOps, testing and security."),
]

CITIES = (
    r"bengaluru|bangalore|hyderabad|pune|chennai|mumbai|delhi|gurugram|gurgaon|noida|kolkata|ahmedabad|kochi|cochin|"
    r"thiruvananthapuram|trivandrum|jaipur|indore|coimbatore|chandigarh|mohali|mysuru|mysore|mangaluru|mangalore|"
    r"nagpur|vadodara|surat|bhubaneswar|visakhapatnam|vizag|lucknow|goa|karnataka|telangana|maharashtra|"
    r"tamil nadu|haryana|uttar pradesh|kerala|gujarat"
)
INDIA = re.compile(rf"\b(india|{CITIES})\b", re.I)
NO_PLACE = re.compile(r"hybrid|in[- ]office|on[- ]?site|distributed|flexible|multiple locations", re.I)
REMOTE = re.compile(r"\b(remote|anywhere|work from home|wfh)\b", re.I)
ELSEWHERE = re.compile(
    r"\b(australia|new zealand|japan|korea|china|taiwan|singapore|indonesia|philippines|vietnam|thailand|malaysia|emea|europe|uk|germany|france|"
    r"us|usa|au|nz|sg|united states|canada|latam|americas|brazil|mexico)\b", re.I)
WORLD = re.compile(r"\b(anywhere|worldwide|global|globally|apac|asia)\b", re.I)

ENTRY = re.compile(r"\b(interns?|internships?|trainees?|apprentice(ship)?|freshers?|new[- ]grads?|(new|recent|fresh) graduates?|graduate (engineer|software|program(me)?|trainee)|campus|university grad(uate)?|early careers?|entry[- ]level)\b", re.I)
EARLY = re.compile(
    r"\b(junior|jr|associate (software|data|ai|ml|cloud|platform|product|technical|technology|security|support|devops|qa|test|systems?|web|mobile)?\s*[\w ]{0,20}(engineer|developer|scientist|analyst)|"
    r"(engineer|developer|analyst|scientist|sde|sdet|swe)[ -]*(i|1|l1)(?![\w/])|[01]\s*(-|–|to)\s*[123]\s*\+?\s*(years?|yrs?|yoe))\b", re.I)
LATER = re.compile(r"\b(senior|sr|staff|lead|principal|manager|director|head|architect)\b", re.I)
AI = re.compile(r"\b(ai|a\.i\.|ml|mlops|llms?|llmops|nlp|gen[- ]?ai|artificial intelligence|machine learning|deep learning|computer vision|generative|agentic|data scien(ce|tists?)|applied scientists?|research (scientists?|engineers?)|prompt engineers?|speech)\b(?<!threat research engineer)", re.I)
DATA = re.compile(r"\b(data|analytics|analyst|bi|business intelligence|etl)\b", re.I)
ROLE = re.compile(r"\b(engineers?|engineering|developers?|data scientists?|applied scientists?|research scientists?|(ai|ml|nlp|machine learning|decision) scientists?|architects?|programmers?|sdes?|sdets?|sre|devops|mlops|researchers?|qa|testers?|full[- ]?stack|back[- ]?end|front[- ]?end|android|ios|data analysts?|business intelligence|analytics|data science|machine learning)\b", re.I)
NOT_TECH = re.compile(
    r"\b(sales|account (executive|manager|director)|pre[- ]?sales|recruit\w*|talent|marketing|counsel|legal|customer success|business development|"
    r"payroll|finance|financial|accountant|accounting|human resources|hr|copywriter|content writer|civil|mechanical|electrical engineer|"
    r"facilities|site engineer|field (service|application)|procurement|supply chain|tax|audit(or)?|risk analyst|credit|"
    r"product (manager|management|lead|owner|director)|(program|programme|project|delivery) (manager|management|lead)|head of product|"
    r"plant|manufacturing|production engineer|process engineer|mechatronics?|powertrain|e-?axle|vehicle|hydraulics?|emc|cad|pcb|battery|warehouse)\b", re.I)


def classify(title: str) -> str | None:
    if NOT_TECH.search(title) or not ROLE.search(title):
        return None
    if ENTRY.search(title) or (EARLY.search(title) and not LATER.search(title)):
        return "starters"
    if AI.search(title):
        return "ai"
    if DATA.search(title) and not re.search(r"\b(database|data ?cent(er|re))\b", title, re.I):
        return "data"
    return "software"


def in_india(places: list[str], remote: bool | None, country: str = "") -> bool:
    if country.lower() in ("in", "ind", "india") or any(INDIA.search(p) for p in places):
        return True
    text = " ".join(places)
    if not (remote or REMOTE.search(text)):
        return False
    rest = re.sub(r"[\W_]+", " ", REMOTE.sub(" ", WORLD.sub(" ", text))).strip()
    return bool(WORLD.search(text)) and not rest


def day(value: object) -> str | None:
    if isinstance(value, (int, float)):
        return dt.datetime.fromtimestamp(value / 1000, dt.timezone.utc).date().isoformat()
    if isinstance(value, str) and re.match(r"\d{4}-\d{2}-\d{2}", value):
        return value[:10]
    return None


def greenhouse(data: dict, board: str) -> list[dict]:
    if any(NO_PLACE.fullmatch(((j.get("location") or {}).get("name") or "").strip()) for j in data["jobs"]) and not any("offices" in j for j in data["jobs"]):
        # Some companies write only "Hybrid" as the place. The city is then in the offices, which need a longer answer.
        data = fetch(BOARDS["greenhouse"][0].format(quote(board, safe="")) + "?content=true") or data
    out = []
    for j in data["jobs"]:
        place = (j.get("location") or {}).get("name") or ""
        offices = [o.get("location") or o.get("name") or "" for o in j.get("offices") or []] if NO_PLACE.fullmatch(place.strip()) else []
        out.append({"title": j["title"], "url": j["absolute_url"], "posted": day(j.get("first_published") or j.get("updated_at")),
                    "places": offices or [place], "remote": None, "country": ""})
    return out


def lever(data: list, board: str) -> list[dict]:
    out = []
    for j in data:
        c = j.get("categories") or {}
        out.append({"title": j["text"], "url": j["hostedUrl"], "posted": day(j.get("createdAt")),
                    "places": c.get("allLocations") or [c.get("location") or ""], "remote": j.get("workplaceType") == "remote", "country": j.get("country") or ""})
    return out


def ashby(data: dict, board: str) -> list[dict]:
    out = []
    for j in data["jobs"]:
        if j.get("isListed") is False:
            continue
        places = [j.get("location") or ""] + [s.get("location") or "" for s in j.get("secondaryLocations") or []]
        out.append({"title": j["title"], "url": j["jobUrl"], "posted": day(j.get("publishedAt")), "places": places, "remote": j.get("isRemote"), "country": ""})
    return out


def smartrecruiters(data: dict, board: str) -> list[dict]:
    if not data["content"] and not data.get("totalFound"):
        # This board also answers for companies that do not exist, with an empty list.
        print(f"{board}: SmartRecruiters has no jobs in India for this id. Check the spelling.")
    content = list(data["content"])
    while len(content) < min(data.get("totalFound") or 0, 1000):
        page = fetch(BOARDS["smartrecruiters"][0].format(quote(board, safe="")) + f"&offset={len(content)}") or {}
        if not page.get("content"):
            break
        content += page["content"]
    data = {"content": content}
    out = []
    for j in data["content"]:
        where = j.get("location") or {}
        out.append({"title": j["name"], "url": f"https://jobs.smartrecruiters.com/{quote(board)}/{j['id']}", "posted": day(j.get("releasedDate")),
                    "places": [", ".join(filter(None, (where.get("city"), "India" if where.get("country") == "in" else where.get("country"))))],
                    "remote": where.get("remote"), "country": where.get("country") or ""})
    return out


BOARDS = {
    "greenhouse": ("https://boards-api.greenhouse.io/v1/boards/{}/jobs", greenhouse, "https://job-boards.greenhouse.io/{}"),
    "lever": ("https://api.lever.co/v0/postings/{}?mode=json", lever, "https://jobs.lever.co/{}"),
    "ashby": ("https://api.ashbyhq.com/posting-api/job-board/{}", ashby, "https://jobs.ashbyhq.com/{}"),
    "smartrecruiters": ("https://api.smartrecruiters.com/v1/companies/{}/postings?country=in&limit=100", smartrecruiters, "https://jobs.smartrecruiters.com/{}"),
}


def fetch(url: str) -> object | None:
    request = urllib.request.Request(url, headers={"Accept": "application/json", "User-Agent": "awesome-tech-jobs-india (+https://github.com/karthikrshet/awesome-tech-jobs-india)"})
    for wait in (*RETRY_AFTER, None):
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                return json.load(response)
        except urllib.error.HTTPError as error:
            if error.code == 404:
                return None
            if wait is None or (error.code < 500 and error.code != 429):
                raise
        except (urllib.error.URLError, TimeoutError):
            if wait is None:
                raise
        time.sleep(wait)


def clean(text: str) -> str:
    text = re.sub(r"<[^>]*>|\bhttps?:\S*|\bwww\.\S*", " ", text)
    text = re.sub(r"\s+", " ", text).strip()
    return re.sub(r"([\\`*_\[\]<>|])", r"\\\1", text)


def places_text(places: list[str]) -> str:
    names = []
    for place in places:
        for part in re.split(r"\s*[;|/]\s*", place):
            part = re.sub(r"\s+", " ", part).strip(" ,-")
            part = part[:1].upper() + part[1:]
            if part and part.lower() not in (n.lower() for n in names):
                names.append(part)
    indian = [n for n in names if INDIA.search(n)] or names
    return "; ".join(indian[:3]) + (f" and {len(indian) - 3} more" if len(indian) > 3 else "")


def too_old(posted: str, today: dt.date) -> bool:
    return (today - dt.date.fromisoformat(posted)).days > MAX_AGE_DAYS


def select(company: dict, raw: list[dict], today: dt.date) -> list[dict]:
    """Keep the tech jobs in India, one line per title, newest first."""
    kept: dict[str, dict] = {}
    for job in sorted(raw, key=lambda j: j["posted"] or "", reverse=True):
        section = classify(job["title"])
        if not section or not job["posted"] or not in_india(job["places"], job["remote"], job["country"]):
            continue
        if not any(INDIA.search(p) for p in job["places"]) and job["country"].lower() not in ("in", "ind", "india") and ELSEWHERE.search(job["title"]):
            continue  # "Remote, APAC", but the title says that it is for Japan
        if too_old(job["posted"], today) or urlsplit(job["url"]).scheme != "https":
            continue
        title = re.sub(r"\s+", " ", job["title"]).strip()
        same = kept.get(title.lower())
        if same:
            same["places"] += job["places"]
        else:
            kept[title.lower()] = {"company": company["name"], "title": title, "section": section, "posted": job["posted"], "url": job["url"], "places": list(job["places"])}
    return [{**{k: v for k, v in j.items() if k != "places"}, "location": places_text(j["places"])} for j in kept.values()]


def read_board(company: dict, today: dt.date) -> tuple[dict, list[dict] | None, str | None]:
    url, parse, _ = BOARDS[company["board"]]
    try:
        data = fetch(url.format(quote(company["id"], safe="")))
        if data is None:
            return company, None, "has no public board with this id"
        raw = parse(data, company["id"])
        jobs = select(company, raw, today)
        place = sum(in_india(j["places"], j["remote"], j["country"]) for j in raw)
        old = sum(bool(classify(j["title"]) and j["posted"] and in_india(j["places"], j["remote"], j["country"]) and too_old(j["posted"], today)) for j in raw)
        examples = "; ".join(f"{j['title']} ({j['location']})" for j in jobs[:3])
        print(f"{company['name']}: {len(raw)} open, {place} in India, {len(jobs)} new tech jobs, {old} older than {MAX_AGE_DAYS} days" + (f". {examples}" if examples else ""))
        return company, jobs, None
    except (urllib.error.URLError, TimeoutError, KeyError, TypeError, AttributeError, ValueError) as error:
        return company, None, f"could not be read ({type(error).__name__}: {error})"


def check_companies(companies: object) -> list[str]:
    if not isinstance(companies, list):
        return ["companies.json must hold a list"]
    problems, seen = [], {}
    for number, c in enumerate(companies, 1):
        if not isinstance(c, dict) or set(c) != {"name", "board", "id"} or not all(isinstance(v, str) and v.strip() == v and v for v in c.values()):
            problems.append(f"entry {number}: use exactly name, board and id")
            continue
        if c["board"] not in BOARDS:
            problems.append(f"{c['name']}: board must be one of {', '.join(BOARDS)}")
        if not re.fullmatch(r"[A-Za-z0-9._ -]{1,80}", c["id"]):
            problems.append(f"{c['name']}: the id has characters that no board uses")
        if re.search(r"[\\`*_\[\]<>|\n]", c["name"]):
            problems.append(f"{c['name']}: the name must be plain text")
        for key in (c["name"].lower(), c["board"] + ":" + c["id"].lower()):
            if key in seen:
                problems.append(f"{c['name']}: already in the list")
                break
            seen[key] = number
    names = [c["name"].lower() for c in companies if isinstance(c, dict) and isinstance(c.get("name"), str)]
    if names != sorted(names):
        problems.append("keep companies.json in the order of the alphabet")
    return problems


def table(jobs: list[dict]) -> str:
    lines = ["| Company | Role | Location | Posted |", "|---|---|---|---|"]
    shown, seen = [], Counter()
    for j in jobs:
        seen[j["company"]] += 1
        if seen[j["company"]] <= PER_COMPANY and len(shown) < ROWS:
            shown.append(j)
    for j in shown:
        url = quote(j["url"], safe=":/?#@!$&'*+,;=%~-._")
        lines.append(f"| {clean(j['company'])} | [{clean(j['title'])}]({url}) | {clean(j['location'])} | {dt.date.fromisoformat(j['posted']).strftime('%d %b')} |")
    if len(jobs) > len(shown):
        lines.append(f"\nThis table shows {len(shown)} of {len(jobs)} jobs, with the newest first and at most {PER_COMPANY} from one company. All of them are in [jobs.json](jobs.json).")
    return "\n".join(lines)


def fill(text: str, marker: str, content: str) -> str:
    start, end = f"<!-- {marker}:start -->", f"<!-- {marker}:end -->"
    if text.count(start) != 1 or text.count(end) != 1:
        raise SystemExit(f"README.md needs {start} and {end} exactly once")
    return text.split(start)[0] + start + "\n" + content + "\n" + end + text.split(end)[1]


def write_readme(text: str, jobs: list[dict], companies: list[dict], today: dt.date) -> str:
    hiring = {j["company"] for j in jobs}
    text = fill(text, "count", f"**Open jobs: {len(jobs)}. Companies hiring: {len(hiring)}.** Updated on {today.strftime('%d %B %Y')}.")
    summary = "\n".join(f"| [{title}](#{title.lower().replace(' ', '-')}) | {sum(j['section'] == key for j in jobs)} |" for key, title, _ in SECTIONS)
    text = fill(text, "summary", "| Section | Open jobs |\n|---|---|\n" + summary)
    for key, _, _ in SECTIONS:
        rows = [j for j in jobs if j["section"] == key]
        text = fill(text, key, table(rows) if rows else "_No open jobs here today._")
    links = [f"[{c['name']}]({BOARDS[c['board']][2].format(quote(c['id'], safe=''))})" for c in companies]
    return fill(text, "companies", f"{len(companies)} companies: " + ", ".join(links) + ".")


def added_since(ref: str, companies: list[dict]) -> list[dict]:
    old = subprocess.run(["git", "show", f"{ref}:companies.json"], cwd=ROOT, capture_output=True, text=True)
    before = json.loads(old.stdout) if old.returncode == 0 else []
    return [c for c in companies if c not in before]


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("command", choices=("check", "update"))
    parser.add_argument("--new-since", metavar="REF")
    args = parser.parse_args(argv)

    companies = json.loads(COMPANIES.read_text(encoding="utf-8"))
    problems = check_companies(companies)
    if problems:
        print("Please fix this:\n" + "\n".join("- " + p for p in problems))
        return 1
    today = dt.datetime.now(INDIA_TIME).date()
    wanted = companies if args.command == "update" else added_since(args.new_since, companies) if args.new_since else []
    with ThreadPoolExecutor(max_workers=6) as pool:
        results = list(pool.map(lambda c: read_board(c, today), wanted))
    problems = [f"{c['name']} ({c['board']}: {c['id']}) {why}" for c, _, why in results if why]

    if args.command == "update":
        if wanted and len(problems) > len(wanted) / 2:
            print("More than half of the boards could not be read, so nothing was changed.\n" + "\n".join("- " + p for p in problems))
            return 1
        old = json.loads(JOBS.read_text(encoding="utf-8")) if JOBS.exists() else []
        jobs = []
        for company, found, _ in results:
            # A board that cannot be read today keeps the jobs of yesterday, until they are too old.
            jobs += found if found is not None else [
                j for j in old if j["company"] == company["name"] and not too_old(j["posted"], today)]
        jobs.sort(key=lambda j: (j["company"].lower(), j["title"].lower()))
        jobs.sort(key=lambda j: j["posted"], reverse=True)
        JOBS.write_text(json.dumps(jobs, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
        README.write_text(write_readme(README.read_text(encoding="utf-8"), jobs, companies, today), encoding="utf-8")
        print(f"{len(jobs)} jobs written")

    print(f"{len(companies)} companies, {len(wanted)} boards read")
    if problems:
        print("Please fix this:\n" + "\n".join("- " + p for p in problems))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
