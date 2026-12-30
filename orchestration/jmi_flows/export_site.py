"""Write the public website's data: the open data roles, as JSON.

The site is static (ADR 0018). Its data is a build input, written from the marts
in CI, so the warehouse token never leaves CI and the site has no database.

What is public is decided here and nowhere else:

* an explicit list of columns. The advert itself is never written, only facts
  about it, one short quote per skill and the link to the original;
* an explicit list of sources. A new one is private until it is added;
* a floor. A day with suspiciously few roles is a broken pipeline, and the site
  keeps yesterday's data instead.

    uv run python -m jmi_flows.export_site
"""

from __future__ import annotations

import argparse
import json
import re
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

from jmi_core.settings import get_settings
from jmi_core.warehouse import Warehouse

_REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_OUT = _REPO_ROOT / "web" / "public" / "data"

#: The sources whose terms let us show their roles, with a link back.
PUBLIC_SOURCES = ("ats", "jobtech", "arbeitnow", "remotive", "remoteok")

#: The site is about jobs in Europe. A role with no country is open to all of it, or
#: remote; one that names a country elsewhere is not for its readers.
EUROPE = (
    *("AT", "BE", "BG", "CH", "CY", "CZ", "DE", "DK", "EE", "ES", "FI", "FR", "GB", "GR", "HR"),
    *("HU", "IE", "IS", "IT", "LI", "LT", "LU", "LV", "MT", "NL", "NO", "PL", "PT", "RO", "SE"),
    *("SI", "SK"),
)

#: Answers from these prompts were often wrong about languages and did not tell a
#: must-have from a plus (ADR 0016). Such a role counts as not read yet.
OLD_PROMPTS = ("enrich/v1", "enrich/v2")

#: Under this many open roles, something upstream is broken: do not publish.
MIN_ROLES = 300

#: Quotes are the heavy part and are read one role at a time, so they are split
#: into 16 files by the first character of the role's id.
_ID_LENGTH = 12

_ROLES_SQL = """
select
    p.canonical_job_id,
    p.title, p.company_name, p.country_code, p.location_raw, p.source,
    coalesce(p.apply_url, p.source_url) as url,
    p.source_url,
    cast(coalesce(l.opened_on, p.posted_at) as date) as opened_on,
    cast(p.last_seen_at as date) as last_seen_on,
    p.salary_raw,
    p.detected_language,
    p.is_enriched and not list_contains(?, p.enrichment_prompt_version) as is_read,
    p.seniority, p.employment_type, p.remote_policy,
    p.is_remote_raw,
    p.working_languages
from marts.FT_JOB_POSTING p
left join marts.FT_JOB_LIFECYCLE l
    on l.source = p.source and l.source_job_id = p.source_job_id
where p.is_active and p.is_target_role
  and list_contains(?, p.source)
  and (p.country_code is null or list_contains(?, p.country_code))
order by p.canonical_job_id
"""

_SKILLS_SQL = """
select f.canonical_job_id, f.skill_key, f.need, f.quote
from marts.FT_JOB_SKILL f
order by f.canonical_job_id, f.skill_key
"""

#: One number each, so 900 roles stay a small download.
NEEDS = {None: 0, "required": 1, "nice to have": 2, "mentioned": 3}


#: The kind of job, read from the title: the first one that matches. The LLM's own
#: name for it is free text (hundreds of values) and missing from unread adverts.
_KINDS: tuple[tuple[str, re.Pattern[str]], ...] = tuple(
    (kind, re.compile(pattern, re.IGNORECASE))
    for kind, pattern in (
        ("analytics engineer", r"analytics engineer|analytics engineering|\bbi[ -](engineer|dev)"),
        (
            "ml and ai",
            r"machine learning|\bml\b|mlops|\bai\b|\bki\b|\bia\b|\bllm|deep learning|\bnlp\b",
        ),
        (
            "data scientist",
            r"data scien|datenwissenschaft|científic[oa] de datos|applied scientist",
        ),
        (
            "data engineer",
            r"data[ -]?(platform|warehouse|ops|infrastructure|architect)|databricks|snowflake"
            r"|(data|dataplattform|etl|big data)[ -]?(\w+ )?(engineer|ingenieur|ingenj|utvecklare)"
            r"|ingenier[oa] de datos|dateningenieur|database",
        ),
        (
            "data analyst",
            r"analy(st|tics|s)|analist|analytiker|\bbi\b|business intelligence|power bi",
        ),
    )
)

#: Only what a title states outright. No word for it means the level is not known.
_LEVELS: tuple[tuple[str, re.Pattern[str]], ...] = tuple(
    (level, re.compile(pattern, re.IGNORECASE))
    for level, pattern in (
        (
            "intern",
            r"\b(intern|internship|trainee|praktik\w*|werkstudent\w*|stage|stagiair\w*|becari[oa])\b",
        ),
        ("manager", r"\b(manager|head of|director|vp)\b"),
        ("principal", r"\b(principal|staff)\b"),
        ("lead", r"\blead\b"),
        ("senior", r"\b(senior|sr)\b"),
        ("junior", r"\b(junior|jr|graduate)\b"),
    )
)


def _first(rules: tuple[tuple[str, re.Pattern[str]], ...], title: str) -> str | None:
    return next((name for name, pattern in rules if pattern.search(title)), None)


def _tidy(value: Any) -> Any:
    return value.isoformat()[:10] if isinstance(value, date) else value


def _known(value: str | None) -> str | None:
    """ "unknown" is the model saying the advert is silent, which is no value."""
    return None if value in (None, "", "unknown") else value


def _web(url: str | None) -> str | None:
    """Only a web address may become a link: the text comes from other people."""
    return url if url and url.startswith(("https://", "http://")) else None


def role_record(row: dict[str, Any], skills: list[list[int]]) -> dict[str, Any]:
    """One role for the list. A key that is missing means the fact is not known."""
    record = {
        "id": row["canonical_job_id"][:_ID_LENGTH],
        "title": row["title"],
        "company": row["company_name"],
        "country": row["country_code"],
        "place": row["location_raw"],
        "source": row["source"],
        "url": _web(row["url"]) or _web(row["source_url"]),
        "opened": _tidy(row["opened_on"]),
        "seen": _tidy(row["last_seen_on"]),
        "pay": row["salary_raw"],
        "written": row["detected_language"],
        "read": bool(row["is_read"]) or None,
        "kind": _first(_KINDS, row["title"]),
        "level": _known(row["seniority"]) or _first(_LEVELS, row["title"]),
        "contract": _known(row["employment_type"]),
        "remote": _known(row["remote_policy"]) or ("remote" if row["is_remote_raw"] else None),
        "languages": (row["working_languages"] if row["is_read"] else None) or None,
        "skills": skills or None,
    }
    return {k: v for k, v in record.items() if v is not None}


def build(wh: Warehouse, *, minimum: int = MIN_ROLES) -> dict[str, Any]:
    """Every file of the site's data, by name."""
    rows = wh.query(_ROLES_SQL, [list(OLD_PROMPTS), list(PUBLIC_SOURCES), list(EUROPE)])
    if len(rows) < minimum:
        raise SystemExit(f"only {len(rows)} open roles, under {minimum}: refusing to publish")
    ids = {r["canonical_job_id"]: r["canonical_job_id"][:_ID_LENGTH] for r in rows}
    if len(set(ids.values())) < len(ids):
        raise SystemExit("two roles share a short id: raise _ID_LENGTH")

    catalogue = wh.query(
        "select skill_key, skill, category, is_tool from marts.DT_SKILL order by skill_key"
    )
    position = {s["skill_key"]: i for i, s in enumerate(catalogue)}
    aliases = wh.query(
        "select alias, skill_key, match from staging.skill_aliases "
        "where skill_key is not null and match <> 'ignored' order by alias"
    )

    skills: dict[str, list[list[int]]] = {}
    quotes: dict[str, dict[str, dict[str, str]]] = {f"{i:x}": {} for i in range(16)}
    for s in wh.query(_SKILLS_SQL):
        short = ids.get(s["canonical_job_id"])
        if short is None:
            continue
        index = position[s["skill_key"]]
        skills.setdefault(s["canonical_job_id"], []).append([index, NEEDS[s["need"]]])
        quotes[short[0]].setdefault(short, {})[s["skill_key"]] = s["quote"]

    files: dict[str, Any] = {
        "roles": [role_record(r, skills.get(r["canonical_job_id"], [])) for r in rows],
        "skills": {
            "skills": [
                {
                    "key": s["skill_key"],
                    "name": s["skill"],
                    "category": s["category"],
                    "tool": s["is_tool"],
                }
                for s in catalogue
            ],
            # What reads a pasted CV in the browser: the words that name each skill.
            "aliases": [[a["alias"], position[a["skill_key"]], a["match"]] for a in aliases],
        },
        "meta": _meta(wh, rows),
    }
    files.update({f"quotes/{shard}": body for shard, body in quotes.items()})
    return files


def _meta(wh: Warehouse, rows: list[dict[str, Any]]) -> dict[str, Any]:
    boards = wh.query("select count(*) as listed from staging.employer_boards")
    answered = wh.query(
        "select count(distinct board) as answered from raw.raw_board_read "
        "where read_at > (select max(read_at) from raw.raw_board_read) - interval 12 hour"
    )
    run = wh.query(
        "select tests_passed, tests_total, recorded_at from meta.pipeline_run "
        "where tests_total > 0 order by recorded_at desc limit 1"
    )
    return {
        "generated_at": datetime.now(tz=UTC).isoformat(timespec="seconds"),
        # Which build of the marts this is, so an unchanged one is not deployed again.
        "run": run[0]["recorded_at"].astimezone(UTC).isoformat() if run else None,
        "last_seen": max(_tidy(r["last_seen_on"]) for r in rows),
        "roles": len(rows),
        "read": sum(bool(r["is_read"]) for r in rows),
        "by_source": {s: n for s in PUBLIC_SOURCES if (n := sum(r["source"] == s for r in rows))},
        "boards": {"listed": boards[0]["listed"], "answered": answered[0]["answered"]},
        "checks": {"passed": run[0]["tests_passed"], "total": run[0]["tests_total"]}
        if run
        else None,
    }


def write(files: dict[str, Any], out: Path) -> None:
    for name, body in files.items():
        path = out / f"{name}.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            json.dumps(body, ensure_ascii=False, separators=(",", ":")), encoding="utf-8"
        )


def main() -> None:
    parser = argparse.ArgumentParser(description="Write the website's data")
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args()
    settings = get_settings()
    with Warehouse(
        settings.duckdb_database, read_only=True, motherduck_token=settings.motherduck_token
    ) as wh:
        files = build(wh)
    write(files, args.out)
    for name in ("roles", "skills", "meta"):
        print(f"{name}.json: {(args.out / f'{name}.json').stat().st_size / 1024:.0f} KB")
    print(f"{files['meta']['roles']} roles, {files['meta']['read']} read by the LLM")


if __name__ == "__main__":
    main()
