import datetime as dt
import io
import json
import sys
import unittest
import urllib.error
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import jobs  # noqa: E402

TODAY = dt.date(2027, 1, 1)
ACME = {"name": "Acme", "board": "greenhouse", "id": "acme"}


def raw(title="Backend Engineer", place="Bengaluru, India", posted="2026-12-30", url="https://example.com/1", remote=None, country=""):
    return {"title": title, "url": url, "posted": posted, "places": [place], "remote": remote, "country": country}


class Classify(unittest.TestCase):
    def test_sections(self):
        for title, section in {
            "Software Engineer Intern": "starters", "Graduate Engineer Trainee": "starters", "Machine Learning Intern - Engineering": "starters",
            "New Grad Software Engineer 2027": "starters", "SDE 1": "starters", "Data Engineer I (R-20408)": "starters", "Associate Data Scientist": "starters",
            "Associate Technical Support Engineer(BBA/BA)": "starters", "Site Reliability Engineer (1 to 3 Years) - Pune": "starters", "Junior Developer": "starters",
            "Senior Software Engineer I": "software", "Associate Staff Engineer": "software", "Software Engineer II": "software", "Technical Support Engineer I/II": "software",
            "Associate Lead Data Scientist": "ai", "Backend Engineer (10-13 years)": "software", "Threat Research Engineer": "software", "Senior AI Engineer": "ai", "Data Scientist II": "ai", "Applied Scientist, NLP": "ai",
            "GenAI Developer": "ai", "Research Engineer": "ai", "Data Engineer": "data", "Senior Data Analyst": "data", "Analytics Engineer": "data",
            "SDE 2 - Backend": "software", "Android Developer": "software", "Site Reliability Engineer": "software", "QA Engineer": "software",
            "Security Engineer": "software", "Database Engineer": "software", "Engineering Manager": "software", "Internal Tools Engineer": "software",
            "International Payments Engineer": "software", "Data Center Engineer": "software",
        }.items():
            with self.subTest(title):
                self.assertEqual(jobs.classify(title), section)

    def test_other_jobs_are_left_out(self):
        for title in ("Account Executive", "AI Sales Engineer", "Technical Recruiter, Engineering", "Marketing Intern", "Office Manager",
                      "Legal Counsel, AI", "Scientist - Chemistry", "Financial Data Analyst", "Civil Engineer", "Customer Success Engineer", "Designer",
                      "Senior Product Manager - Data Science", "Engineering Program Manager", "Plant Quality Engineer", "eAxle Validation Engineer"):
            with self.subTest(title):
                self.assertIsNone(jobs.classify(title))


class India(unittest.TestCase):
    def test_places(self):
        for place, remote, expected in (
            ("Bengaluru", None, True), ("Remote - India", None, True), ("Hybrid - Gurugram, Haryana", None, True), ("Remote", None, False),
            ("Remote - Global", None, True), ("Anywhere", None, True), ("Remote - US", True, False), ("Remote, APAC", None, True),
            ("Indianapolis, Indiana", None, False), ("London", None, False), ("Remote (Worldwide, US hours)", None, False), ("New York, Global", True, False),
            ("Delhi, New York", None, True), ("Global", None, False), ("", None, False), ("", True, False),
        ):
            with self.subTest(place):
                self.assertEqual(jobs.in_india([place], remote), expected)
        self.assertTrue(jobs.in_india(["Somewhere"], False, "in"))


class Boards(unittest.TestCase):
    def test_greenhouse(self):
        data = {"jobs": [{"title": "SDE", "absolute_url": "https://a.example/1", "first_published": "2026-12-20T10:00:00-05:00", "updated_at": "2026-12-31T00:00:00Z", "location": {"name": "Pune"}},
                         {"title": "SRE", "absolute_url": "https://a.example/2", "updated_at": "2026-12-31T00:00:00Z", "location": None}]}
        first, second = jobs.greenhouse(data, "acme")
        self.assertEqual((first["posted"], first["places"]), ("2026-12-20", ["Pune"]))
        self.assertEqual((second["posted"], second["places"]), ("2026-12-31", [""]))

    def test_greenhouse_city_in_the_offices(self):
        short = {"jobs": [{"title": "SDE", "absolute_url": "https://a.example/1", "updated_at": "2026-12-20T10:00:00Z", "location": {"name": "Hybrid"}}]}
        full = {"jobs": [{**short["jobs"][0], "offices": [{"name": "Bengaluru", "location": "Bengaluru, India"}]}]}
        with mock.patch.object(jobs, "fetch", return_value=full) as fetched:
            self.assertEqual(jobs.greenhouse(short, "acme")[0]["places"], ["Bengaluru, India"])
        self.assertIn("content=true", fetched.call_args[0][0])

    def test_lever(self):
        data = [{"text": "SDE", "hostedUrl": "https://jobs.lever.co/acme/1", "createdAt": 1798675200000, "workplaceType": "remote", "country": "IN", "categories": {"location": "Pune", "allLocations": ["Pune", "Delhi"]}}]
        job = jobs.lever(data, "acme")[0]
        self.assertEqual((job["places"], job["remote"], job["country"]), (["Pune", "Delhi"], True, "IN"))
        self.assertEqual(job["posted"], "2026-12-31")

    def test_ashby(self):
        data = {"jobs": [{"title": "SDE", "jobUrl": "https://jobs.ashbyhq.com/acme/1", "publishedAt": "2026-12-01T00:00:00Z", "location": "London", "secondaryLocations": [{"location": "Bengaluru"}], "isRemote": False},
                         {"title": "Secret", "jobUrl": "https://jobs.ashbyhq.com/acme/2", "isListed": False}]}
        found = jobs.ashby(data, "acme")
        self.assertEqual(len(found), 1)
        self.assertEqual(found[0]["places"], ["London", "Bengaluru"])

    def test_smartrecruiters(self):
        data = {"content": [{"id": "77", "name": "SDE", "releasedDate": "2026-12-01T00:00:00.000Z", "location": {"city": "Chennai", "country": "in", "remote": False}}]}
        job = jobs.smartrecruiters(data, "Acme1")[0]
        self.assertEqual((job["url"], job["places"]), ("https://jobs.smartrecruiters.com/Acme1/77", ["Chennai, India"]))


    def test_smartrecruiters_pages(self):
        def job(n):
            return {"id": str(n), "name": "SDE", "releasedDate": "2026-12-01T00:00:00Z", "location": {"city": "Pune", "country": "in"}}
        with mock.patch.object(jobs, "fetch", side_effect=[{"content": [job(3)]}]) as fetched:
            self.assertEqual(len(jobs.smartrecruiters({"totalFound": 3, "content": [job(1), job(2)]}, "Acme")), 3)
        self.assertIn("offset=2", fetched.call_args[0][0])


class Select(unittest.TestCase):
    def test_filters(self):
        found = jobs.select(ACME, [raw(), raw(title="Recruiter"), raw(title="Old Engineer", posted="2026-08-01"), raw(title="Far Engineer", place="Berlin"),
                                   raw(title="Undated Engineer", posted=None), raw(title="Odd Engineer", url="javascript:alert(1)")], TODAY)
        self.assertEqual([j["title"] for j in found], ["Backend Engineer"])

    def test_remote_jobs_for_other_countries(self):
        found = jobs.select(ACME, [raw(title="SecOps Engineer (Japan)", place="Remote, APAC"), raw(title="Spark Engineer", place="Remote, APAC"), raw(title="Accountant, US payroll systems")], TODAY)
        self.assertEqual([j["title"] for j in found], ["Spark Engineer"])

    def test_one_line_for_the_same_title(self):
        found = jobs.select(ACME, [raw(place="Pune, India", posted="2026-12-01", url="https://example.com/old"), raw(), raw(place="Berlin")], TODAY)
        self.assertEqual(len(found), 1)
        self.assertEqual((found[0]["url"], found[0]["location"]), ("https://example.com/1", "Bengaluru, India; Pune, India"))


class Companies(unittest.TestCase):
    def test_mistakes(self):
        self.assertEqual(jobs.check_companies([ACME]), [])
        beta = {"name": "Beta", "board": "lever", "id": "beta"}
        for wrong in ({}, [ACME, ACME], [{**ACME, "board": "naukri"}], [{**ACME, "id": "a/../b"}], [{**ACME, "extra": "x"}], [{**ACME, "name": 5}],
                      [{**ACME, "name": "[x](y)"}], [beta, ACME], ["Acme"], [ACME, {**ACME, "name": "Acme 2"}]):
            with self.subTest(wrong):
                self.assertTrue(jobs.check_companies(wrong))

    def test_real_file(self):
        self.assertEqual(jobs.check_companies(json.loads(jobs.COMPANIES.read_text(encoding="utf-8"))), [])


class Readme(unittest.TestCase):
    def text(self):
        return "".join(f"<!-- {m}:start -->\n<!-- {m}:end -->\n" for m in ("count", "summary", "companies", *(k for k, _, _ in jobs.SECTIONS)))

    def test_text_from_a_board_cannot_change_the_page(self):
        bad = jobs.select(ACME, [raw(title="Engineer | <img src=x> [click](https://evil.example)", url="https://example.com/a) [b](c")], TODAY)
        page = jobs.write_readme(self.text(), bad, [ACME], TODAY)
        row = next(line for line in page.splitlines() if line.startswith("| Acme"))
        self.assertNotIn("<img", row)
        self.assertNotIn("evil", row)
        self.assertEqual(row.replace("\\|", "").count("|"), 5)
        self.assertIn("https://example.com/a%29%20%5Bb%5D%28c", row)

    def test_writing_twice_changes_nothing(self):
        once = jobs.write_readme(self.text(), jobs.select(ACME, [raw()], TODAY), [ACME], TODAY)
        self.assertEqual(jobs.write_readme(once, jobs.select(ACME, [raw()], TODAY), [ACME], TODAY), once)
        self.assertIn("**Open jobs: 1. Companies hiring: 1.**", once)

    def test_long_sections_are_cut(self):
        many = [{"company": "Acme", "title": f"Engineer {n}", "section": "software", "posted": "2026-12-30", "url": "https://example.com", "location": "Pune"} for n in range(130)]
        self.assertIn("shows 8 of 130 jobs", jobs.table(many))
        for n, job in enumerate(many):
            job["company"] = f"Company {n % 20}"
        self.assertIn("shows 100 of 130 jobs", jobs.table(many))


class Fetch(unittest.TestCase):
    def fetch(self, *answers):
        with mock.patch.object(jobs.urllib.request, "urlopen", side_effect=answers) as opened, mock.patch.object(jobs.time, "sleep"):
            try:
                return jobs.fetch("https://example.com"), opened.call_count
            except urllib.error.HTTPError as error:
                return error.code, opened.call_count

    def error(self, code):
        return urllib.error.HTTPError("https://example.com", code, "", {}, None)

    def test_retries(self):
        self.assertEqual(self.fetch(self.error(503), self.error(429), io.BytesIO(b"[]")), ([], 3))
        self.assertEqual(self.fetch(self.error(404)), (None, 1))
        self.assertEqual(self.fetch(self.error(403)), (403, 1))
        self.assertEqual(self.fetch(*[self.error(500)] * 9), (500, 4))


if __name__ == "__main__":
    unittest.main()
