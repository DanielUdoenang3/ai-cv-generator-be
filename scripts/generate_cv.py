#!/usr/bin/env python3
"""
AI CV Generator - Standalone Script
====================================

Generate tailored, ATS-optimized resumes and cover letters from candidate data
using OpenAI GPT or Google Gemini, with local PDF and DOCX rendering.

Usage:
    # Generate from input file (calls AI)
    python generate_cv.py --input candidate.json --output ./output

    # Render-only mode (AI already called, structured JSON provided)
    python generate_cv.py --render-only --structured-cv cv_data.json --output ./output

Requirements:
    - OPENAI_API_KEY or GEMINI_API_KEY environment variable
    - Install dependencies: pip install -r requirements-skill.txt
"""

import argparse
import asyncio
import io
import json
import logging
import os
import sys
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

# ── Pydantic models ─────────────────────────────────────────────────────────
try:
    from pydantic import BaseModel, Field, field_validator
except ImportError:
    print("Error: pydantic not installed. Run: pip install pydantic")
    sys.exit(1)


class StructuredCvPersonal(BaseModel):
    full_name: str
    email: Optional[str] = None
    phone: Optional[str] = None
    location: Optional[str] = None
    linkedin: Optional[str] = None
    portfolio: Optional[str] = None
    target_role: Optional[str] = None


class StructuredCvExperience(BaseModel):
    job_title: str
    company: str
    location: Optional[str] = None
    start_date: Optional[str] = None
    end_date: Optional[str] = None
    is_current: bool = False
    bullet_points: List[str] = Field(default_factory=list)


class StructuredCvEducation(BaseModel):
    degree: str
    institution: str
    location: Optional[str] = None
    start_date: Optional[str] = None
    graduation_year: Optional[str] = None
    honors: Optional[str] = None


class StructuredCvProject(BaseModel):
    title: str
    description: str
    tech_stack: List[str] = Field(default_factory=list)
    link: Optional[str] = None


class StructuredCvCertification(BaseModel):
    name: str
    issuer: Optional[str] = None
    issue_date: Optional[str] = None
    expiration_date: Optional[str] = None

    @classmethod
    def from_raw(cls, value) -> "StructuredCvCertification":
        if isinstance(value, str):
            return cls(name=value)
        if isinstance(value, dict):
            return cls(
                name=value.get("name") or value.get("title") or str(value),
                issuer=value.get("issuer") or value.get("organization"),
                issue_date=value.get("issue_date") or value.get("date"),
                expiration_date=value.get("expiration_date") or value.get("expiry"),
            )
        return cls(name=str(value))


class StructuredCvData(BaseModel):
    personal_info: StructuredCvPersonal
    professional_summary: str
    work_experience: List[StructuredCvExperience] = Field(default_factory=list)
    skills: Dict[str, List[str]] = Field(default_factory=dict)
    technical_tools: Optional[str] = None
    education: List[StructuredCvEducation] = Field(default_factory=list)
    projects: List[StructuredCvProject] = Field(default_factory=list)
    certifications: List[StructuredCvCertification] = Field(default_factory=list)

    @field_validator("certifications", mode="before")
    @classmethod
    def coerce_certifications(cls, values: list) -> list:
        return [
            StructuredCvCertification.from_raw(v) if not isinstance(v, StructuredCvCertification) else v
            for v in (values or [])
        ]


class StructuredCoverLetter(BaseModel):
    date: Optional[str] = None
    salutation: Optional[str] = "Dear Hiring Manager,"
    body_paragraphs: List[str] = Field(default_factory=list)
    sign_off: Optional[str] = "Warm regards,"
    signatory_name: Optional[str] = None


# ── Logging setup ───────────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger(__name__)


# ── HTML Templates (embedded) ───────────────────────────────────────────────
RESUME_TEMPLATE = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <title>{{ cv.personal_info.full_name }}</title>
  <style>
    @page { size: letter; margin: 0.6in; }
    *, *::before, *::after { box-sizing: border-box; margin: 0; padding: 0; }
    body { font-family: "Times New Roman", Times, serif; font-size: 11pt; line-height: 1.0; color: #000000; background: #ffffff; word-wrap: break-word; overflow-wrap: break-word; hyphens: none; }
    .header { text-align: center; margin-bottom: 6pt; }
    .header .full-name { font-size: 16pt; font-weight: bold; text-transform: uppercase; letter-spacing: 0.02em; line-height: 1.1; }
    .header .contact-line { font-size: 11pt; margin-top: 2pt; }
    .header .contact-line a { color: #000000; text-decoration: none; }
    .section { margin-top: 6pt; }
    .section-title { font-size: 11pt; font-weight: bold; text-transform: uppercase; letter-spacing: 0.01em; border-bottom: 0.8pt solid #000000; padding-bottom: 1pt; margin-bottom: 4pt; }
    .summary-text { font-size: 11pt; line-height: 1.15; text-align: justify; }
    .exp-block { margin-bottom: 4pt; page-break-inside: avoid; }
    .exp-company-row { display: flex; justify-content: space-between; align-items: baseline; }
    .exp-company-name { font-weight: bold; font-size: 11pt; }
    .exp-role-row { display: flex; justify-content: space-between; align-items: baseline; }
    .exp-role { font-style: italic; font-size: 11pt; }
    .exp-dates { font-size: 11pt; white-space: nowrap; }
    .exp-bullets { margin-top: 2pt; padding-left: 0.25in; list-style-type: disc; }
    .exp-bullets li { font-size: 11pt; line-height: 1.15; margin-bottom: 2pt; text-align: justify; }
    .skills-list { padding-left: 0.25in; list-style-type: disc; }
    .skills-list li { font-size: 11pt; line-height: 1.3; margin-bottom: 2pt; }
    .skills-list li .skill-label { font-weight: bold; }
    .tools-text { font-size: 11pt; line-height: 1.15; text-align: justify; }
    .cert-list { padding-left: 0.25in; list-style-type: disc; }
    .cert-list li { font-size: 11pt; line-height: 1.3; margin-bottom: 2pt; }
    .edu-line { font-size: 11pt; line-height: 1.4; }
    .proj-block { margin-bottom: 4pt; page-break-inside: avoid; }
    .proj-title { font-weight: bold; font-size: 11pt; }
    .proj-desc { font-size: 11pt; line-height: 1.15; margin-top: 1pt; }
    .proj-stack { font-size: 10pt; margin-top: 1pt; color: #333333; }
  </style>
</head>
<body>
  <div class="header">
    <div class="full-name">{{ cv.personal_info.full_name }}</div>
    <div class="contact-line">
      {%- set parts = [] -%}
      {%- if cv.personal_info.location  -%}{%- set _ = parts.append(cv.personal_info.location)  -%}{%- endif -%}
      {%- if cv.personal_info.phone     -%}{%- set _ = parts.append(cv.personal_info.phone)     -%}{%- endif -%}
      {%- if cv.personal_info.email     -%}{%- set _ = parts.append(cv.personal_info.email)     -%}{%- endif -%}
      {%- if cv.personal_info.linkedin  -%}{%- set _ = parts.append(cv.personal_info.linkedin)  -%}{%- endif -%}
      {%- if cv.personal_info.portfolio -%}{%- set _ = parts.append(cv.personal_info.portfolio) -%}{%- endif -%}
      {{ parts | join(" | ") }}
    </div>
  </div>
  {% if cv.professional_summary %}
  <div class="section">
    <div class="section-title">Professional Summary</div>
    <p class="summary-text">{{ cv.professional_summary }}</p>
  </div>
  {% endif %}
  {% if cv.work_experience %}
  <div class="section">
    <div class="section-title">Professional Experience</div>
    {% for job in cv.work_experience %}
    <div class="exp-block">
      <div class="exp-company-row">
        <span class="exp-company-name">{{ job.company }}{% if job.location %}, {{ job.location }}{% endif %}</span>
      </div>
      <div class="exp-role-row">
        <span class="exp-role">{{ job.job_title }}</span>
        <span class="exp-dates">{{ job.start_date or "" }}{% if job.start_date %} &#8211; {% endif %}{{ "Present" if job.is_current else (job.end_date or "") }}</span>
      </div>
      {% if job.bullet_points %}
      <ul class="exp-bullets">
        {% for point in job.bullet_points %}
        <li>{{ point }}</li>
        {% endfor %}
      </ul>
      {% endif %}
    </div>
    {% endfor %}
  </div>
  {% endif %}
  {% if cv.skills %}
  <div class="section">
    <div class="section-title">Core Skills</div>
    <ul class="skills-list">
      {% for group_name, items in cv.skills.items() %}
      <li><span class="skill-label">{{ group_name }}:</span> {{ items | join(", ") }}</li>
      {% endfor %}
    </ul>
  </div>
  {% endif %}
  {% if cv.technical_tools %}
  <div class="section">
    <div class="section-title">Technical &amp; Industry Tools</div>
    <p class="tools-text">{{ cv.technical_tools }}</p>
  </div>
  {% endif %}
  {% if cv.certifications %}
  <div class="section">
    <div class="section-title">Certifications</div>
    <ul class="cert-list">
      {% for cert in cv.certifications %}
      <li>{{ cert.name }}{% if cert.issuer %} | {{ cert.issuer }}{% endif %}{% if cert.expiration_date %} (exp. {{ cert.expiration_date }}){% elif cert.issue_date %} ({{ cert.issue_date }}){% endif %}</li>
      {% endfor %}
    </ul>
  </div>
  {% endif %}
  {% if cv.education %}
  <div class="section">
    <div class="section-title">Education</div>
    {% for edu in cv.education %}
    <div class="edu-line">{{ edu.degree }} | {{ edu.institution }}{% if edu.location %}, {{ edu.location }}{% endif %}{% if edu.start_date and edu.graduation_year %} | {{ edu.start_date }} &#8211; {{ edu.graduation_year }}{% elif edu.graduation_year %} | {{ edu.graduation_year }}{% elif edu.start_date %} | {{ edu.start_date }}{% endif %}{% if edu.honors %} | GPA: {{ edu.honors }}{% endif %}</div>
    {% endfor %}
  </div>
  {% endif %}
  {% if cv.projects %}
  <div class="section">
    <div class="section-title">Projects</div>
    {% for proj in cv.projects %}
    <div class="proj-block">
      <span class="proj-title">{{ proj.title }}</span>{% if proj.link %} &mdash; <a href="{{ proj.link }}">{{ proj.link }}</a>{% endif %}
      <p class="proj-desc">{{ proj.description }}</p>
      {% if proj.tech_stack %}<p class="proj-stack"><strong>Stack:</strong> {{ proj.tech_stack | join(", ") }}</p>{% endif %}
    </div>
    {% endfor %}
  </div>
  {% endif %}
</body>
</html>"""

COVER_LETTER_TEMPLATE = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <title>{{ cv.personal_info.full_name }} — Cover Letter</title>
  <style>
    @page { size: letter; margin: 0.6in; }
    *, *::before, *::after { box-sizing: border-box; margin: 0; padding: 0; }
    body { font-family: "Times New Roman", Times, serif; font-size: 11pt; line-height: 1.15; color: #000000; background: #ffffff; hyphens: none; word-wrap: break-word; }
    .header { text-align: center; margin-bottom: 20pt; }
    .header .full-name { font-size: 16pt; font-weight: bold; text-transform: uppercase; letter-spacing: 0.02em; line-height: 1.1; }
    .header .contact-line { font-size: 11pt; margin-top: 2pt; }
    .date-line { margin-bottom: 18pt; font-size: 11pt; }
    .salutation { margin-bottom: 12pt; font-size: 11pt; }
    .body-paragraph { font-size: 11pt; line-height: 1.4; text-align: justify; margin-bottom: 12pt; }
    .sign-off { margin-top: 18pt; margin-bottom: 4pt; font-size: 11pt; }
    .signatory { font-size: 11pt; }
  </style>
</head>
<body>
  <div class="header">
    <div class="full-name">{{ cv.personal_info.full_name }}</div>
    <div class="contact-line">
      {%- set parts = [] -%}
      {%- if cv.personal_info.location  -%}{%- set _ = parts.append(cv.personal_info.location)  -%}{%- endif -%}
      {%- if cv.personal_info.phone     -%}{%- set _ = parts.append(cv.personal_info.phone)     -%}{%- endif -%}
      {%- if cv.personal_info.email     -%}{%- set _ = parts.append(cv.personal_info.email)     -%}{%- endif -%}
      {%- if cv.personal_info.linkedin  -%}{%- set _ = parts.append(cv.personal_info.linkedin)  -%}{%- endif -%}
      {%- if cv.personal_info.portfolio -%}{%- set _ = parts.append(cv.personal_info.portfolio) -%}{%- endif -%}
      {{ parts | join(" | ") }}
    </div>
  </div>
  {% if letter.date %}<div class="date-line">{{ letter.date }}</div>{% endif %}
  <div class="salutation">{{ letter.salutation or "Dear Hiring Manager," }}</div>
  {% for paragraph in letter.body_paragraphs %}<p class="body-paragraph">{{ paragraph }}</p>{% endfor %}
  <div class="sign-off">{{ letter.sign_off or "Warm regards," }}</div>
  <div class="signatory">{{ letter.signatory_name or cv.personal_info.full_name }}</div>
</body>
</html>"""


# ── AI Generation ───────────────────────────────────────────────────────────
JSON_SCHEMA_INSTRUCTION = """
---
CRITICAL OUTPUT FORMAT INSTRUCTIONS — YOU MUST FOLLOW THESE EXACTLY:

You MUST return a single valid JSON object with EXACTLY these top-level keys:

{
  "personal_info": {
    "full_name": "<string>",
    "email": "<string or null>",
    "phone": "<string or null>",
    "location": "<City, State string or null>",
    "linkedin": "<string or null>",
    "portfolio": "<string or null>",
    "target_role": "<string or null>"
  },
  "professional_summary": "<string — 3 to 5 sentences, metrics-rich, ATS-optimised>",
  "work_experience": [
    {
      "job_title": "<string>",
      "company": "<string>",
      "location": "<string or null>",
      "start_date": "<string e.g. 'Sept 2024' or null>",
      "end_date": "<string e.g. 'Feb 2023' or null>",
      "is_current": <boolean>,
      "bullet_points": ["<string — starts with action verb, includes metric>"]
    }
  ],
  "skills": {
    "<category label>": ["<skill>"]
  },
  "technical_tools": "<comma-separated string of tools>",
  "education": [
    {
      "degree": "<string>",
      "institution": "<string>",
      "location": "<string or null>",
      "start_date": "<string or null>",
      "graduation_year": "<string or null>",
      "honors": "<GPA string or null>"
    }
  ],
  "projects": [
    {
      "title": "<string>",
      "description": "<string>",
      "tech_stack": ["<string>"],
      "link": "<string or null>"
    }
  ],
  "certifications": [
    {
      "name": "<string>",
      "issuer": "<string or null>",
      "issue_date": "<string or null>",
      "expiration_date": "<string or null>"
    }
  ]
}

RULES:
- Do NOT wrap in "cv", "resume", or any other parent key.
- Return ONLY the JSON object. No markdown, no code fences, no explanation.
- Do NOT fabricate dates, companies, metrics, or qualifications not in source data.
"""

COVER_LETTER_SCHEMA = """

Additionally, include a "cover_letter" key in the SAME JSON:

"cover_letter": {
  "date": "<date string or null>",
  "salutation": "<e.g. 'Dear Hiring Manager,'>",
  "body_paragraphs": ["<paragraph 1>", "<paragraph 2>", "<paragraph 3>"],
  "sign_off": "<e.g. 'Warm regards,'>",
  "signatory_name": "<Full Name>"
}

Cover letter: 3-4 concise paragraphs, professional tone, company-specific.
"""

DEFAULT_SYSTEM_PROMPT = """You are an expert ATS-optimized resume and cover letter writer.

Your task: Transform the candidate's raw background data into a polished, tailored resume and cover letter for their target role.

Guidelines:
1. Use strong action verbs (Architected, Optimized, Led, Implemented)
2. Quantify achievements with specific metrics (40% improvement, $2M revenue, 5M requests/day)
3. Extract and naturally incorporate keywords from the job description
4. Professional summary: 3-5 sentences, results-focused, tailored to target role
5. Work experience: reverse chronological, bullet points with metrics
6. No fabrication - only use data provided
7. ATS-safe formatting - clean, single-column, no fancy graphics
8. Cover letter: 3-4 paragraphs, company-specific, evidence-based

Output both resume and cover letter in a single JSON response."""


async def call_openai(api_key: str, model: str, user_prompt: str, system_prompt: str) -> Dict[str, Any]:
    """Call OpenAI API."""
    try:
        import httpx
    except ImportError:
        print("Error: httpx not installed. Run: pip install httpx")
        sys.exit(1)

    url = "https://api.openai.com/v1/chat/completions"
    headers = {
        "Authorization": f"Bearer {api_key}",
        "Content-Type": "application/json",
    }
    body = {
        "model": model,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        "temperature": 0.3,
        "response_format": {"type": "json_object"},
    }

    async with httpx.AsyncClient(timeout=60.0) as client:
        resp = await client.post(url, headers=headers, json=body)
        if resp.status_code != 200:
            raise Exception(f"OpenAI API Error ({resp.status_code}): {resp.text}")

        data = resp.json()
        content = data["choices"][0]["message"]["content"]
        usage = data.get("usage", {})
        in_tokens = usage.get("prompt_tokens", 0)
        out_tokens = usage.get("completion_tokens", 0)
        cost = round((in_tokens * 0.0000025) + (out_tokens * 0.000010), 6)

        return {
            "structured_cv": json.loads(content),
            "input_tokens": in_tokens,
            "output_tokens": out_tokens,
            "cost": cost,
            "model_used": model,
        }


async def call_gemini(api_key: str, model: str, user_prompt: str, system_prompt: str) -> Dict[str, Any]:
    """Call Google Gemini API with retry logic."""
    try:
        import httpx
    except ImportError:
        print("Error: httpx not installed. Run: pip install httpx")
        sys.exit(1)

    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
    headers = {"Content-Type": "application/json"}
    body = {
        "contents": [
            {
                "parts": [
                    {"text": f"System Instructions:\n{system_prompt}\n\nUser Context:\n{user_prompt}"}
                ]
            }
        ],
        "generationConfig": {
            "responseMimeType": "application/json",
            "temperature": 0.3,
        },
    }

    max_retries = 3
    async with httpx.AsyncClient(timeout=60.0) as client:
        for attempt in range(max_retries):
            resp = await client.post(url, headers=headers, json=body)

            if resp.status_code == 200:
                data = resp.json()
                content_text = data["candidates"][0]["content"]["parts"][0]["text"]
                usage_meta = data.get("usageMetadata", {})
                in_tokens = usage_meta.get("promptTokenCount", 0)
                out_tokens = usage_meta.get("candidatesTokenCount", 0)
                cost = round((in_tokens * 0.0000015) + (out_tokens * 0.000005), 6)

                return {
                    "structured_cv": json.loads(content_text),
                    "input_tokens": in_tokens,
                    "output_tokens": out_tokens,
                    "cost": cost,
                    "model_used": model,
                }

            if resp.status_code == 429:
                if attempt < max_retries - 1:
                    wait_time = 30 * (attempt + 1)
                    logger.warning(f"Rate limit hit, waiting {wait_time}s before retry {attempt + 2}/{max_retries}")
                    await asyncio.sleep(wait_time)
                    continue

            raise Exception(f"Gemini API Error ({resp.status_code}): {resp.text}")


async def generate_cv_data(input_data: dict, provider: str = "openai", model: Optional[str] = None) -> dict:
    """Generate structured CV data from input using AI."""
    openai_key = os.getenv("OPENAI_API_KEY")
    gemini_key = os.getenv("GEMINI_API_KEY")

    if not openai_key and not gemini_key:
        raise Exception(
            "No AI API key found. Set OPENAI_API_KEY or GEMINI_API_KEY environment variable."
        )

    # Build user prompt
    parts = []
    parts.append("=== CANDIDATE INFORMATION ===")
    if "name" in input_data:
        parts.append(f"Full Name: {input_data['name']}")
    if "email" in input_data:
        parts.append(f"Email: {input_data['email']}")
    if "phone" in input_data:
        parts.append(f"Phone: {input_data['phone']}")
    if "location" in input_data:
        parts.append(f"Location: {input_data['location']}")
    if "target_position" in input_data:
        parts.append(f"Target Position: {input_data['target_position']}")
    if "target_company" in input_data:
        parts.append(f"Target Company: {input_data['target_company']}")

    if "job_description" in input_data:
        parts.append(f"\n=== TARGET JOB DESCRIPTION ===\n{input_data['job_description']}")

    if "background" in input_data:
        parts.append(f"\n=== CANDIDATE BACKGROUND ===\n{input_data['background']}")

    if "custom_instructions" in input_data:
        parts.append(f"\n=== SPECIAL INSTRUCTIONS ===\n{input_data['custom_instructions']}")

    user_prompt = "\n".join(parts)
    system_prompt = DEFAULT_SYSTEM_PROMPT + JSON_SCHEMA_INSTRUCTION + COVER_LETTER_SCHEMA

    # Call AI
    if provider == "openai" and openai_key:
        model = model or "gpt-4o"
        logger.info(f"Calling OpenAI {model}...")
        return await call_openai(openai_key, model, user_prompt, system_prompt)
    elif provider == "gemini" and gemini_key:
        model = model or "gemini-1.5-flash"
        logger.info(f"Calling Gemini {model}...")
        return await call_gemini(gemini_key, model, user_prompt, system_prompt)
    else:
        # Fallback
        if openai_key:
            model = model or "gpt-4o"
            logger.info(f"Falling back to OpenAI {model}...")
            return await call_openai(openai_key, model, user_prompt, system_prompt)
        else:
            model = model or "gemini-1.5-flash"
            logger.info(f"Falling back to Gemini {model}...")
            return await call_gemini(gemini_key, model, user_prompt, system_prompt)


# ── PDF Rendering ───────────────────────────────────────────────────────────
def render_pdf(html: str) -> bytes:
    """Render HTML to PDF using WeasyPrint."""
    try:
        from weasyprint import HTML
    except ImportError:
        print("Error: WeasyPrint not installed. Run: pip install weasyprint")
        sys.exit(1)

    return HTML(string=html).write_pdf()


# ── DOCX Rendering ──────────────────────────────────────────────────────────
def render_docx(cv_data: StructuredCvData) -> bytes:
    """Render CV to DOCX."""
    try:
        from docx import Document as DocxDocument
        from docx.enum.text import WD_ALIGN_PARAGRAPH
        from docx.oxml import OxmlElement
        from docx.oxml.ns import qn
        from docx.shared import Inches, Pt, RGBColor
    except ImportError:
        print("Error: python-docx not installed. Run: pip install python-docx")
        sys.exit(1)

    doc = DocxDocument()

    # Page setup
    for section in doc.sections:
        section.page_width = int(8.5 * 914400)
        section.page_height = int(11.0 * 914400)
        section.top_margin = int(0.6 * 914400)
        section.bottom_margin = int(0.6 * 914400)
        section.left_margin = int(0.6 * 914400)
        section.right_margin = int(0.6 * 914400)

    normal_style = doc.styles["Normal"]
    normal_style.paragraph_format.space_before = Pt(0)
    normal_style.paragraph_format.space_after = Pt(0)
    normal_style.font.name = "Times New Roman"
    normal_style.font.size = Pt(11)

    def _para(text: str = ""):
        p = doc.add_paragraph(text)
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(0)
        return p

    def _gap(pt: float = 4):
        p = _para()
        p.paragraph_format.space_after = Pt(pt)

    def _add_bottom_border(paragraph):
        pPr = paragraph._p.get_or_add_pPr()
        pBdr = OxmlElement("w:pBdr")
        bottom = OxmlElement("w:bottom")
        bottom.set(qn("w:val"), "single")
        bottom.set(qn("w:sz"), "6")
        bottom.set(qn("w:space"), "1")
        bottom.set(qn("w:color"), "000000")
        pBdr.append(bottom)
        pPr.append(pBdr)

    def _add_right_tab(paragraph):
        pPr = paragraph._p.get_or_add_pPr()
        tabs_el = OxmlElement("w:tabs")
        tab = OxmlElement("w:tab")
        tab.set(qn("w:val"), "right")
        tab.set(qn("w:pos"), "8640")
        tabs_el.append(tab)
        pPr.append(tabs_el)

    def _section_heading(title: str):
        _gap(4)
        p = _para()
        r = p.add_run(title.upper())
        r.bold = True
        r.font.name = "Times New Roman"
        r.font.size = Pt(11)
        _add_bottom_border(p)
        p.paragraph_format.space_after = Pt(3)

    # Name
    info = cv_data.personal_info
    p_name = _para()
    p_name.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p_name.add_run(info.full_name.upper())
    r.bold = True
    r.font.name = "Times New Roman"
    r.font.size = Pt(16)
    p_name.paragraph_format.space_after = Pt(2)

    # Contact
    contact_parts = [p for p in [info.location, info.phone, info.email, info.linkedin, info.portfolio] if p]
    if contact_parts:
        p_contact = _para()
        p_contact.alignment = WD_ALIGN_PARAGRAPH.CENTER
        r = p_contact.add_run(" | ".join(contact_parts))
        r.font.name = "Times New Roman"
        r.font.size = Pt(11)
    p_name.paragraph_format.space_after = Pt(6)

    # Summary
    if cv_data.professional_summary:
        _section_heading("Professional Summary")
        p = _para(cv_data.professional_summary)
        p.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        for r in p.runs:
            r.font.name = "Times New Roman"
            r.font.size = Pt(11)

    # Experience
    if cv_data.work_experience:
        _section_heading("Professional Experience")
        for job in cv_data.work_experience:
            p_co = _para()
            r_co = p_co.add_run(f"{job.company}, {job.location}" if job.location else job.company)
            r_co.bold = True
            r_co.font.name = "Times New Roman"
            r_co.font.size = Pt(11)
            p_co.paragraph_format.space_before = Pt(3)

            date_str = ""
            if job.start_date:
                end = "Present" if job.is_current else (job.end_date or "")
                date_str = f"{job.start_date} \u2013 {end}"

            p_role = _para()
            _add_right_tab(p_role)
            r_role = p_role.add_run(job.job_title)
            r_role.italic = True
            r_role.font.name = "Times New Roman"
            r_role.font.size = Pt(11)
            if date_str:
                p_role.add_run("\t")
                r_date = p_role.add_run(date_str)
                r_date.font.name = "Times New Roman"
                r_date.font.size = Pt(11)

            for point in job.bullet_points:
                p_b = doc.add_paragraph(style="List Bullet")
                p_b.paragraph_format.space_before = Pt(0)
                p_b.paragraph_format.space_after = Pt(2)
                p_b.paragraph_format.left_indent = Inches(0.25)
                r_b = p_b.add_run(point)
                r_b.font.name = "Times New Roman"
                r_b.font.size = Pt(11)

    # Skills
    if cv_data.skills:
        _section_heading("Core Skills")
        for group_name, items in cv_data.skills.items():
            p_sk = _para()
            p_sk.paragraph_format.space_after = Pt(2)
            r_label = p_sk.add_run(f"{group_name}: ")
            r_label.bold = True
            r_label.font.name = "Times New Roman"
            r_label.font.size = Pt(11)
            r_val = p_sk.add_run(", ".join(items))
            r_val.font.name = "Times New Roman"
            r_val.font.size = Pt(11)

    # Technical tools
    if cv_data.technical_tools:
        _section_heading("Technical & Industry Tools")
        p_tools = _para(cv_data.technical_tools.strip())
        p_tools.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        for r in p_tools.runs:
            r.font.name = "Times New Roman"
            r.font.size = Pt(11)

    # Certifications
    if cv_data.certifications:
        _section_heading("Certifications")
        for cert in cv_data.certifications:
            label = cert.name
            if cert.issuer:
                label += f" | {cert.issuer}"
            if cert.expiration_date:
                label += f" (exp. {cert.expiration_date})"
            elif cert.issue_date:
                label += f" ({cert.issue_date})"

            p_c = doc.add_paragraph(style="List Bullet")
            p_c.paragraph_format.space_before = Pt(0)
            p_c.paragraph_format.space_after = Pt(2)
            p_c.paragraph_format.left_indent = Inches(0.25)
            r_c = p_c.add_run(label)
            r_c.font.name = "Times New Roman"
            r_c.font.size = Pt(11)

    # Education
    if cv_data.education:
        _section_heading("Education")
        for edu in cv_data.education:
            parts = [edu.degree, edu.institution]
            if edu.location:
                parts.append(edu.location)
            if edu.start_date and edu.graduation_year:
                parts.append(f"{edu.start_date} \u2013 {edu.graduation_year}")
            elif edu.graduation_year:
                parts.append(edu.graduation_year)
            if edu.honors:
                parts.append(f"GPA: {edu.honors}")
            p_edu = _para(" | ".join(parts))
            p_edu.paragraph_format.space_after = Pt(2)
            for r in p_edu.runs:
                r.font.name = "Times New Roman"
                r.font.size = Pt(11)

    # Projects
    if cv_data.projects:
        _section_heading("Projects")
        for proj in cv_data.projects:
            p_pt = _para()
            p_pt.paragraph_format.space_before = Pt(3)
            r_pt = p_pt.add_run(proj.title)
            r_pt.bold = True
            r_pt.font.name = "Times New Roman"
            r_pt.font.size = Pt(11)
            if proj.link:
                r_lk = p_pt.add_run(f"  \u2014  {proj.link}")
                r_lk.font.name = "Times New Roman"
                r_lk.font.size = Pt(11)

            p_desc = _para(proj.description)
            p_desc.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
            for r in p_desc.runs:
                r.font.name = "Times New Roman"
                r.font.size = Pt(11)

            if proj.tech_stack:
                p_st = _para()
                r_stl = p_st.add_run("Stack: ")
                r_stl.bold = True
                r_stl.font.name = "Times New Roman"
                r_stl.font.size = Pt(11)
                r_stv = p_st.add_run(", ".join(proj.tech_stack))
                r_stv.font.name = "Times New Roman"
                r_stv.font.size = Pt(11)

    buf = io.BytesIO()
    doc.save(buf)
    buf.seek(0)
    return buf.read()


def render_cover_letter_docx(cv_data: StructuredCvData, letter: StructuredCoverLetter) -> bytes:
    """Render cover letter to DOCX."""
    try:
        from docx import Document as DocxDocument
        from docx.enum.text import WD_ALIGN_PARAGRAPH
        from docx.shared import Pt
    except ImportError:
        print("Error: python-docx not installed. Run: pip install python-docx")
        sys.exit(1)

    doc = DocxDocument()

    for section in doc.sections:
        section.page_width = int(8.5 * 914400)
        section.page_height = int(11.0 * 914400)
        section.top_margin = int(0.6 * 914400)
        section.bottom_margin = int(0.6 * 914400)
        section.left_margin = int(0.6 * 914400)
        section.right_margin = int(0.6 * 914400)

    normal_style = doc.styles["Normal"]
    normal_style.paragraph_format.space_before = Pt(0)
    normal_style.paragraph_format.space_after = Pt(0)
    normal_style.font.name = "Times New Roman"
    normal_style.font.size = Pt(11)

    def _para(text: str = ""):
        p = doc.add_paragraph(text)
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(0)
        return p

    def _blank(pt: float = 12):
        p = _para()
        p.paragraph_format.space_after = Pt(pt)

    def _run(paragraph, text: str, size: float = 11, bold=False):
        r = paragraph.add_run(text)
        r.font.name = "Times New Roman"
        r.font.size = Pt(size)
        r.bold = bold
        return r

    # Header
    info = cv_data.personal_info
    p_name = _para()
    p_name.alignment = WD_ALIGN_PARAGRAPH.CENTER
    _run(p_name, info.full_name.upper(), size=16, bold=True)
    p_name.paragraph_format.space_after = Pt(2)

    contact_parts = [p for p in [info.location, info.phone, info.email, info.linkedin, info.portfolio] if p]
    if contact_parts:
        p_contact = _para()
        p_contact.alignment = WD_ALIGN_PARAGRAPH.CENTER
        _run(p_contact, " | ".join(contact_parts))

    _blank(20)

    if letter.date:
        p_date = _para()
        _run(p_date, letter.date)
        _blank(18)

    p_sal = _para()
    _run(p_sal, letter.salutation or "Dear Hiring Manager,")
    _blank(12)

    for para_text in letter.body_paragraphs:
        p_body = _para()
        p_body.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        _run(p_body, para_text)
        p_body.paragraph_format.line_spacing = Pt(14)
        p_body.paragraph_format.space_after = Pt(12)

    _blank(18)
    p_so = _para()
    _run(p_so, letter.sign_off or "Warm regards,")
    p_so.paragraph_format.space_after = Pt(4)

    p_sig = _para()
    _run(p_sig, letter.signatory_name or info.full_name)

    buf = io.BytesIO()
    doc.save(buf)
    buf.seek(0)
    return buf.read()


# ── Main Function ───────────────────────────────────────────────────────────
async def main():
    parser = argparse.ArgumentParser(
        description="Generate ATS-optimized CV/Resume and Cover Letter",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "--input",
        type=str,
        help="Input JSON file with candidate data",
    )
    parser.add_argument(
        "--render-only",
        action="store_true",
        help="Render-only mode (skip AI, use --structured-cv for pre-generated JSON)",
    )
    parser.add_argument(
        "--structured-cv",
        type=str,
        help="Path to structured CV JSON (for --render-only mode)",
    )
    parser.add_argument(
        "--output",
        type=str,
        default="./output",
        help="Output directory for generated documents",
    )
    parser.add_argument(
        "--provider",
        type=str,
        choices=["openai", "gemini"],
        default="openai",
        help="AI provider (default: openai)",
    )
    parser.add_argument(
        "--model",
        type=str,
        help="Specific model name (e.g., gpt-4o, gemini-1.5-flash)",
    )
    parser.add_argument(
        "--formats",
        type=str,
        default="pdf,docx",
        help="Output formats (comma-separated: pdf,docx)",
    )

    args = parser.parse_args()

    output_dir = Path(args.output)
    output_dir.mkdir(parents=True, exist_ok=True)

    formats = [f.strip().lower() for f in args.formats.split(",")]

    # Render-only mode
    if args.render_only:
        if not args.structured_cv:
            print("Error: --structured-cv required for --render-only mode")
            sys.exit(1)

        logger.info(f"Loading structured CV from {args.structured_cv}...")
        with open(args.structured_cv, "r") as f:
            cv_json = json.load(f)

        cover_letter_json = cv_json.pop("cover_letter", None)
        cv_data = StructuredCvData.model_validate(cv_json)
        cover_letter = StructuredCoverLetter.model_validate(cover_letter_json) if cover_letter_json else None

    else:
        # AI generation mode
        if not args.input:
            print("Error: --input required (or use --render-only with --structured-cv)")
            sys.exit(1)

        logger.info(f"Loading input from {args.input}...")
        with open(args.input, "r") as f:
            input_data = json.load(f)

        logger.info("Generating CV with AI...")
        result = await generate_cv_data(input_data, provider=args.provider, model=args.model)

        logger.info(f"✓ Generation complete:")
        logger.info(f"  Model: {result['model_used']}")
        logger.info(f"  Tokens: {result['input_tokens']} in / {result['output_tokens']} out")
        logger.info(f"  Cost: ${result['cost']}")

        raw_output = result["structured_cv"]
        cover_letter_json = raw_output.pop("cover_letter", None)

        # Validate
        cv_data = StructuredCvData.model_validate(raw_output)
        cover_letter = StructuredCoverLetter.model_validate(cover_letter_json) if cover_letter_json else None

        # Save structured JSON
        full_output = cv_data.model_dump()
        if cover_letter:
            full_output["cover_letter"] = cover_letter.model_dump()

        json_path = output_dir / "structured_cv.json"
        with open(json_path, "w") as f:
            json.dump(full_output, f, indent=2)
        logger.info(f"✓ Saved structured JSON: {json_path}")

    # Render documents
    try:
        from jinja2 import Template
    except ImportError:
        print("Error: jinja2 not installed. Run: pip install jinja2")
        sys.exit(1)

    candidate_name = cv_data.personal_info.full_name.replace(" ", "_")
    created_files = []

    # Resume
    if "pdf" in formats:
        logger.info("Rendering resume PDF...")
        resume_template = Template(RESUME_TEMPLATE)
        resume_html = resume_template.render(cv=cv_data)
        resume_pdf = render_pdf(resume_html)
        pdf_path = output_dir / f"{candidate_name}_Resume.pdf"
        with open(pdf_path, "wb") as f:
            f.write(resume_pdf)
        logger.info(f"✓ Created: {pdf_path}")
        created_files.append(str(pdf_path))

    if "docx" in formats:
        logger.info("Rendering resume DOCX...")
        resume_docx = render_docx(cv_data)
        docx_path = output_dir / f"{candidate_name}_Resume.docx"
        with open(docx_path, "wb") as f:
            f.write(resume_docx)
        logger.info(f"✓ Created: {docx_path}")
        created_files.append(str(docx_path))

    # Cover Letter
    if cover_letter:
        if "pdf" in formats:
            logger.info("Rendering cover letter PDF...")
            cl_template = Template(COVER_LETTER_TEMPLATE)
            cl_html = cl_template.render(cv=cv_data, letter=cover_letter)
            cl_pdf = render_pdf(cl_html)
            cl_pdf_path = output_dir / f"{candidate_name}_CoverLetter.pdf"
            with open(cl_pdf_path, "wb") as f:
                f.write(cl_pdf)
            logger.info(f"✓ Created: {cl_pdf_path}")
            created_files.append(str(cl_pdf_path))

        if "docx" in formats:
            logger.info("Rendering cover letter DOCX...")
            cl_docx = render_cover_letter_docx(cv_data, cover_letter)
            cl_docx_path = output_dir / f"{candidate_name}_CoverLetter.docx"
            with open(cl_docx_path, "wb") as f:
                f.write(cl_docx)
            logger.info(f"✓ Created: {cl_docx_path}")
            created_files.append(str(cl_docx_path))

    print("\n" + "=" * 60)
    print("✓ SUCCESS: All documents generated!")
    print("=" * 60)
    print(f"\nGenerated {len(created_files)} file(s):")
    for file in created_files:
        print(f"  • {file}")
    print()


if __name__ == "__main__":
    asyncio.run(main())
