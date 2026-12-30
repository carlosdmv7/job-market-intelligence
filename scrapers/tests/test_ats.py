"""Data roles from employers' own job boards."""

from __future__ import annotations

import pytest

from jmi_core.schema import JobSource
from jmi_core.settings import Settings
from jmi_scrapers.ats import AtsScraper, Employer, load_employers, pick_site

GREENHOUSE = Employer("greenhouse", "intercom", "Intercom")
ASHBY = Employer("ashby", "wayflyer", "Wayflyer")


def _greenhouse(**overrides) -> dict:
    record = {
        "id": 8211426,
        "title": "Senior Data Scientist - Growth",
        "absolute_url": "https://job-boards.greenhouse.io/intercom/jobs/8211426",
        "location": {"name": "Dublin, Ireland"},
        "offices": [{"name": "Dublin, Ireland", "location": "Dublin, Ireland"}],
        "company_name": "Fin",
        "first_published": "2026-09-21T09:15:44-04:00",
        "content": "&lt;p&gt;We use &lt;strong&gt;dbt&lt;/strong&gt; and Snowflake.&lt;/p&gt;",
    }
    return {**record, **overrides}


def _ashby(**overrides) -> dict:
    record = {
        "id": "ee8e3e34",
        "title": "Analytics Engineer",
        "location": "Dublin",
        "secondaryLocations": [],
        "address": {"postalAddress": {"addressCountry": "Ireland"}},
        "isRemote": False,
        "publishedAt": "2026-07-17T14:01:12.096+00:00",
        "jobUrl": "https://jobs.ashbyhq.com/wayflyer/ee8e3e34",
        "applyUrl": "https://jobs.ashbyhq.com/wayflyer/ee8e3e34/application",
        "descriptionHtml": "<p>SQL, dbt, Looker.</p>",
        "employmentType": "FullTime",
        "compensation": {"compensationTierSummary": "€70K - €90K"},
    }
    return {**record, **overrides}


class FakeHttp:
    """Answers by URL. A key is a fragment of the URL, and all params are kept."""

    def __init__(self, answers: dict) -> None:
        self.answers = answers
        self.calls: list[tuple[str, dict]] = []

    def _answer(self, url, params):
        self.calls.append((url, params or {}))
        for fragment in sorted(self.answers, key=len, reverse=True):
            if fragment in url:
                answer = self.answers[fragment]
                return answer(params or {}) if callable(answer) else answer
        raise RuntimeError(f"404 for {url}")  # an employer that left its ATS

    def get_json(self, url, *, params=None, headers=None):
        return self._answer(url, params)

    def get_text(self, url, *, params=None, headers=None):
        return self._answer(url, params)


def _scrape(answers: dict, *employers: Employer, limit: int = 100):
    http = FakeHttp(answers)
    scraper = AtsScraper(Settings(), employers=employers, http=http)
    return list(scraper.scrape(limit)), http


@pytest.mark.parametrize(
    ("sites", "expected"),
    [
        (["Dublin, Ireland"], ("Dublin, Ireland", "IE")),
        (["Remote - UK / IE"], ("IE", "IE")),
        (["Zurich / Berlin"], ("Berlin", "DE")),
        (["London; Dublin"], ("Dublin", "IE")),  # the role can be held from Ireland
        (["Belfast; Dublin"], ("Dublin", "IE")),
        (["Belfast, Northern Ireland"], None),  # the UK
        (["Dublin, OH"], None),
        (["Dublin, California"], None),
        ([None, "Amsterdam (HQ)"], ("Amsterdam (HQ)", "NL")),
        (["Boadilla del Monte, Madrid"], ("Boadilla del Monte, Madrid", "ES")),
        (["Remote - EMEA"], ("Remote - EMEA", None)),  # open to every market we follow
        (["Remote - EMEA", "Stockholm"], ("Stockholm", "SE")),  # a country says more
        (["Paris, Europe"], None),
        (["Remote"], None),  # from where, it does not say
        ([], None),
    ],
)
def test_pick_site(sites, expected):
    assert pick_site(sites) == expected


def test_greenhouse():
    [p], _ = _scrape({"/intercom/": {"jobs": [_greenhouse()]}}, GREENHOUSE)
    assert p.source is JobSource.ATS
    assert p.source_job_id == "greenhouse:intercom:8211426"
    assert p.country_code == "IE"
    assert p.company_name == "Fin"  # the board's own current name wins
    assert p.description_raw == "<p>We use <strong>dbt</strong> and Snowflake.</p>"
    assert p.posted_at is not None and p.posted_at.year == 2026
    assert "content" not in p.raw_payload  # stored once, as description_raw


def test_greenhouse_judges_the_listings_own_site_not_the_jobs_offices():
    jobs = [
        _greenhouse(id=1, location={"name": "Lisbon, Portugal"}),  # also open in Dublin
        _greenhouse(id=2, location=None),
    ]
    kept, _ = _scrape({"/intercom/": {"jobs": jobs}}, GREENHOUSE)
    assert [p.source_job_id for p in kept] == ["greenhouse:intercom:2"]


def test_ashby():
    [p], _ = _scrape({"/wayflyer": {"jobs": [_ashby()]}}, ASHBY)
    assert p.source_job_id == "ashby:wayflyer:ee8e3e34"
    assert (p.country_code, p.location_raw) == ("IE", "Dublin, Ireland")
    assert p.company_name == "Wayflyer"
    assert p.apply_url.endswith("/application")
    assert p.salary_raw == "€70K - €90K"
    assert p.employment_type_raw == "FullTime"


def test_ashby_reads_secondary_locations():
    job = _ashby(location="London", address={}, secondaryLocations=[{"location": "Dublin"}])
    [p], _ = _scrape({"/wayflyer": {"jobs": [job]}}, ASHBY)
    assert p.location_raw == "Dublin"


def test_ashby_country_is_not_pinned_on_the_last_of_several_places():
    job = _ashby(
        location="London; Dublin", address={"postalAddress": {"addressCountry": "United Kingdom"}}
    )
    [p], _ = _scrape({"/wayflyer": {"jobs": [job]}}, ASHBY)
    assert p.country_code == "IE"


def test_lever():
    job = {
        "id": "a1",
        "text": "Data Engineer",
        "hostedUrl": "https://jobs.lever.co/tinybird/a1",
        "categories": {"location": "Madrid", "commitment": "Full-time"},
        "description": "<p>Intro</p>",
        "lists": [{"text": "Requirements", "content": "<li>SQL</li>"}],
        "workplaceType": "remote",
        "createdAt": 1766000000000,
        "salaryRange": {"min": 50000, "max": 60000, "currency": "EUR", "interval": "per-year"},
    }
    [p], http = _scrape({"/postings/tinybird": [job]}, Employer("lever_eu", "tinybird", "Tinybird"))
    assert http.calls[0][0].startswith("https://api.eu.lever.co/")
    assert p.description_raw == "<p>Intro</p>\n<h3>Requirements</h3><li>SQL</li>"
    assert p.is_remote_raw is True
    assert p.posted_at.year == 2025
    assert p.salary_raw == "EUR 50000-60000 per-year"
    assert "lists" not in p.raw_payload


def test_recruitee():
    offer = {
        "id": 7,
        "title": "Data Analyst",
        "careers_url": "https://funda.recruitee.com/o/data-analyst",
        "city": "Amsterdam",
        "country": "Netherlands",
        "description": "<p>We</p>",
        "requirements": "<p>dbt</p>",
        "published_at": "2026-12-01 10:00:00 UTC",
        "salary": {"min": None, "max": None},
    }
    [p], _ = _scrape(
        {"funda.recruitee.com": {"offers": [offer]}}, Employer("recruitee", "funda", "Funda")
    )
    assert (p.location_raw, p.country_code) == ("Amsterdam, Netherlands", "NL")
    assert p.description_raw == "<p>We</p>\n<p>dbt</p>"
    assert p.salary_raw is None
    assert p.posted_at.day == 1


def test_workable():
    job = {
        "shortcode": "X1",
        "title": "BI Developer",
        "url": "https://apply.workable.com/j/X1",
        "city": "Barcelona",
        "country": "Spain",
        "description": "<p>Power BI</p>",
        "published_on": "2026-12-01",
    }
    data = {"name": "Treatwell", "jobs": [job]}
    [p], _ = _scrape({"/accounts/treatwell": data}, Employer("workable", "treatwell", "x"))
    assert (p.company_name, p.country_code) == ("Treatwell", "ES")


def test_smartrecruiters_asks_per_country_and_reads_the_text_of_kept_roles_only():
    def listing(params):
        if params["country"] != "nl":
            return {"totalFound": 0, "content": []}
        jobs = [
            {"id": "1", "name": "Data Engineer", "location": {"city": "Utrecht", "country": "nl"}},
            {"id": "2", "name": "Plumber", "location": {"city": "Utrecht", "country": "nl"}},
        ]
        # Two pages of one job each.
        return {"totalFound": 2, "content": [jobs[params["offset"] // 100]]}

    detail = {"jobAd": {"sections": {"q": {"title": "You", "text": "<p>SQL</p>"}, "v": {}}}}
    [p], http = _scrape(
        {"/veolia/postings": listing, "/veolia/postings/1": detail},
        Employer("smartrecruiters", "veolia", "Veolia"),
    )
    assert p.location_raw == "Utrecht, Netherlands"
    assert p.description_raw == "<h3>You</h3><p>SQL</p>"
    assert not [url for url, _ in http.calls if url.endswith("/2")]


def test_personio_fills_a_missing_text_from_the_english_feed():
    def feed(params):
        text = (
            "<jobDescriptions><jobDescription><name>Tasks</name>"
            "<value><![CDATA[<p>dbt</p>]]></value></jobDescription></jobDescriptions>"
        )
        return (
            "<?xml version='1.0'?><workzag-jobs><position><id>9</id><office>Utrecht</office>"
            "<name>Data Architect</name><createdAt>2026-10-02T09:00:00+00:00</createdAt>"
            f"{text if params.get('language') == 'en' else ''}</position></workzag-jobs>"
        )

    [p], _ = _scrape({"macaw.jobs.personio.de": feed}, Employer("personio", "macaw", "Macaw"))
    assert p.description_raw == "<h3>Tasks</h3><p>dbt</p>"
    assert p.source_url == "https://macaw.jobs.personio.de/job/9"


def test_personio_does_not_mix_languages_when_another_job_lacks_text():
    def position(job, text):
        body = f"<jobDescription><name>T</name><value>{text}</value></jobDescription>"
        return (
            f"<position><id>{job}</id><office>Utrecht</office><name>Data Engineer</name>"
            f"<jobDescriptions>{body if text else ''}</jobDescriptions></position>"
        )

    def feed(params):
        english = params.get("language") == "en"
        jobs = position(1, "ours" if english else "onze") + position(2, "two" if english else "")
        return f"<workzag-jobs>{jobs}</workzag-jobs>"

    kept, _ = _scrape({"macaw.jobs.personio.de": feed}, Employer("personio", "macaw", "Macaw"))
    assert [p.description_raw for p in kept] == ["<h3>T</h3>onze", "<h3>T</h3>two"]


def test_one_unreadable_advert_does_not_cost_the_employer_its_others():
    def listing(params):
        place = {"city": "Utrecht", "country": "nl"}
        jobs = [{"id": i, "name": "Data Engineer", "location": place} for i in ("1", "2")]
        jobs = jobs if params["country"] == "nl" else []
        return {"totalFound": len(jobs), "content": jobs}

    detail = {"jobAd": {"sections": {"q": {"title": "You", "text": "SQL"}}}}
    employer = Employer("smartrecruiters", "veolia", "Veolia")
    kept, _ = _scrape({"/postings": listing, "/postings/2": detail}, employer)
    # "/postings/1" answers with the listing's KeyError, as a broken page would.
    assert [p.source_job_id for p in kept] == ["smartrecruiters:veolia:2"]


def test_a_board_name_is_not_part_of_the_company():
    [p], _ = _scrape(
        {"/intercom/": {"jobs": [_greenhouse(company_name="Rubrik Job Board")]}}, GREENHOUSE
    )
    assert p.company_name == "Rubrik"


def test_teamtailor():
    feed = """<rss xmlns:tt="https://teamtailor.com/locations"><channel><item>
      <title>Data Engineer</title><description>&lt;p&gt;SQL&lt;/p&gt;</description>
      <pubDate>Mon, 21 Dec 2026 10:00:00 +0100</pubDate><link>https://x/jobs/1</link>
      <guid>abc</guid><remoteStatus>hybrid</remoteStatus>
      <tt:locations><tt:location><tt:name>HQ</tt:name><tt:city>Stockholm</tt:city>
      <tt:country>Sweden</tt:country></tt:location></tt:locations></item></channel></rss>"""
    [p], _ = _scrape({"essiq.teamtailor.com": feed}, Employer("teamtailor", "essiq", "Essiq"))
    assert (p.location_raw, p.country_code) == ("HQ, Stockholm, Sweden", "SE")
    assert p.is_remote_raw is False
    assert p.posted_at.hour == 9  # UTC


def test_a_feed_with_a_document_type_is_refused():
    bomb = '<?xml version="1.0"?><!DOCTYPE x [<!ENTITY a "aaaa">]><rss>&a;</rss>'
    # A long comment first must not hide it.
    bomb = bomb.replace("<!DOCTYPE", f"<!-- {'x' * 2000} --><!DOCTYPE")
    ok = {"/wayflyer": {"jobs": []}, "/intercom/": {"jobs": []}}
    kept, _ = _scrape(
        {**ok, "bad.teamtailor.com": bomb}, Employer("teamtailor", "bad", "Bad"), ASHBY, GREENHOUSE
    )
    assert kept == []


@pytest.mark.parametrize(
    ("employer", "record"),
    [
        (GREENHOUSE, _greenhouse(title="Account Executive, Enterprise (German)")),
        (GREENHOUSE, _greenhouse(location={"name": "New York"}, offices=[])),
        (GREENHOUSE, _greenhouse(absolute_url=None)),
        (ASHBY, _ashby(title="Business Development Representative")),
        (ASHBY, _ashby(location="Lisbon", address={})),
    ],
)
def test_off_role_out_of_market_and_incomplete_jobs_are_dropped(employer, record):
    kept, _ = _scrape({f"/{employer.board}": {"jobs": [record]}}, employer)
    assert kept == []


def test_scrape_survives_a_missing_board_and_respects_the_limit():
    gone = Employer("greenhouse", "left-greenhouse", "Gone")
    answers = {
        "/intercom/": {"jobs": [_greenhouse(id=i) for i in range(1, 4)]},
        "/wayflyer": {"jobs": [_ashby()]},
    }
    assert len(_scrape(answers, gone, GREENHOUSE, ASHBY)[0]) == 4
    assert len(_scrape(answers, gone, GREENHOUSE, ASHBY, limit=2)[0]) == 2


def test_a_read_lists_every_open_role_and_a_failed_board_leaves_none():
    gone = Employer("greenhouse", "left-greenhouse", "Gone")
    # Two copies of one job, of which one is stored; both are still open.
    copies = [_greenhouse(id=1, internal_job_id=7), _greenhouse(id=2, internal_job_id=7)]
    http = FakeHttp({"/intercom/": {"jobs": copies}, "/wayflyer": {"jobs": []}})
    scraper = AtsScraper(Settings(), employers=(gone, GREENHOUSE, ASHBY), http=http)
    assert len(list(scraper.scrape(100))) == 1
    assert {r.board: r.listed_job_ids for r in scraper.board_reads} == {
        "greenhouse:intercom": ("greenhouse:intercom:1", "greenhouse:intercom:2"),
        "ashby:wayflyer": (),
    }


def test_a_board_cut_off_by_the_limit_is_not_a_read():
    http = FakeHttp({"/intercom/": {"jobs": [_greenhouse(id=i) for i in (1, 2, 3)]}})
    scraper = AtsScraper(Settings(), employers=(GREENHOUSE,), http=http)
    assert len(list(scraper.scrape(2))) == 2
    assert scraper.board_reads == []


def test_a_read_and_its_postings_give_a_job_the_same_id():
    http = FakeHttp({"/intercom/": {"jobs": [_greenhouse(id="7\n")]}})
    scraper = AtsScraper(Settings(), employers=(GREENHOUSE,), http=http)
    (posting,) = scraper.scrape(10)
    assert scraper.board_reads[0].listed_job_ids == (posting.source_job_id,)


def test_most_boards_failing_is_an_error_not_a_quiet_day():
    with pytest.raises(RuntimeError, match="2 of 3 boards"):
        _scrape(
            {"/wayflyer": {"jobs": []}},
            Employer("greenhouse", "a", "A"),
            Employer("lever", "b", "B"),
            ASHBY,
        )


def test_one_copy_is_kept_of_a_job_listed_once_per_site():
    copies = [
        _greenhouse(id=1, internal_job_id=77, location={"name": "Ireland"}),
        _greenhouse(id=2, internal_job_id=77, location={"name": "Cork, Ireland; Dublin, Ireland"}),
        _greenhouse(id=3, internal_job_id=78),
    ]
    kept, _ = _scrape({"/intercom/": {"jobs": copies}}, GREENHOUSE)
    assert [p.source_job_id for p in kept] == ["greenhouse:intercom:1", "greenhouse:intercom:3"]


def test_a_job_open_in_two_countries_is_kept_in_both():
    copies = [
        _greenhouse(id=1, internal_job_id=77, location={"name": "Berlin, Germany"}),
        _greenhouse(id=2, internal_job_id=77, location={"name": "Amsterdam, Netherlands"}),
        _greenhouse(id=3, internal_job_id=77, location={"name": "Munich, Germany"}),
    ]
    kept, _ = _scrape({"/intercom/": {"jobs": copies}}, GREENHOUSE)
    assert [p.country_code for p in kept] == ["DE", "NL"]


def test_every_board_in_the_seed_has_a_reader_and_a_name():
    employers = load_employers()
    readers = AtsScraper(Settings())._readers
    assert len({(e.ats, e.board.lower()) for e in employers}) == len(employers) > 200
    assert {e.ats for e in employers} <= set(readers)
    assert all(e.name.strip() for e in employers)
    assert not [e for e in employers if "sandbox" in e.name.lower()]
