import re
from pathlib import Path
from docx import Document
from pypdf import PdfReader

COMMON_SKILLS = {
    "python", "django", "fastapi", "flask", "go", "golang", "java", "c", "c++", "c#",
    "javascript", "typescript", "react", "angular", "vue", "node.js", "nodejs",
    "html", "css", "tailwind", "bootstrap", "sql", "mysql", "postgresql",
    "mongodb", "redis", "elasticsearch", "aws", "docker", "kubernetes", "git",
    "github", "linux", "rest api", "graphql", "machine learning", "deep learning",
    "data analysis", "pandas", "numpy", "excel", "power bi", "figma",
    "android", "android studio", "kotlin", "problem solving", "testing", "dsa",
}

PHRASE_SKILLS = (
    "android studio",
    "problem solving",
    "machine learning",
    "deep learning",
    "data analysis",
    "rest api",
    "node.js",
    "power bi",
)


def extract_text_from_resume(file_path):
    if not file_path:
        return ""
    path = Path(file_path)
    if not path.exists():
        return ""

    ext = path.suffix.lower()
    text_chunks = []

    try:
        if ext == ".pdf":
            reader = PdfReader(str(path))
            for page in reader.pages:
                text_chunks.append(page.extract_text() or "")
        elif ext == ".docx":
            doc = Document(str(path))
            for para in doc.paragraphs:
                text_chunks.append(para.text)
        elif ext == ".txt":
            text_chunks.append(path.read_text(encoding="utf-8", errors="ignore"))
    except Exception:
        return ""

    return "\n".join(text_chunks).lower()


def parse_skills_string(skills_str):
    if not skills_str:
        return set()

    text = re.sub(r"[,;/|\n\r]+", " ", str(skills_str).lower()).strip()
    if not text:
        return set()

    tokens = set()
    working = text

    # Keep known multi-word skills intact before splitting spaces
    for phrase in PHRASE_SKILLS:
        pattern = r"(?<!\w)" + re.escape(phrase) + r"(?!\w)"
        if re.search(pattern, working):
            tokens.add(phrase)
            working = re.sub(pattern, " ", working)

    for raw_tok in working.split():
        clean = re.sub(r"^[^\w\+\#\.]+|[^\w\+\#\.]+$", "", raw_tok)
        if clean:
            tokens.add(clean)

    return tokens


def extract_student_skills(student_profile):
    skills = parse_skills_string(getattr(student_profile, "skills", ""))

    resume = getattr(student_profile, "resume", None)
    if resume:
        resume_text = extract_text_from_resume(getattr(resume, "path", ""))
        for skill in COMMON_SKILLS:
            pattern = r"\b" + re.escape(skill) + r"\b"
            if re.search(pattern, resume_text):
                skills.add(skill)

    return skills


def calculate_job_match(student_skills, job_required_skills_str):
    student_set = (
        set(student_skills)
        if isinstance(student_skills, (set, frozenset))
        else parse_skills_string(student_skills)
    )
    job_skills = parse_skills_string(job_required_skills_str)

    if not job_skills:
        return {
            "score": 100,
            "matched": [],
            "missing": [],
        }

    matched = sorted(student_set.intersection(job_skills))
    missing = sorted(job_skills.difference(student_set))
    score = round((len(matched) / len(job_skills)) * 100)

    return {
        "score": score,
        "matched": matched,
        "missing": missing,
    }