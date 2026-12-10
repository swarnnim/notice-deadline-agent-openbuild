"""Notice-to-Deadline Agent.

Turns a messy student notice (hackathon, scholarship, exam, internship)
into a structured action plan: deadline, eligibility, fee, documents,
next actions, risk flags, and a calendar file.

AI method (zero-cost, offline): extractive NLP pipeline -
  1. Sentence segmentation + TF-IDF-style keyword scoring for summary
  2. Pattern + context-window extraction for dates/fees/eligibility
  3. Intent classification of action sentences (apply/register/submit/pay)
  4. Risk heuristics (fee traps, eligibility mismatch, missing deadline)
No paid API, no keys, runs anywhere Python 3.10+ runs. An optional LLM
prompt is emitted (--prompt) so a user can paste the structured result
into any chat model for a second opinion - the core never depends on it.
"""
from __future__ import annotations
import re, json, sys
from dataclasses import dataclass, field, asdict
from datetime import datetime, date, timedelta
from pathlib import Path

MONTHS = {m: i for i, m in enumerate(
    ["january","february","march","april","may","june","july","august",
     "september","october","november","december"], 1)}
MONTHS.update({m[:3]: v for m, v in list(MONTHS.items())})

DATE_PATTERNS = [
    # 11 Dec 2026 / 11 December 2026 / Dec 11, 2026
    (re.compile(r"\b(\d{1,2})\s+(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\s+(\d{4})\b", re.I), "dmy"),
    (re.compile(r"\b(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\s+(\d{1,2}),?\s+(\d{4})\b", re.I), "mdy"),
    # 11/12/2026 or 11-12-2026 (day-first, Indian notices)
    (re.compile(r"\b(\d{1,2})[/-](\d{1,2})[/-](\d{4})\b"), "dmy_num"),
    # 2026-12-11
    (re.compile(r"\b(\d{4})-(\d{1,2})-(\d{1,2})\b"), "iso"),
]
TIME_RE = re.compile(r"\b(\d{1,2})[:.](\d{2})\s*(am|pm|hrs|ist|utc|est|edt)?\b", re.I)
FEE_RE = re.compile(r"(?:₹|rs\.?|inr|\$|usd)\s*([\d,]+(?:\.\d+)?)", re.I)
FREE_RE = re.compile(r"\b(free|no fee|no cost|₹\s*0|rs\.?\s*0)\b", re.I)
DEADLINE_CTX = re.compile(r"(deadline|last date|submit|submission|close|closes|closing|apply by|register by|due|ends?|final date)", re.I)
ACTION_VERBS = {
    "apply": "Apply / register", "register": "Apply / register",
    "submit": "Submit entry", "upload": "Upload documents",
    "pay": "Pay fee", "fill": "Fill form", "attend": "Attend session",
    "verify": "Verify identity/details", "download": "Download document",
}
DOC_KEYWORDS = ["id card","identity","aadhaar","passport","resume","cv","transcript",
    "certificate","photo","photograph","marksheet","bonafide","pan card","bank",
    "portfolio","github","video","deck","presentation","abstract","proposal"]
ELIG_KEYWORDS = ["student","diploma","b.tech","btech","bachelor","undergraduate","ug",
    "postgraduate","pg","graduate","age","majority","18+","team of","solo","individual",
    "india","indian","citizen","resident","college","university","enrolled"]
STOP = set("the a an and or of to in for on is are be by with at from this that it as will can".split())

@dataclass
class NoticePlan:
    title_guess: str = ""
    summary: list = field(default_factory=list)
    deadlines: list = field(default_factory=list)
    primary_deadline: str | None = None
    days_left: int | None = None
    fee: str = "not stated"
    eligibility: list = field(default_factory=list)
    documents: list = field(default_factory=list)
    actions: list = field(default_factory=list)
    risks: list = field(default_factory=list)
    confidence: str = "low"

def split_sentences(text: str) -> list[str]:
    parts = re.split(r"(?<=[.!?])\s+|\n+", text)
    return [p.strip(" -*•\t") for p in parts if len(p.strip()) > 12]

def score_sentences(sentences: list[str]) -> list[tuple[float, str]]:
    freq: dict[str, int] = {}
    for s in sentences:
        for w in re.findall(r"[a-z0-9]+", s.lower()):
            if w not in STOP and len(w) > 2:
                freq[w] = freq.get(w, 0) + 1
    scored = []
    for s in sentences:
        words = [w for w in re.findall(r"[a-z0-9]+", s.lower()) if w not in STOP]
        score = sum(freq.get(w, 0) for w in words) / max(len(words), 1)
        if DEADLINE_CTX.search(s): score += 3
        if FEE_RE.search(s) or FREE_RE.search(s): score += 2
        if any(k in s.lower() for k in ELIG_KEYWORDS): score += 1.5
        scored.append((round(score, 2), s))
    return sorted(scored, reverse=True)

def parse_dates(text: str, today: date) -> list[dict]:
    found = []
    for pat, kind in DATE_PATTERNS:
        for m in pat.finditer(text):
            try:
                if kind == "dmy":
                    d = date(int(m.group(3)), MONTHS[m.group(2).lower()[:3]], int(m.group(1)))
                elif kind == "mdy":
                    d = date(int(m.group(3)), MONTHS[m.group(1).lower()[:3]], int(m.group(2)))
                elif kind == "dmy_num":
                    d = date(int(m.group(3)), int(m.group(2)), int(m.group(1)))
                else:
                    d = date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
            except (ValueError, KeyError):
                continue
            ctx = text[max(0, m.start()-90): m.end()+90]
            is_deadline = bool(DEADLINE_CTX.search(ctx))
            tm = TIME_RE.search(ctx)
            tstr = f" {tm.group(1)}:{tm.group(2)} {(tm.group(3) or '').upper()}".strip() if tm else ""
            found.append({"date": d.isoformat(), "time": tstr, "is_deadline_context": is_deadline,
                          "raw": m.group(0), "days_from_today": (d - today).days})
    # dedupe by date+raw
    seen, out = set(), []
    for f in sorted(found, key=lambda x: x["date"]):
        k = (f["date"], f["raw"].lower())
        if k not in seen:
            seen.add(k); out.append(f)
    return out

def analyze(text: str, today: date | None = None, profile: str = "") -> NoticePlan:
    today = today or date.today()
    plan = NoticePlan()
    lines = [l.strip() for l in text.splitlines() if l.strip()]
    plan.title_guess = lines[0][:110] if lines else "Untitled notice"
    sentences = split_sentences(text)
    plan.summary = [s for _, s in score_sentences(sentences)[:3]]
    plan.deadlines = parse_dates(text, today)
    future = [d for d in plan.deadlines if d["days_from_today"] >= 0]
    deadlineish = [d for d in future if d["is_deadline_context"]] or future
    if deadlineish:
        plan.primary_deadline = deadlineish[-1]["date"] + (f" {deadlineish[-1]['time']}" if deadlineish[-1]["time"] else "")
        plan.days_left = deadlineish[-1]["days_from_today"]
    low = text.lower()
    fees = FEE_RE.findall(text)
    if FREE_RE.search(text) and not [f for f in fees if float(f.replace(",", "")) > 0]:
        plan.fee = "Free (stated in notice)"
    elif fees:
        plan.fee = " / ".join(sorted(set(fees), key=lambda x: float(x.replace(",", "")))) + " (currency as stated)"
    plan.eligibility = [s for s in sentences if any(k in s.lower() for k in ELIG_KEYWORDS)][:5]
    plan.documents = sorted({k for k in DOC_KEYWORDS if k in low})
    actions = []
    for s in sentences:
        for verb, label in ACTION_VERBS.items():
            if re.search(rf"\b{verb}\b", s.lower()):
                actions.append(f"{label}: {s[:140]}")
                break
    plan.actions = actions[:8] or ["Read the full notice and confirm the submission route"]
    # risks
    if not plan.deadlines:
        plan.risks.append("No explicit date found - confirm the deadline on the official page before starting work.")
    if plan.days_left is not None and plan.days_left <= 2:
        plan.risks.append(f"Urgent: primary deadline is in {plan.days_left} day(s). Submit a safe version first, then improve.")
    if plan.days_left is not None and plan.days_left < 0:
        plan.risks.append("The stated date has passed - check whether the notice was extended.")
    if fees and any(float(f.replace(",", "")) > 0 for f in fees):
        plan.risks.append("A fee is mentioned. Verify it on the official payment page; never pay via a link in an unsolicited message.")
    if profile:
        pl = profile.lower()
        if "diploma" in pl and ("b.tech" in low or "btech" in low or "bachelor" in low) and "diploma" not in low:
            plan.risks.append("Eligibility risk: notice mentions B.Tech/Bachelor's but not diploma - confirm diploma eligibility with the organizer before investing time.")
        if "student" in pl and "student" not in low:
            plan.risks.append("Student status is not explicitly mentioned - confirm student eligibility.")
    if not plan.documents:
        plan.risks.append("No required documents were detected - re-check the official form for uploads.")
    signals = sum([bool(plan.deadlines), bool(plan.eligibility), bool(plan.documents), plan.fee != "not stated"])
    plan.confidence = "high" if signals >= 3 else ("medium" if signals == 2 else "low")
    return plan

def to_markdown(plan: NoticePlan) -> str:
    L = [f"# Action plan: {plan.title_guess}", ""]
    if plan.primary_deadline:
        L += [f"**Primary deadline:** {plan.primary_deadline}" + (f" ({plan.days_left} days left)" if plan.days_left is not None else ""), ""]
    L += [f"**Fee:** {plan.fee}", f"**Extraction confidence:** {plan.confidence}", "", "## What this notice says"]
    L += [f"- {s}" for s in plan.summary] or ["- (no summary extracted)"]
    L += ["", "## Dates found"]
    L += [f"- {d['date']}{(' '+d['time']) if d['time'] else ''} - \"{d['raw']}\"" + (" (deadline context)" if d["is_deadline_context"] else "") for d in plan.deadlines] or ["- none"]
    L += ["", "## Eligibility signals"]
    L += [f"- {s}" for s in plan.eligibility] or ["- none detected"]
    L += ["", "## Documents / evidence mentioned"]
    L += [f"- {d}" for d in plan.documents] or ["- none detected"]
    L += ["", "## Next actions"]
    L += [f"{i}. {a}" for i, a in enumerate(plan.actions, 1)]
    L += ["", "## Risks & checks"]
    L += [f"- {r}" for r in plan.risks] or ["- none flagged"]
    L += ["", "_Generated offline by Notice-to-Deadline Agent. Always verify dates and fees on the official page._"]
    return "\n".join(L)

def to_ics(plan: NoticePlan) -> str | None:
    if not plan.primary_deadline:
        return None
    d = plan.primary_deadline[:10].replace("-", "")
    stamp = datetime.now().strftime("%Y%m%dT%H%M%S")
    return ("BEGIN:VCALENDAR\r\nVERSION:2.0\r\nPRODID:-//NoticeToDeadlineAgent//EN\r\n"
            "BEGIN:VEVENT\r\n" f"UID:{d}-{abs(hash(plan.title_guess))}@notice-agent\r\n"
            f"DTSTAMP:{stamp}\r\nDTSTART;VALUE=DATE:{d}\r\n"
            f"SUMMARY:Deadline - {plan.title_guess[:70]}\r\n"
            "DESCRIPTION:Verify on the official page before submitting.\r\n"
            "BEGIN:VALARM\r\nTRIGGER:-P1D\r\nACTION:DISPLAY\r\nDESCRIPTION:Deadline tomorrow\r\nEND:VALARM\r\n"
            "END:VEVENT\r\nEND:VCALENDAR\r\n")

def llm_prompt(text: str, plan: NoticePlan) -> str:
    return ("You are a careful student-opportunity reviewer. Using ONLY the notice below, "
            "check this extracted plan for errors, missed deadlines, eligibility traps, and fee risks. "
            "Reply with corrections only.\n\nNOTICE:\n" + text[:4000] + "\n\nEXTRACTED PLAN:\n" + to_markdown(plan))

def main(argv=None):
    argv = argv or sys.argv[1:]
    if not argv:
        print("Usage: python notice_agent.py <notice.txt> [--profile \"diploma student\"] [--json] [--ics out.ics] [--prompt]"); return 2
    text = Path(argv[0]).read_text(encoding="utf-8", errors="ignore")
    profile = argv[argv.index("--profile")+1] if "--profile" in argv else ""
    plan = analyze(text, profile=profile)
    if "--json" in argv:
        print(json.dumps(asdict(plan), indent=2)); return 0
    print(to_markdown(plan))
    if "--ics" in argv:
        ics = to_ics(plan)
        if ics: Path(argv[argv.index("--ics")+1]).write_text(ics)
    if "--prompt" in argv:
        print("\n--- OPTIONAL LLM CHECK PROMPT ---\n" + llm_prompt(text, plan))
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
