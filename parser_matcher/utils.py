import io
import re
import urllib.request

from pypdf import PdfReader

SKILL_KEYWORDS = {
    "python", "django", "fastapi", "flask", "java", "c", "c++", "go",
    "javascript", "typescript", "react", "node", "html", "css",
    "sql", "mysql", "postgresql", "sqlite", "mongodb", "git", "github",
    "docker", "linux", "aws", "rest", "api", "dsa", "numpy", "pandas",
    "kotlin", "android", "testing", "cybersecurity",
}


def _read_resume_bytes(resume_field) -> bytes:
    if not resume_field or not getattr(resume_field, "name", ""):
        return b""

    # 1. Storage stream (local / compatible backends)
    try:
        with resume_field.open("rb") as f:
            data = f.read()
            if data:
                return data
    except Exception:
        pass

    # 2. Cloudinary / HTTP URL fetch
    url = getattr(resume_field, "url", "") or ""
    if url.startswith(("http://", "https://")):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=15) as resp:
                return resp.read()
        except Exception:
            return b""

    return b""


def _extract_text_from_resume(resume_field) -> str:
    raw = _read_resume_bytes(resume_field)
    if not raw:
        return ""

    name = (getattr(resume_field, "name", "") or "").lower()
    if name.endswith(".pdf") or raw.startswith(b"%PDF"):
        try:
            reader = PdfReader(io.BytesIO(raw))
            return "\n".join((page.extract_text() or "") for page in reader.pages)
        except Exception:
            return ""

    return raw.decode("utf-8", errors="ignore")


def _tokenize_skills(text: str) -> set[str]:
    if not text:
        return set()
    tokens = {t.strip().lower() for t in re.split(r"[,|\n;/]+", text) if t.strip()}
    words = set(re.findall(r"[a-z0-9+#.-]+", text.lower()))
    found = {kw for kw in SKILL_KEYWORDS if kw in words or kw in tokens}
    for tok in tokens:
        if len(tok) <= 25 and re.fullmatch(r"[a-z0-9 +#.-]+", tok):
            found.add(tok)
    return found


def extract_student_skills(student_profile) -> set[str]:
    skills = set()

    # Always include profile skills first
    profile_skills = getattr(student_profile, "skills", "") or ""
    skills.update(_tokenize_skills(profile_skills))

    # Merge skills extracted from resume (Cloudinary-safe)
    resume_field = getattr(student_profile, "resume", None)
    resume_text = _extract_text_from_resume(resume_field)
    if resume_text:
        skills.update(_tokenize_skills(resume_text))

    return skills


def calculate_job_match(student_skills: set[str], job_skills_raw: str) -> dict:
    job_skills = _tokenize_skills(job_skills_raw or "")
    if not job_skills:
        return {"score": 0, "matched": [], "missing": []}

    student_norm = {s.lower().strip() for s in student_skills}
    matched = sorted(s for s in job_skills if s in student_norm)
    missing = sorted(s for s in job_skills if s not in student_norm)
    score = round((len(matched) / len(job_skills)) * 100)

    return {
        "score": score,
        "matched": matched,
        "missing": missing,
    }