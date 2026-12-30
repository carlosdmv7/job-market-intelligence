"""Data roles read from employers' own job boards.

Companies that hire through an applicant-tracking system (ATS) publish their
board as open JSON, XML or RSS, with no key. Reading it there instead of on a
job site gives three things an aggregator does not:

* **the whole advert**, where Adzuna sends the first 500 characters;
* **everything that is open**, so a role that disappears was taken down, not
  pushed out of a page of results;
* **the employer's own link** to apply.

The price is coverage: this is a **sample of employers, not a market**. Which
ones is in the ``employer_boards`` seed, one row per board, and the app says so
wherever these roles stand for a country (ADR 0013).

Only roles in the markets we follow are kept, plus those open to all of Europe.
"""

from __future__ import annotations

import csv
import html
import re
import threading
import xml.etree.ElementTree as ET
from collections.abc import Callable, Iterable, Iterator
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import TYPE_CHECKING, Any, ClassVar

from jmi_core import SCHEMA_VERSION
from jmi_core.logging import get_logger
from jmi_core.roles import is_target_role
from jmi_core.schema import BoardRead, JobSource
from jmi_scrapers.base import BaseScraper, parse_iso_dt
from jmi_scrapers.places import country_of

if TYPE_CHECKING:
    from jmi_core.schema import JobPosting

log = get_logger(__name__)

SEED = Path(__file__).resolve().parents[2] / "dbt" / "jmi" / "seeds" / "employer_boards.csv"

#: Countries whose roles are kept. The boards are worldwide.
MARKETS = frozenset({"NL", "ES", "SE", "IE", "DE"})
#: "Remote - EMEA": no country, and open to all the markets above.
_EUROPE = re.compile(r"\b(europe|emea|european union|eu)\b", re.IGNORECASE)

WORKERS = 12
#: Requests in flight to one ATS. These are free endpoints: be a polite guest.
PER_HOST = 3
#: SmartRecruiters pages by 100, per country. Only a guard against a listing that
#: never ends: the most any employer had in one country was 426 (December 2026).
_MAX_PAGES = 50
#: It sends "nl"; a name reads better and is what the places seed knows.
_COUNTRY_NAMES = {
    "nl": "Netherlands",
    "es": "Spain",
    "se": "Sweden",
    "ie": "Ireland",
    "de": "Germany",
}


#: Some boards call themselves "Rubrik Job Board", which no other source does.
_BOARD_WORDS = re.compile(r"\s+(job board|careers)$", re.IGNORECASE)


@dataclass(frozen=True)
class Employer:
    ats: str
    board: str  # the company's name in the ATS's public URL
    name: str  # fallback when the board does not name its company

    @property
    def key(self) -> str:
        return f"{self.ats}:{self.board}"


@dataclass
class Opening:
    """One job as its board lists it, before deciding whether to keep it."""

    id: str
    title: str
    url: str
    sites: list[str | None]
    #: HTML or text. A callable when it costs one more request per job, so it
    #: is only made for the jobs that are kept.
    description: str | None | Callable[[], str | None] = None
    company: str | None = None
    apply_url: str | None = None
    remote: bool | None = None
    posted_at: datetime | None = None
    salary: str | None = None
    employment_type: str | None = None
    #: The same job listed once per site shares this.
    job_key: str | None = None
    payload: dict[str, Any] = field(default_factory=dict)


def load_employers(path: Path = SEED) -> tuple[Employer, ...]:
    with path.open(encoding="utf-8", newline="") as f:
        return tuple(Employer(r["ats"], r["board"], r["company"]) for r in csv.DictReader(f))


def pick_site(sites: Iterable[str | None]) -> tuple[str, str | None] | None:
    """The first site in one of our markets, as (site, country), or None.

    Each site is judged on its own, so "London; Dublin" is an Irish role and
    "Belfast" is not. A role open to all of Europe counts only when no site
    names a country, and it has no country.
    """
    split = [s.strip() for x in sites if x for s in re.split(r"[;|/]|\bor\b", x) if s.strip()]
    for site in split:
        country = country_of(site)
        if country in MARKETS:
            return site, country
    for site in split:
        if country_of(site) is None and _EUROPE.search(site):
            return site, None
    return None


def _join(parts: Iterable[str | None]) -> str | None:
    return "\n".join(p for p in parts if p) or None


def _band(low: Any, high: Any, currency: Any, period: Any) -> str | None:
    if not low:
        return None
    return " ".join(str(x) for x in (currency, f"{low}-{high or low}", period) if x)


def _without(record: dict[str, Any], *keys: str) -> dict[str, Any]:
    """The payload to store. The advert's text is kept once, in description_raw."""
    return {k: v for k, v in record.items() if k not in keys}


class AtsScraper(BaseScraper):
    """Employers' public job boards on nine applicant-tracking systems. No key."""

    source = JobSource.ATS
    #: Every open role, always. A cap would make roles look closed.
    default_limit: ClassVar[int | None] = 10_000

    def __init__(self, *args: Any, employers: tuple[Employer, ...] | None = None, **kwargs: Any):
        super().__init__(*args, **kwargs)
        self.employers = load_employers() if employers is None else employers
        #: The boards that answered, filled in by ``scrape``.
        self.board_reads: list[BoardRead] = []
        self._gates = {e.ats: threading.Semaphore(PER_HOST) for e in self.employers}
        self._readers: dict[str, Callable[[str], list[Opening]]] = {
            "ashby": self._ashby,
            "greenhouse": self._greenhouse,
            "lever": lambda board: self._lever("api.lever.co", "lever", board),
            "lever_eu": lambda board: self._lever("api.eu.lever.co", "lever_eu", board),
            "personio": self._personio,
            "recruitee": self._recruitee,
            "smartrecruiters": self._smartrecruiters,
            "teamtailor": self._teamtailor,
            "workable": self._workable,
        }

    # -- the run ----------------------------------------------------------
    def scrape(self, limit: int) -> Iterator[JobPosting]:
        _ = self.http  # one client, made before the threads need it
        self.board_reads = []
        failed: list[str] = []
        count = 0
        with ThreadPoolExecutor(WORKERS) as pool:
            for employer, result in pool.map(self._read_board, self.employers):
                if result is None:
                    failed.append(employer.key)
                    continue
                read, postings = result
                for posting in postings:
                    if count >= limit:
                        return
                    count += 1
                    yield posting
                # Last, so a run cut short by its limit does not say it read a
                # board whose roles it never handed over.
                self.board_reads.append(read)
        log.info("ats.scrape.done", count=count, boards=len(self.employers), failed=failed)
        # One employer leaving its ATS is a Tuesday. Most of them failing is us
        # offline or blocked, and must not pass for a day with few openings.
        if self.employers and len(failed) > len(self.employers) / 2:
            raise RuntimeError(f"{len(failed)} of {len(self.employers)} boards could not be read")

    def _read_board(
        self, employer: Employer
    ) -> tuple[Employer, tuple[BoardRead, list[JobPosting]] | None]:
        """What one board lists and the roles to keep, or None when it could not be read."""
        try:
            kept: list[JobPosting] = []
            # Every wanted job on the board, kept or not. A second copy that is
            # skipped below is still open, and must not look taken down.
            listed: list[str] = []
            unread = 0
            # A job listed once per site counts once per country: the Berlin and
            # the Amsterdam copy are two roles to whoever filters by country.
            seen: set[tuple[str, str | None]] = set()
            for opening in self._readers[employer.ats](employer.board):
                site = self._wanted(opening)
                if site is None:
                    continue
                listed.append(f"{employer.key}:{opening.id}")
                key = (opening.job_key or opening.id, site[1])
                if key in seen:
                    continue
                try:
                    text = opening.description
                    text = text() if callable(text) else text
                except Exception as exc:  # closed between the list and its page
                    log.warning("ats.opening.failed", url=opening.url, error=str(exc)[:200])
                    unread += 1
                    continue
                seen.add(key)
                kept.append(self._to_posting(employer, opening, site, text))
            if unread and not kept:
                raise RuntimeError(f"none of {unread} adverts could be read")
            read = BoardRead(
                source=self.source,
                board=employer.key,
                ingestion_run_id=self.run_id,
                read_at=datetime.now(UTC),
                listed_job_ids=tuple(listed),
                schema_version=SCHEMA_VERSION,
            )
            return employer, (read, kept)
        except Exception as exc:  # one board gone must not cost the others
            log.warning(
                "ats.board.failed", ats=employer.ats, board=employer.board, error=str(exc)[:200]
            )
            return employer, None

    @staticmethod
    def _wanted(opening: Opening) -> tuple[str, str | None] | None:
        """The site to keep this opening for, or None when it is not for us."""
        if not opening.id or not opening.url or not is_target_role(opening.title):
            return None
        return pick_site(opening.sites)

    def _to_posting(
        self,
        employer: Employer,
        opening: Opening,
        site: tuple[str, str | None],
        text: str | None,
    ) -> JobPosting:
        location, country = site
        return self.build_posting(
            source_job_id=f"{employer.key}:{opening.id}",
            source_url=opening.url,
            apply_url=opening.apply_url,
            title=opening.title.strip(),
            company_name=_BOARD_WORDS.sub("", (opening.company or employer.name).strip()),
            description_raw=text or None,
            location_raw=location,
            country_code=country,
            is_remote_raw=True if country is None else opening.remote,
            posted_at=opening.posted_at,
            salary_raw=opening.salary,
            employment_type_raw=opening.employment_type,
            raw_payload=opening.payload,
        )

    # -- HTTP ---------------------------------------------------------------
    def _json(self, ats: str, url: str, **params: Any) -> Any:
        with self._gates[ats]:
            return self.http.get_json(url, params=params or None)

    def _xml(self, ats: str, url: str, **params: Any) -> ET.Element:
        with self._gates[ats]:
            text = self.http.get_text(url, params=params or None)
        return ET.fromstring(text.encode("utf-8"), ET.XMLParser(target=_NoDoctype()))

    # -- one reader per ATS -------------------------------------------------
    def _greenhouse(self, board: str) -> list[Opening]:
        url = f"https://boards-api.greenhouse.io/v1/boards/{board}/jobs"
        return [
            self._greenhouse_job(j) for j in self._json("greenhouse", url, content="true")["jobs"]
        ]

    @staticmethod
    def _greenhouse_job(j: dict[str, Any]) -> Opening:
        # A multi-site job is listed once per site. ``location`` is this
        # listing's own; ``offices`` are every site of the job, so reading them
        # made the Lisbon copy of a Dublin job look Irish. Fallback only.
        own = (j.get("location") or {}).get("name")
        offices = [o.get("location") or o.get("name") for o in j.get("offices") or []]
        return Opening(
            id=str(j.get("id") or ""),
            job_key=str(j["internal_job_id"]) if j.get("internal_job_id") else None,
            title=j.get("title") or "",
            url=j.get("absolute_url") or "",
            sites=[own] if own else offices,
            company=j.get("company_name"),
            # The HTML arrives entity-escaped ("&lt;p&gt;").
            description=html.unescape(j.get("content") or ""),
            posted_at=parse_iso_dt(j.get("first_published") or j.get("updated_at")),
            payload=_without(j, "content"),
        )

    def _ashby(self, board: str) -> list[Opening]:
        url = f"https://api.ashbyhq.com/posting-api/job-board/{board}"
        return [
            self._ashby_job(j) for j in self._json("ashby", url, includeCompensation="true")["jobs"]
        ]

    @staticmethod
    def _ashby_job(j: dict[str, Any]) -> Opening:
        address = (j.get("address") or {}).get("postalAddress") or {}
        return Opening(
            id=str(j.get("id") or ""),
            title=j.get("title") or "",
            url=j.get("jobUrl") or "",
            apply_url=j.get("applyUrl"),
            sites=[
                # The country belongs to one place, not to a list of them.
                j.get("location")
                if re.search(r"[;|/]", j.get("location") or "")
                else _join_place(j.get("location"), address.get("addressCountry")),
                *(s.get("location") for s in j.get("secondaryLocations") or []),
            ],
            description=j.get("descriptionHtml") or j.get("descriptionPlain"),
            remote=j.get("isRemote"),
            posted_at=parse_iso_dt(j.get("publishedAt")),
            salary=(j.get("compensation") or {}).get("compensationTierSummary"),
            employment_type=j.get("employmentType"),
            payload=_without(j, "descriptionHtml", "descriptionPlain"),
        )

    def _lever(self, host: str, ats: str, board: str) -> list[Opening]:
        out = []
        for j in self._json(ats, f"https://{host}/v0/postings/{board}", mode="json"):
            where = j.get("categories") or {}
            pay = j.get("salaryRange") or {}
            lists = [f"<h3>{x.get('text')}</h3>{x.get('content')}" for x in j.get("lists") or []]
            created = j.get("createdAt")
            out.append(
                Opening(
                    id=str(j.get("id") or ""),
                    title=j.get("text") or "",
                    url=j.get("hostedUrl") or "",
                    apply_url=j.get("applyUrl"),
                    sites=[where.get("location"), *(where.get("allLocations") or [])],
                    description=_join([j.get("description"), *lists, j.get("additional")]),
                    remote=j.get("workplaceType") == "remote",
                    posted_at=datetime.fromtimestamp(created / 1000, UTC) if created else None,
                    salary=_band(
                        pay.get("min"), pay.get("max"), pay.get("currency"), pay.get("interval")
                    ),
                    employment_type=where.get("commitment"),
                    payload=_without(
                        j,
                        *("description", "descriptionPlain", "descriptionBody"),
                        *("descriptionBodyPlain", "additional", "additionalPlain", "lists"),
                    ),
                )
            )
        return out

    def _recruitee(self, board: str) -> list[Opening]:
        return [
            Opening(
                id=str(j.get("id") or ""),
                title=j.get("title") or "",
                url=j.get("careers_url") or "",
                apply_url=j.get("careers_apply_url"),
                sites=[_join_place(j.get("city") or j.get("location"), j.get("country"))],
                company=j.get("company_name"),
                description=_join([j.get("description"), j.get("requirements")]),
                remote=j.get("remote"),
                posted_at=parse_iso_dt(j.get("published_at")),
                salary=_band(
                    *((j.get("salary") or {}).get(k) for k in ("min", "max", "currency", "period"))
                ),
                employment_type=j.get("employment_type_code"),
                payload=_without(j, "description", "requirements", "translations"),
            )
            for j in self._json("recruitee", f"https://{board}.recruitee.com/api/offers/")["offers"]
        ]

    def _workable(self, board: str) -> list[Opening]:
        url = f"https://apply.workable.com/api/v1/widget/accounts/{board}"
        data = self._json("workable", url, details="true")
        return [
            Opening(
                id=str(j.get("shortcode") or ""),
                title=j.get("title") or "",
                url=j.get("url") or "",
                apply_url=j.get("application_url"),
                sites=[_join_place(j.get("city"), j.get("country"))],
                company=data.get("name"),
                description=j.get("description"),
                remote=j.get("telecommuting"),
                posted_at=parse_iso_dt(j.get("published_on")),
                employment_type=j.get("employment_type"),
                payload=_without(j, "description"),
            )
            for j in data["jobs"]
        ]

    def _smartrecruiters(self, board: str) -> list[Opening]:
        # Asked country by country: a few of these employers have thousands of
        # openings worldwide, and a role here always names its country.
        base = f"https://api.smartrecruiters.com/v1/companies/{board}/postings"
        out: list[Opening] = []
        for country in sorted(MARKETS):
            listed = 0
            for page in range(_MAX_PAGES):
                data = self._json(
                    "smartrecruiters", base, limit=100, offset=page * 100, country=country.lower()
                )
                listed += len(data["content"])
                out += [self._smartrecruiters_job(board, base, j) for j in data["content"]]
                if listed >= data["totalFound"] or not data["content"]:
                    break
            else:
                raise RuntimeError(
                    f"over {_MAX_PAGES * 100} openings in {country}: raise _MAX_PAGES"
                )
        return out

    def _smartrecruiters_job(self, board: str, base: str, j: dict[str, Any]) -> Opening:
        where = j.get("location") or {}
        return Opening(
            id=str(j.get("id") or ""),
            title=j.get("name") or "",
            url=f"https://jobs.smartrecruiters.com/{board}/{j.get('id')}",
            sites=[_join_place(where.get("city"), _COUNTRY_NAMES.get(where.get("country", "")))],
            company=(j.get("company") or {}).get("name"),
            description=lambda: self._smartrecruiters_text(base, j["id"]),
            remote=where.get("remote"),
            posted_at=parse_iso_dt(j.get("releasedDate")),
            employment_type=(j.get("typeOfEmployment") or {}).get("label"),
            payload=j,
        )

    def _smartrecruiters_text(self, base: str, job: str) -> str | None:
        ad = self._json("smartrecruiters", f"{base}/{job}").get("jobAd") or {}
        return _join(
            f"<h3>{s.get('title') or ''}</h3>{s['text']}"
            for s in (ad.get("sections") or {}).values()
            if s and s.get("text")
        )

    def _personio(self, board: str) -> list[Opening]:
        # The feed is per language, and an advert not written in that language
        # comes with no text. The board's own language first, English to fill in.
        url = f"https://{board}.jobs.personio.de/xml"
        root = self._xml("personio", url)
        if root.tag != "workzag-jobs":
            raise ValueError("not a Personio feed")
        english: dict[str | None, ET.Element] = {}
        if any(not _has_text(p) for p in root.iter("position")):
            feed = self._xml("personio", url, language="en")
            english = {p.findtext("id"): p for p in feed.iter("position")}
        out = []
        for p in root.iter("position"):
            job = (p.findtext("id") or "").strip()
            sections = [
                f"<h3>{(d.findtext('name') or '').strip()}</h3>{d.findtext('value') or ''}"
                for d in (p if _has_text(p) else english.get(p.findtext("id"), p)).iter(
                    "jobDescription"
                )
            ]
            out.append(
                Opening(
                    id=job,
                    title=p.findtext("name") or "",
                    url=f"https://{board}.jobs.personio.de/job/{job}",
                    sites=[o.text for o in p.iter("office")],
                    description=_join(sections),
                    posted_at=parse_iso_dt((p.findtext("createdAt") or "").strip()),
                    employment_type=p.findtext("employmentType"),
                    payload={c.tag: c.text for c in p if len(c) == 0},
                )
            )
        return out

    def _teamtailor(self, board: str) -> list[Opening]:
        root = self._xml("teamtailor", f"https://{board}.teamtailor.com/jobs.rss")
        out = []
        for item in root.iter("item"):
            places = [e for e in item.iter() if _tag(e) == "location"]
            remote = next((e.text for e in item.iter() if _tag(e) == "remoteStatus"), None)
            link = item.findtext("link") or ""
            out.append(
                Opening(
                    id=item.findtext("guid") or link,
                    title=item.findtext("title") or "",
                    url=link,
                    sites=[
                        _join_place(
                            *(e.text for e in place if _tag(e) in ("city", "name", "country"))
                        )
                        for place in places
                    ],
                    description=item.findtext("description"),
                    remote=remote == "fully",
                    posted_at=_rfc822(item.findtext("pubDate")),
                    payload={"remoteStatus": remote},
                )
            )
        return out


def _join_place(*parts: str | None) -> str | None:
    """'Madrid' + 'Spain' -> 'Madrid, Spain', without repeating a part."""
    kept = [p.strip() for p in parts if p and p.strip()]
    return ", ".join(dict.fromkeys(kept)) or None


def _has_text(position: ET.Element) -> bool:
    return any((d.findtext("value") or "").strip() for d in position.iter("jobDescription"))


class _NoDoctype(ET.TreeBuilder):
    """Refuses a feed that declares a document type, wherever it does.

    No feed on the list has one, and it is what entity-expansion attacks need.
    """

    def doctype(self, name: str, pubid: str | None, system: str | None) -> None:
        raise ValueError("unexpected DOCTYPE in feed")


def _tag(element: ET.Element) -> str:
    return element.tag.rpartition("}")[2]


def _rfc822(value: str | None) -> datetime | None:
    from email.utils import parsedate_to_datetime

    try:
        parsed = parsedate_to_datetime(value) if value else None
    except ValueError:
        return None
    if parsed is None:
        return None
    return parsed.replace(tzinfo=UTC) if parsed.tzinfo is None else parsed.astimezone(UTC)
