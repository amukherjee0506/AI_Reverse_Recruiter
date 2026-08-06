import os
import re
from pathlib import Path

RESUME_EXTRACTION_TOOL = {
    "name": "record_resume_profile",
    "description": "Record a structured job-search profile extracted from a resume.",
    "input_schema": {
        "type": "object",
        "properties": {
            "search_terms": {
                "type": "array",
                "items": {"type": "string"},
                "description": "1-3 job titles/roles this candidate should search for, ordered by best fit.",
            },
            "location": {
                "type": ["string", "null"],
                "description": "City/region the candidate is based in or targeting, if stated on the resume.",
            },
            "is_remote": {
                "type": "boolean",
                "description": "True if the resume expresses a preference for remote work.",
            },
            "skills": {
                "type": "array",
                "items": {"type": "string"},
                "description": "Key skills, technologies, and tools listed on the resume.",
            },
            "seniority": {
                "type": "string",
                "enum": ["entry", "junior", "mid", "senior", "lead", "executive"],
                "description": "Best estimate of seniority level based on years of experience and past titles.",
            },
        },
        "required": ["search_terms", "skills", "seniority", "is_remote"],
    },
}

DEFAULT_MODEL = "claude-haiku-4-5-20251001"
MAX_RESUME_CHARS = 12000

# --- Local (free, no API) heuristic extraction ---
#
# Text extractors (pypdf especially) don't reliably reproduce a document's visual line
# breaks -- entire sections can come out as one run-on line, or break mid-word. So instead
# of trusting line boundaries, extraction works on whitespace-flattened text, locates
# section headings by keyword, and finds job titles by anchoring on a nearby date range
# (titles almost always sit right next to a "MM/YY - MM/YY" style range) rather than on
# line length or position.

HEADING_ALIASES = {
    "technical skills": "skills", "core competencies": "skills", "skills": "skills",
    "work experience": "experience", "experience": "experience",
    "employment history": "experience", "employment": "experience",
    "education": "education", "projects": "projects", "project": "projects",
}
HEADING_RE = re.compile(
    r"\b(" + "|".join(sorted((re.escape(h) for h in HEADING_ALIASES), key=len, reverse=True)) + r")\b",
    re.IGNORECASE,
)
TITLE_KEYWORDS = {
    "engineer", "developer", "scientist", "manager", "analyst", "designer",
    "architect", "consultant", "specialist", "coordinator", "director",
    "administrator", "technician", "researcher", "programmer", "recruiter",
    "accountant", "nurse", "teacher", "paralegal", "strategist", "intern",
}
STATE_ABBR_RE = re.compile(r"^[A-Z]{2}$")
MONTH_RE = r"(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*"
DATE_TOKEN_RE = re.compile(
    r"^(?:\d{1,2}/\d{2,4}|(?:19|20)\d{2}|present|current|" + MONTH_RE + r")$", re.IGNORECASE
)
REMOTE_RE = re.compile(
    r"\b(fully\s+remote|remote[- ](work|role|position|job|friendly|first)|"
    r"remote\s+(work|roles?|positions?|jobs?|opportunit\w*)|open\s+to\s+remote|work\s+from\s+home)\b",
    re.IGNORECASE,
)
SENIOR_KEYWORDS = ("senior", "sr.", "staff", "principal", "lead ", "head of")
JUNIOR_KEYWORDS = ("junior", "jr.", "entry level", "entry-level", "intern", "associate")
LOCATION_RE = re.compile(r"\b([A-Z][a-zA-Z.]+(?:\s[A-Z][a-zA-Z.]+)*),\s*([A-Z]{2})\b")
YEARS_RE = re.compile(r"(\d+)\+?\s*years?", re.IGNORECASE)


def extract_text_from_pdf(path):
    from pypdf import PdfReader

    reader = PdfReader(path)
    return "\n".join(page.extract_text() or "" for page in reader.pages)


def extract_text_from_docx(path):
    import docx

    doc = docx.Document(path)
    return "\n".join(p.text for p in doc.paragraphs)


class ResumeParser:
    def __init__(self, resume_path, model=None):
        self.resume_path = Path(resume_path)
        self.model = model or os.environ.get("RESUME_PARSER_MODEL", DEFAULT_MODEL)

    def _extract_text(self):
        suffix = self.resume_path.suffix.lower()
        if suffix == ".pdf":
            return extract_text_from_pdf(self.resume_path)
        if suffix == ".docx":
            return extract_text_from_docx(self.resume_path)
        raise ValueError(f"Unsupported resume format '{suffix}'. Please upload a .pdf or .docx file.")

    def parse(self):
        """Parse the resume into a job-search profile.

        Uses Claude if ANTHROPIC_API_KEY is set and the call succeeds; otherwise (or if the
        API call fails, e.g. no credit) falls back to free local keyword/pattern extraction.
        """
        text = self._extract_text().strip()
        if not text:
            raise ValueError(
                "Could not extract any text from this resume. It may be a scanned image without selectable text."
            )

        if os.environ.get("ANTHROPIC_API_KEY"):
            try:
                return self._parse_with_claude(text)
            except Exception as e:
                print(f"Claude resume parsing unavailable ({e}); falling back to local keyword extraction.")

        return self._parse_locally(text)

    def _parse_with_claude(self, text):
        from anthropic import Anthropic

        client = Anthropic(api_key=os.environ["ANTHROPIC_API_KEY"])
        response = client.messages.create(
            model=self.model,
            max_tokens=1024,
            tools=[RESUME_EXTRACTION_TOOL],
            tool_choice={"type": "tool", "name": "record_resume_profile"},
            messages=[
                {
                    "role": "user",
                    "content": (
                        "Extract a job-search profile from this resume text.\n\n"
                        f"{text[:MAX_RESUME_CHARS]}"
                    ),
                }
            ],
        )

        for block in response.content:
            if block.type == "tool_use" and block.name == "record_resume_profile":
                profile = dict(block.input)
                profile["location"] = profile.get("location") or None
                profile["skills"] = profile.get("skills") or []
                profile["search_terms"] = profile.get("search_terms") or []
                profile["parsed_with"] = "claude"
                if not profile["search_terms"]:
                    raise RuntimeError("Claude could not determine a job title to search for from this resume.")
                return profile

        raise RuntimeError("Claude did not return a structured resume profile.")

    def _parse_locally(self, text):
        lines = [line.strip() for line in text.splitlines() if line.strip()]
        flat_text = re.sub(r"\s+", " ", text).strip()
        lower_text = flat_text.lower()

        sections = self._split_sections(flat_text)

        # Prefer clean standalone title lines when the extractor preserved real line breaks;
        # fall back to date-anchored scanning of the experience section (or whole doc) when
        # everything came out as a handful of run-on lines instead (common with some PDFs).
        search_terms = self._extract_titles_from_lines(lines)
        if not search_terms:
            search_terms = self._extract_titles_anchored(sections.get("experience", flat_text))
        if not search_terms:
            search_terms = self._extract_titles_anchored(flat_text)
        if not search_terms:
            raise RuntimeError(
                "Couldn't detect a job title from this resume using free local keyword extraction. "
                "Add ANTHROPIC_API_KEY for smarter parsing, or pass --search-term explicitly."
            )

        location = None
        for line in lines:
            loc_match = LOCATION_RE.search(line)
            if loc_match:
                location = f"{loc_match.group(1)}, {loc_match.group(2)}"
                break

        is_remote = bool(REMOTE_RE.search(lower_text))

        years_match = YEARS_RE.search(flat_text)
        years = int(years_match.group(1)) if years_match else None
        if any(kw in lower_text for kw in SENIOR_KEYWORDS) or (years and years >= 8):
            seniority = "senior"
        elif any(kw in lower_text for kw in JUNIOR_KEYWORDS) or (years is not None and years <= 1):
            seniority = "junior"
        else:
            seniority = "mid"

        return {
            "search_terms": search_terms,
            "location": location,
            "is_remote": is_remote,
            "skills": self._extract_skills(sections.get("skills", "")),
            "seniority": seniority,
            "parsed_with": "local",
        }

    @staticmethod
    def _split_sections(flat_text):
        """Slice whitespace-flattened resume text into named sections by heading keyword."""
        matches = [m for m in HEADING_RE.finditer(flat_text) if m.group(0)[0].isupper()]
        sections = {}
        for i, m in enumerate(matches):
            key = HEADING_ALIASES.get(m.group(0).lower())
            if not key:
                continue
            start = m.end()
            end = matches[i + 1].start() if i + 1 < len(matches) else len(flat_text)
            sections[key] = sections.get(key, "") + " " + flat_text[start:end]
        return sections

    @staticmethod
    def _is_date_token(token):
        return bool(DATE_TOKEN_RE.match(token.strip(" .,;()")))

    @staticmethod
    def _extract_titles_from_lines(lines):
        """Pick up title keywords on short standalone lines (works when line breaks are intact)."""
        titles = []
        seen = set()
        for line in lines[:80]:
            if len(line) > 80:
                continue
            low = line.lower()
            if any(kw in low for kw in TITLE_KEYWORDS):
                cleaned = line.strip(" •-|\t")
                if cleaned.lower() not in seen:
                    seen.add(cleaned.lower())
                    titles.append(cleaned)
            if len(titles) >= 3:
                break
        return titles

    @staticmethod
    def _extract_titles_anchored(text_blob):
        """Find job-title phrases by anchoring on a title keyword followed by a date range."""
        words = text_blob.split(" ")
        titles = []
        seen = set()

        for i, word in enumerate(words):
            bare = re.sub(r"[^a-zA-Z]", "", word).lower()
            if bare not in TITLE_KEYWORDS:
                continue

            lookahead = words[i + 1 : i + 9]
            if not any(ResumeParser._is_date_token(t) for t in lookahead):
                continue

            start = i
            while start > 0 and i - start < 4:
                prev_raw = words[start - 1]
                prev = prev_raw.strip(" .,;:|()")
                if not prev or prev_raw.rstrip().endswith(",") or STATE_ABBR_RE.match(prev) or not prev[0].isupper():
                    break
                start -= 1

            end = i
            while end + 1 < len(words) and end - start < 6:
                nxt_raw = words[end + 1]
                nxt = nxt_raw.strip(" .,;:|()")
                if ResumeParser._is_date_token(nxt):
                    break
                if nxt in ("-", "–", "—") or (nxt and nxt[0].isupper()):
                    end += 1
                else:
                    break

            phrase = " ".join(w.strip(" .,;:|()") for w in words[start : end + 1]).strip()
            if phrase and phrase.lower() not in seen and 1 <= len(phrase.split()) <= 7:
                seen.add(phrase.lower())
                titles.append(phrase)
            if len(titles) >= 3:
                break

        return titles

    @staticmethod
    def _extract_skills(skills_text):
        skills_text = skills_text.strip()
        if not skills_text:
            return []

        parts = re.split(r"[●•▪]", skills_text) or [skills_text]
        tokens = []
        for part in parts:
            part = part.strip(" :;")
            if not part:
                continue
            if ":" in part:
                part = part.split(":", 1)[1]
            tokens.extend(part.split(","))

        skills = [re.sub(r"\s+", " ", t).strip(" .;") for t in tokens]
        return [s for s in skills if 2 <= len(s) <= 40][:40]
