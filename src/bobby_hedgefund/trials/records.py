"""The key facts of the newest saved copy of every linked trial record (pilot report 2026-12, proposal 1).

What the agents missed most in the pilot was the trial records themselves: design, main goal, patients, dates.
Reading the whole archive takes minutes, too long for the start of a round, so the nightly run of `bobby-trials`
keeps, while it reads the pages anyway, the newest copy of every trial that any linking table names, and writes
its key facts to `trial-records/<label>_records.jsonl` with a list of inputs. The session preparation takes the
newest such file that was made before its data cut-off, like the linking table.

Only facts that describe the trial are kept: no names of people, no contacts, no locations. The registry's own
words (titles, the main goal, the short summary) are kept as written but cut to a fixed length.
"""

from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any

SUMMARY_CHARS = 800  # of the registry's short summary
TITLE_CHARS = 300
MEASURE_CHARS = 300
MOST_OUTCOMES = 5  # primary outcomes kept per trial
MOST_SECONDARY = 8  # secondary outcomes kept (measure only)
MOST_INTERVENTIONS = 8
MOST_CONDITIONS = 6


def _cut(value: Any, most: int) -> str:
    text = " ".join(str(value or "").split())
    return text if len(text) <= most else text[: most - 3].rstrip() + "..."


def _date(module: dict, key: str) -> dict[str, str] | None:
    found = module.get(key)
    if not isinstance(found, dict) or not found.get("date"):
        return None
    return {"date": str(found["date"]), "type": str(found.get("type") or "")}


def _dicts(value: Any) -> list[dict]:
    return [x for x in value if isinstance(x, dict)] if isinstance(value, list) else []


def facts(study: dict) -> tuple[str, dict[str, Any], str]:
    """The trial number, its key facts, and the day the registry posted this copy. Raises KeyError or TypeError
    on a record without a trial number."""
    protocol = study["protocolSection"]
    ident = protocol["identificationModule"]
    nct = str(ident["nctId"])
    status = protocol.get("statusModule") or {}
    design = protocol.get("designModule") or {}
    info = design.get("designInfo") or {}
    enrollment = design.get("enrollmentInfo")
    sponsors = protocol.get("sponsorCollaboratorsModule") or {}
    lead = sponsors.get("leadSponsor") or {}
    outcomes = protocol.get("outcomesModule") or {}
    arms = protocol.get("armsInterventionsModule") or {}
    conditions = (protocol.get("conditionsModule") or {}).get("conditions") or []
    posted = _date(status, "lastUpdatePostDateStruct")
    results = _date(status, "resultsFirstPostDateStruct")
    out: dict[str, Any] = {
        "nct": nct,
        "title": _cut(ident.get("briefTitle"), TITLE_CHARS),
        "acronym": _cut(ident.get("acronym"), 40),
        "study_type": str(design.get("studyType") or ""),
        "phases": [str(p) for p in design.get("phases") or []],
        "overall_status": str(status.get("overallStatus") or ""),
        "why_stopped": _cut(status.get("whyStopped"), 300),
        "start_date": _date(status, "startDateStruct"),
        "primary_completion_date": _date(status, "primaryCompletionDateStruct"),
        "completion_date": _date(status, "completionDateStruct"),
        "enrollment": (
            {"count": enrollment.get("count"), "type": str(enrollment.get("type") or "")}
            if isinstance(enrollment, dict)
            else None
        ),
        "allocation": str(info.get("allocation") or ""),
        "intervention_model": str(info.get("interventionModel") or ""),
        "masking": str((info.get("maskingInfo") or {}).get("masking") or ""),
        "primary_purpose": str(info.get("primaryPurpose") or ""),
        "conditions": [_cut(c, 120) for c in conditions[:MOST_CONDITIONS] if isinstance(c, str)],
        "interventions": [
            {"type": str(i.get("type") or ""), "name": _cut(i.get("name"), 120)}
            for i in _dicts(arms.get("interventions"))[:MOST_INTERVENTIONS]
        ],
        "primary_outcomes": [
            {"measure": _cut(o.get("measure"), MEASURE_CHARS), "time_frame": _cut(o.get("timeFrame"), 200)}
            for o in _dicts(outcomes.get("primaryOutcomes"))[:MOST_OUTCOMES]
        ],
        "primary_outcomes_total": len(_dicts(outcomes.get("primaryOutcomes"))),
        "secondary_outcomes": [
            _cut(o.get("measure"), 200) for o in _dicts(outcomes.get("secondaryOutcomes"))[:MOST_SECONDARY]
        ],
        "secondary_outcomes_total": len(_dicts(outcomes.get("secondaryOutcomes"))),
        "lead_sponsor": str(lead.get("name") or "") if isinstance(lead, dict) else "",
        "collaborators": [_cut(c.get("name"), 120) for c in _dicts(sponsors.get("collaborators"))[:6]],
        "has_results": bool(study.get("hasResults")),
        "results_first_posted": results["date"] if results else None,
        "first_posted": (_date(status, "studyFirstPostDateStruct") or {}).get("date"),
        "last_update_posted": posted["date"] if posted else "",
        "summary": _cut((protocol.get("descriptionModule") or {}).get("briefSummary"), SUMMARY_CHARS),
    }
    return nct, out, posted["date"] if posted else ""


def linked_trials(linking_dir: Path) -> set[str]:
    """Every trial number any linking table names. All of them, not only the newest table's: a session may use an
    older table when the newest one was made after its cut-off."""
    found: set[str] = set()
    files = (
        sorted(p for p in linking_dir.glob("*_linking.csv") if not p.name.startswith("."))
        if linking_dir.is_dir()
        else []
    )
    for path in files:
        with path.open(encoding="utf-8", newline="") as handle:
            for row in csv.DictReader(handle):
                found.update((row.get("trial_numbers") or "").split())
    return found


class RecordKeeper:
    """Feed copies of records oldest first; keeps the newest copy of each wanted trial, with where it was read."""

    def __init__(self, wanted: set[str]) -> None:
        self.wanted = wanted
        self.kept: dict[str, dict[str, Any]] = {}

    def add(self, study: dict, path: str, saved: str, sha256: str) -> None:
        try:
            nct = str(study["protocolSection"]["identificationModule"]["nctId"])
        except (KeyError, TypeError):
            return  # counted by the change finder, which reads the same copy
        if nct not in self.wanted:
            return
        nct, found, posted = facts(study)
        before = self.kept.get(nct)
        if before is not None and posted and before["last_update_posted"] and posted < before["last_update_posted"]:
            return  # an older version of the record that was saved later
        self.kept[nct] = {**found, "archive_path": path, "saved": saved, "sha256": sha256}

    def text(self) -> str:
        return "".join(
            json.dumps(self.kept[nct], ensure_ascii=False, sort_keys=True, separators=(",", ":")) + "\n"
            for nct in sorted(self.kept)
        )


def read_snapshot(path: Path) -> dict[str, dict[str, Any]]:
    out: dict[str, dict[str, Any]] = {}
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = json.loads(raw)
        out[str(line["nct"])] = line
    return out


# How a trial is shown to the agents.
_WORDS = {
    "PHASE1": "1",
    "PHASE2": "2",
    "PHASE3": "3",
    "PHASE4": "4",
    "EARLY_PHASE1": "early 1",
    "NA": "not applicable",
}


def phase_text(phases: list[str]) -> str:
    return "/".join(_WORDS.get(p, p.lower()) for p in phases) or "not given"


def _when(value: Any) -> str:
    if not isinstance(value, dict) or not value.get("date"):
        return "not given"
    kind = str(value.get("type") or "").lower()
    return f"{value['date']} ({kind})" if kind else str(value["date"])


def _plain(word: str) -> str:
    return word.replace("_", " ").lower()


ACTIVE = frozenset({"RECRUITING", "NOT_YET_RECRUITING", "ACTIVE_NOT_RECRUITING", "ENROLLING_BY_INVITATION"})


def is_current(rec: dict[str, Any], today: str, years: int = 2) -> bool:
    """Running, or with its main completion date in the last `years` years or later: the trials that can still
    give news. The others are listed by number only."""
    if rec.get("overall_status") in ACTIVE:
        return True
    pcd = (rec.get("primary_completion_date") or {}).get("date") or ""
    if not pcd:
        return False
    border = f"{int(today[:4]) - years}{today[4:7]}"
    return pcd[:7] >= border


def rank(rec: dict[str, Any]) -> tuple[int, str]:
    """Late phases first, then the nearest main completion date."""
    phases = rec.get("phases") or []
    level = 3 if "PHASE3" in phases else 2 if "PHASE2" in phases else 1
    return -level, (rec.get("primary_completion_date") or {}).get("date") or "9999"


def block(rec: dict[str, Any], n: int) -> str:
    """The key facts of one trial, as the agents read them. `n`: its number in the session's list of inputs."""
    name = rec["title"] + (f" ({rec['acronym']})" if rec.get("acronym") else "")
    lines = [f"### {rec['nct']} [{n}]: {name}"]
    lines.append(
        f"- Phase {phase_text(rec.get('phases') or [])}; status {_plain(rec.get('overall_status') or 'not given')}"
        + (f" (why stopped: {rec['why_stopped']})" if rec.get("why_stopped") else "")
        + f"; lead sponsor {rec.get('lead_sponsor') or 'not given'}"
        + (f"; collaborators: {', '.join(rec['collaborators'])}" if rec.get("collaborators") else "")
    )
    design = [_plain(rec[k]) for k in ("allocation", "intervention_model", "primary_purpose") if rec.get(k)]
    if design:
        lines.append(f"- Design: {', '.join(design)} (masking: {_plain(rec.get('masking') or 'not given')})")
    enrollment = rec.get("enrollment") or {}
    if enrollment.get("count") is not None:
        lines.append(
            f"- Patients: {enrollment['count']} ({_plain(str(enrollment.get('type') or ''))})".replace(" ()", "")
        )
    if rec.get("conditions"):
        lines.append(f"- Conditions: {'; '.join(rec['conditions'])}")
    if rec.get("interventions"):
        lines.append(
            "- Interventions: " + "; ".join(f"{i['name']} ({_plain(i['type'])})" for i in rec["interventions"])
        )
    lines.append(
        f"- Dates: start {_when(rec.get('start_date'))}; main completion {_when(rec.get('primary_completion_date'))}; "
        f"completion {_when(rec.get('completion_date'))}"
    )
    for o in rec.get("primary_outcomes") or []:
        lines.append(
            f"- Main goal: {o['measure']}" + (f" (time frame: {o['time_frame']})" if o.get("time_frame") else "")
        )
    more = int(rec.get("primary_outcomes_total") or 0) - len(rec.get("primary_outcomes") or [])
    if more > 0:
        lines.append(f"- ... and {more} more primary outcome(s), see the record")
    if rec.get("secondary_outcomes"):
        total = int(rec.get("secondary_outcomes_total") or 0)
        lines.append(f"- Secondary outcomes ({total}): " + "; ".join(rec["secondary_outcomes"]))
    lines.append(
        "- Results posted in the registry: "
        + (f"yes, first posted {rec['results_first_posted']}" if rec.get("has_results") else "no")
        + f"; record last updated {rec.get('last_update_posted') or 'not given'}"
    )
    if rec.get("summary"):
        lines.append(f"- Short summary (the registry's words, cut): {rec['summary']}")
    return "\n".join(lines)


def one_line(rec: dict[str, Any], n: int) -> str:
    pcd = (rec.get("primary_completion_date") or {}).get("date") or "no date"
    return (
        f"- {rec['nct']} [{n}]: phase {phase_text(rec.get('phases') or [])}, "
        f"{_plain(rec.get('overall_status') or 'status not given')}, main completion {pcd}: {_cut(rec['title'], 120)}"
    )
