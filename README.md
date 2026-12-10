# Notice-to-Deadline Agent

**Paste a student notice. Get a deadline-proof action plan.**

Students lose hackathons, scholarships and internships to buried deadlines,
hidden fees and eligibility fine print — not lack of skill. Notice-to-Deadline
Agent reads any notice (hackathon, scholarship, exam, internship) and returns:

- the **primary deadline** + days left, with every other date it found
- **eligibility signals** and a profile-aware mismatch warning
  (e.g. "notice says B.Tech, your profile says diploma — confirm first")
- the **fee**, stated plainly, with a pay-safely warning when money is involved
- **documents/evidence** the notice asks for
- a numbered **next-actions** checklist
- **risk flags** (no date found, deadline in ≤2 days, fee traps)
- a downloadable **calendar file (.ics)** with a 1-day-before reminder
- an optional **LLM check prompt** (`--prompt`) to cross-verify with any chat model

## Try it (no install, no API key, no cost)

- **Browser demo:** open `index.html` — the agent runs entirely on the page.
- **Python CLI:**
  ```bash
  python3 src/notice_agent.py examples/sample_notice.txt --profile "diploma student" --ics deadline.ics
  python3 src/notice_agent.py your_notice.txt --json
  ```

## AI method

Zero-cost, offline, extractive NLP — no paid service, no keys:

1. Sentence segmentation + keyword-frequency scoring (with deadline/fee/eligibility boosts) for the summary
2. Multi-format date parsing (11 Dec 2026 · Dec 11, 2026 · 11/12/2026 · 2026-12-11) with a ±90-character context window to tell deadline dates from event dates
3. Fee and free-entry detection; document/evidence keyword extraction
4. Action-intent classification (apply / submit / upload / pay / verify …)
5. Risk heuristics, including profile-vs-notice eligibility mismatch

The optional `--prompt` output hands the structured plan to any LLM for a
second-opinion check; the core never depends on it.

## Example (real output)

Input: the AI OpenBuild notice itself. Output excerpt:

```
Primary deadline: 2026-12-10 11:45 PM (0 days left)
Fee: Free (stated in notice)
Extraction confidence: high
Risks: Urgent: primary deadline is in 0 day(s). Submit a safe version first, then improve.
```

A scholarship sample (fee Rs. 500, B.Tech-only wording, diploma profile)
correctly triggers both the fee warning and the eligibility-mismatch risk.

## Testing

```bash
python3 -m unittest discover -s tests -v   # 7 tests, all passing
```

Tests cover: deadline extraction across 4 date formats, free-vs-fee detection,
document extraction, no-date risk, urgent-deadline risk, eligibility mismatch,
ICS generation, and Markdown rendering.

## Limitations (honest)

- Rule-based extraction can miss unusual date phrasings ("next Friday") and
  implied eligibility. Confidence is reported (high/medium/low) so users know
  when to double-check.
- Day-first numeric dates (Indian convention) are assumed for `11/12/2026`.
- It reads pasted text, not scanned PDFs/images (OCR is the natural next step).
- It never replaces the official page: every output says to verify there.

## Event-period vs pre-existing work (AI OpenBuild disclosure)

- **Built during AI OpenBuild (10 Dec 2026):** this implementation in full —
  the Python NLP engine, browser demo, 7-test suite, examples, screenshots,
  walkthrough video, and this README. No code was copied from any earlier project.
- **Pre-existing (disclosed):** the problem concept. The author previously
  built a different notice-triage prototype for another event (Homingo Hack
  Days, Dec 2026) and tracks competition deadlines personally. That earlier
  prototype is a separate codebase and submission; this AI OpenBuild entry
  is a fresh, independently implemented agent (new engine, new tests, new
  demo) created during the AI OpenBuild submission period, reusing only the
  idea that notices hide deadlines worth extracting.
- **AI assistance:** AI tools helped draft and review code and copy during the
  event; all behavior is verified by the included test suite.
- **Stack:** Python 3 standard library only; vanilla HTML/CSS/JS demo.
  No paid services, no API keys, no datasets.

## Author

Swarnnim Agnihotri — solo entry, AI OpenBuild (Devpost), December 2026.
