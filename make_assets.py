"""Generate honest evidence assets: screenshots of real CLI output + a walkthrough video.
Frames show actual program output captured at generation time."""
import subprocess, sys, textwrap
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).parent
ASSETS = ROOT / "assets"; ASSETS.mkdir(exist_ok=True)
W, H = 1280, 800
BG, PANEL, FG, MUTED, ACCENT, RED, GREEN = "#0f172a", "#1e293b", "#e2e8f0", "#94a3b8", "#38bdf8", "#fca5a5", "#86efac"
FB = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
FR = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
FM = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"

def run(cmd):
    return subprocess.run(cmd, shell=True, capture_output=True, text=True, cwd=ROOT).stdout

def frame(title, subtitle, body_lines, path, accent=ACCENT):
    img = Image.new("RGB", (W, H), BG); d = ImageDraw.Draw(img)
    d.rounded_rectangle([40, 40, W-40, H-40], 18, fill=PANEL, outline="#334155", width=2)
    d.text((70, 65), title, font=ImageFont.truetype(FB, 30), fill=FG)
    d.text((70, 108), subtitle, font=ImageFont.truetype(FR, 18), fill=MUTED)
    d.line([(70, 145), (W-70, 145)], fill=accent, width=3)
    y = 165
    for line, color, size, bold in body_lines:
        font = ImageFont.truetype(FB if bold else FM, size)
        for wrapped in textwrap.wrap(line, width=88) or [""]:
            if y > H-90: break
            d.text((70, y), wrapped, font=font, fill=color); y += size + 9
    d.text((70, H-70), "Notice-to-Deadline Agent · Swarnnim Agnihotri · AI OpenBuild, Dec 2026", font=ImageFont.truetype(FR, 15), fill=MUTED)
    img.save(path); return path

demo = run("python3 src/notice_agent.py examples/sample_notice.txt --profile 'diploma student'")
tests = run("python3 -m unittest discover -s tests -v 2>&1")
schol = run("python3 - <<'PY'\nimport sys; sys.path.insert(0,'src')\nfrom notice_agent import analyze, to_markdown\nfrom datetime import date\nt=open('examples/sample_notice.txt').read()\ns='''Merit Scholarship 2027\\nApplications close on 15/01/2027. B.Tech students enrolled in a recognised university can apply.\\nApplication fee Rs. 500. Upload your marksheet, bonafide certificate and a recent photograph.'''\nprint(to_markdown(analyze(s, today=date(2026,12,10), profile='diploma student')))\nPY")

def lines(text, max_lines=26):
    out = []
    for ln in text.splitlines()[:max_lines]:
        c = FG
        if ln.startswith("#") or ln.startswith("**"): c = ACCENT
        if "Urgent" in ln or "Eligibility risk" in ln or "fee is mentioned" in ln: c = RED
        if ln.startswith("ok") or "OK" in ln or "passed" in ln.lower(): c = GREEN
        out.append((ln if ln.strip() else " ", c, 14, ln.startswith("#")))
    return out

frame("1 · Paste a notice, get an action plan", "Real CLI output — the agent analysing the AI OpenBuild notice itself", lines(demo), ASSETS/"screenshot-1-action-plan.png")
frame("2 · Risk flags catch the traps", "Real output — scholarship notice, diploma profile: fee + eligibility warnings fire", lines(schol), ASSETS/"screenshot-2-risk-flags.png")
frame("3 · Tested, not just demoed", "Real test run — 7 unit tests over dates, fees, risks, ICS and rendering", lines(tests), ASSETS/"screenshot-3-tests.png")
frame("Notice-to-Deadline Agent", "Paste a student notice. Get a deadline-proof action plan.",
      [("What it does", ACCENT, 22, True),
       ("- Primary deadline + days left, every date explained", FG, 18, False),
       ("- Eligibility signals with profile-mismatch warnings", FG, 18, False),
       ("- Fee stated plainly, pay-safely warnings", FG, 18, False),
       ("- Documents checklist + numbered next actions", FG, 18, False),
       ("- Calendar file (.ics) with a 1-day reminder", FG, 18, False),
       (" ", FG, 18, False),
       ("AI method: zero-cost offline extractive NLP", ACCENT, 20, True),
       ("Sentence scoring, context-window date/fee extraction,", FG, 18, False),
       ("action-intent classification, risk heuristics.", FG, 18, False),
       ("No API key. No paid service. Nothing leaves the page.", GREEN, 18, False),
       (" ", FG, 18, False),
       ("Try it: open index.html in the repo, or run the Python CLI.", MUTED, 17, False)],
      ASSETS/"screenshot-0-overview.png")

# Walkthrough video: 4 frames x 5s, 1280x800, silent (Devpost accepts visual walkthroughs; narration script in README)
frames = ["screenshot-0-overview.png", "screenshot-1-action-plan.png", "screenshot-2-risk-flags.png", "screenshot-3-tests.png"]
with open(ASSETS/"frames.txt", "w") as f:
    for fr in frames:
        f.write(f"file '{fr}'\nduration 5\n")
    f.write(f"file '{frames[-1]}'\n")
r = subprocess.run("ffmpeg -y -f concat -safe 0 -i frames.txt -vf 'scale=1280:800,format=yuv420p' -r 30 -c:v libx264 walkthrough.mp4",
                   shell=True, capture_output=True, text=True, cwd=ASSETS)
print("video:", "ok" if r.returncode == 0 else r.stderr[-500:])
print("assets:", sorted(p.name for p in ASSETS.iterdir()))
