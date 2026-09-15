import json
import asyncio
import logging
from typing import Optional, List, Dict, Any
from datetime import datetime, timezone
from fastapi import status
import httpx
from sqlalchemy.orm import Session

from app.models.submissions import Submission
from app.models.chats import Conversation, Message
from app.models.admins import Admin
from app.models.prompts import Prompt
from app.models.ai_generations import AiGeneration
from app.models.activities import SubmissionActivity
from app.models.enums import AdminRole, AiGenerationStatus, SubmissionStatus, MessageSenderType
from app.schema.ai import CvGenerateRequest, StructuredCvData, StructuredCvPersonal, StructuredCvExperience, StructuredCvEducation, StructuredCvProject, StructuredCoverLetter
from app.services.admin.prompt import get_active_master_prompt, seed_default_prompts_if_empty
from app.utils.settings import settings
from app.utils.custom_response import success_response, error_response
from app.utils.websocket_manager import manager

logger = logging.getLogger(__name__)


def build_generation_prompt_context(
    submission: Submission,
    messages: List[Message],
    custom_instructions: Optional[str] = None,
) -> str:
    """
    Combines client submission data, job description, client-admin chat transcript,
    and custom admin instructions into a unified prompt context.
    """
    client = submission.client
    client_name = f"{client.first_name} {client.last_name}" if client else "Client"

    context_parts = []
    context_parts.append("=== CLIENT INFORMATION ===")
    context_parts.append(f"Full Name: {client_name}")
    if client:
        context_parts.append(f"Email: {client.email}")
        if client.phone:
            context_parts.append(f"Phone: {client.phone}")

    context_parts.append(f"Target Position: {submission.target_position or 'Not specified'}")
    if submission.target_company:
        context_parts.append(f"Target Company: {submission.target_company}")

    if submission.job_description:
        context_parts.append(f"\n=== TARGET JOB DESCRIPTION ===\n{submission.job_description}")

    if submission.raw_data:
        context_parts.append(f"\n=== SUBMITTED RAW CV / BACKGROUND DATA ===\n{submission.raw_data}")

    # Add chat transcript if available
    if messages:
        context_parts.append("\n=== CLIENT-ADMIN CHAT TRANSCRIPT (CRITICAL ADDITIONAL METRICS & CONTEXT) ===")
        for msg in messages:
            sender_label = "CLIENT" if msg.sender_type == MessageSenderType.CLIENT.value else "ADMIN"
            context_parts.append(f"[{sender_label}]: {msg.message}")

    if custom_instructions and custom_instructions.strip():
        context_parts.append(f"\n=== ADMIN SPECIAL INSTRUCTIONS ===\n{custom_instructions.strip()}")

    return "\n".join(context_parts)


def _generate_mock_structured_cv(submission: Submission, custom_instructions: Optional[str] = None) -> dict:
    """Fallback generator for offline/testing/dev environments when no live API key is configured."""
    client = submission.client
    client_name = f"{client.first_name} {client.last_name}" if client else "Robert Kim"
    target_role = submission.target_position or "Senior Backend Engineer"
    target_company = submission.target_company or "TechCorp"

    extra_note = ""
    if custom_instructions:
        extra_note = f" Highlighted note: {custom_instructions}"

    return {
        "personal_info": {
            "full_name": client_name,
            "email": client.email if client else "robert.kim@example.com",
            "phone": client.phone if client and client.phone else "+1 (555) 234-5678",
            "location": "San Francisco, CA",
            "linkedin": f"linkedin.com/in/{client_name.lower().replace(' ', '')}",
            "portfolio": "github.com/dev-lead",
            "target_role": target_role,
        },
        "professional_summary": (
            f"Results-driven {target_role} with 7+ years of experience designing scalable microservices, "
            f"high-throughput REST/gRPC APIs, and cloud infrastructure. Demonstrated success optimizing system "
            f"performance for enterprise platforms like {target_company}. Reduced API response latency by 40% and "
            f"scaled backend architecture to reliably handle 5M+ daily active requests.{extra_note}"
        ),
        "work_experience": [
            {
                "job_title": target_role,
                "company": target_company,
                "location": "San Francisco, CA",
                "start_date": "2022-03",
                "end_date": "Present",
                "is_current": True,
                "bullet_points": [
                    "Architected high-concurrency event-driven backend services handling over 5 million API requests daily with 99.99% uptime.",
                    "Optimized PostgreSQL database query indexing and Redis caching layer, successfully reducing P99 latency by 40%.",
                    "Led cross-functional team of 6 engineers in migrating monolithic legacy service to FastAPI microservices.",
                    "Implemented CI/CD automated test pipelines reducing deployment rollback rates by 35%.",
                ],
            },
            {
                "job_title": "Software Engineer",
                "company": "DataTech Solutions",
                "location": "San Jose, CA",
                "start_date": "2019-06",
                "end_date": "2022-02",
                "is_current": False,
                "bullet_points": [
                    "Developed asynchronous RESTful endpoints using Python and SQLAlchemy for real-time analytics dashboard.",
                    "Configured Dockerized container infrastructure and Kubernetes deployment manifests.",
                ],
            },
        ],
        "skills": {
            "Languages & Frameworks": ["Python", "FastAPI", "Go", "SQL", "TypeScript", "Node.js"],
            "Databases & Storage": ["PostgreSQL", "Redis", "MongoDB", "Alembic"],
            "Cloud & DevOps": ["AWS (EC2, S3, RDS)", "Docker", "Kubernetes", "CI/CD", "Nginx"],
            "Architecture & Tools": ["Microservices", "RESTful APIs", "WebSockets", "Git", "pytest"],
        },
        "education": [
            {
                "degree": "B.S. in Computer Science",
                "institution": "University of California, Berkeley",
                "location": "Berkeley, CA",
                "graduation_year": "2019",
                "honors": "Magna Cum Laude",
            }
        ],
        "projects": [
            {
                "title": "High-Throughput Distributed Rate Limiter",
                "description": "Engineered sliding-window rate limiter using Redis and Go capable of processing 50k requests/sec.",
                "tech_stack": ["Go", "Redis", "Docker"],
                "link": "github.com/example/rate-limiter",
            }
        ],
        "certifications": [
            "AWS Certified Solutions Architect – Associate",
            "Certified Kubernetes Administrator (CKA)",
        ],
    }



# ---------------------------------------------------------------------------
# Strict JSON output schema appended to every LLM system prompt.
# This ensures the model returns exactly the fields our Pydantic schema expects,
# regardless of how the admin-defined prompt is written.
# ---------------------------------------------------------------------------
_JSON_SCHEMA_INSTRUCTION = """
---
CRITICAL OUTPUT FORMAT INSTRUCTIONS — YOU MUST FOLLOW THESE EXACTLY:

You MUST return a single valid JSON object with EXACTLY these top-level keys
(no extra keys, no renamed keys, no nested wrappers):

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
      "is_current": <boolean — true only for the most recent role if still active>,
      "bullet_points": ["<string — one sentence, starts with action verb, includes metric>", ...]
    }
  ],
  "skills": {
    "<category label e.g. 'B2B SaaS Product Management'>": ["<skill>", ...]
  },
  "technical_tools": "<single comma-separated string of all tools and technologies e.g. 'SQL, Python, Salesforce, Jira, Power BI, Tableau, AWS, Azure, ...' — DO NOT use a list, must be a plain string>",
  "education": [
    {
      "degree": "<string e.g. 'PhD. in Bioenvironmental Science'>",
      "institution": "<string e.g. 'Morgan State University, Baltimore'>",
      "location": "<string or null>",
      "start_date": "<string e.g. 'Jan 2018' or null>",
      "graduation_year": "<string e.g. 'May 2022' or null>",
      "honors": "<GPA as string e.g. '4.0' or null>"
    }
  ],
  "projects": [
    {
      "title": "<string>",
      "description": "<string>",
      "tech_stack": ["<string>", ...],
      "link": "<string or null>"
    }
  ],
  "certifications": [
    {
      "name": "<string e.g. 'Salesforce Administrator (Certified)'>",
      "issuer": "<string or null>",
      "issue_date": "<string or null>",
      "expiration_date": "<string or null>"
    }
  ]
}

RULES:
- "personal_info" MUST be exactly that key name — never "contact_information" or "personal_details".
- "work_experience" MUST be exactly that key name — never "experience" or "employment".
- "technical_tools" MUST be a plain string, NOT an array or object.
- "skills" groups tools by category — "technical_tools" is a separate flat paragraph of ALL tools.
- "education" entries MUST include both "start_date" and "graduation_year" when known.
- "certifications" MUST be a list of objects, not plain strings.
- Do NOT wrap the output in a "cv", "resume", or any other parent key.
- Return ONLY the JSON object. No markdown, no explanation, no code fences.
- Do NOT fabricate any dates, companies, metrics, or qualifications not present in the source data.
"""


async def _call_openai(openai_key: str, model_name: Optional[str], user_prompt: str, system_prompt: str) -> Dict[str, Any]:
    """Internal: Execute a live OpenAI API call."""
    target_model = model_name or settings.OPENAI_MODEL
    url = "https://api.openai.com/v1/chat/completions"
    headers = {
        "Authorization": f"Bearer {openai_key}",
        "Content-Type": "application/json",
    }
    body = {
        "model": target_model,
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
            "model_used": target_model,
            "provider_used": "openai",
            "is_mock": False,
        }


async def _call_gemini(gemini_key: str, model_name: Optional[str], user_prompt: str, system_prompt: str) -> Dict[str, Any]:
    """
    Execute a live Gemini API call with exponential backoff retry for rate limits.
    Retries up to 3 times on 429 responses, respecting the API's retryDelay hint.
    Daily quota exhaustion (RPD) is not retried — it raises immediately with a clear message.
    """
    target_model = model_name or settings.GEMINI_MODEL
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{target_model}:generateContent?key={gemini_key}"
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
    last_exception = None

    async with httpx.AsyncClient(timeout=60.0) as client:
        for attempt in range(max_retries):
            resp = await client.post(url, headers=headers, json=body)

            if resp.status_code == 200:
                data = resp.json()
                candidates = data.get("candidates", [])
                if not candidates:
                    raise Exception("Gemini returned empty candidates")

                content_text = candidates[0]["content"]["parts"][0]["text"]
                usage_meta = data.get("usageMetadata", {})
                in_tokens = usage_meta.get("promptTokenCount", 0)
                out_tokens = usage_meta.get("candidatesTokenCount", 0)
                cost = round((in_tokens * 0.0000015) + (out_tokens * 0.000005), 6)

                return {
                    "structured_cv": json.loads(content_text),
                    "input_tokens": in_tokens,
                    "output_tokens": out_tokens,
                    "cost": cost,
                    "model_used": target_model,
                    "provider_used": "gemini",
                    "is_mock": False,
                }

            if resp.status_code == 429:
                error_body = resp.json()
                error_msg = error_body.get("error", {}).get("message", "")

                # Daily quota exhausted — no point retrying until midnight UTC
                if "PerDay" in error_msg or "per_day" in error_msg.lower():
                    raise Exception(
                        f"Gemini daily quota exhausted for model '{target_model}'. "
                        "The free tier allows 20 requests/day. Quota resets at midnight UTC. "
                        "Consider upgrading your Gemini API plan to remove this limit."
                    )

                # Transient rate limit — parse retryDelay from the API response and wait
                retry_delay = 30  # default fallback
                details = error_body.get("error", {}).get("details", [])
                for detail in details:
                    if detail.get("@type", "").endswith("RetryInfo"):
                        delay_str = detail.get("retryDelay", "30s")
                        try:
                            retry_delay = int(delay_str.rstrip("s")) + 2  # +2s buffer
                        except ValueError:
                            pass
                        break

                last_exception = Exception(f"Gemini API Error ({resp.status_code}): {resp.text}")
                logger.warning(
                    f"Gemini rate limit hit (attempt {attempt + 1}/{max_retries}). "
                    f"Retrying in {retry_delay}s..."
                )
                await asyncio.sleep(retry_delay)
                continue

            # Non-retryable error
            raise Exception(f"Gemini API Error ({resp.status_code}): {resp.text}")

    raise last_exception or Exception("Gemini API call failed after all retries")


async def call_llm_provider(
    provider: str,
    model_name: Optional[str],
    user_prompt: str,
    system_prompt: str,
) -> Dict[str, Any]:
    """
    Calls the appropriate LLM provider (OpenAI or Gemini) with smart fallback.

    Fallback rules:
    - If the requested provider's API key is available → use it directly.
    - If the requested provider's key is missing but the other provider's key
      IS available → silently fall back to that provider.
    - If neither key is configured → raise a user-friendly error immediately.
      (No silent mock data in production.)
    """
    requested = provider.lower()
    if requested not in ("openai", "gemini"):
        raise ValueError(f"Unsupported provider: '{requested}'. Must be 'openai' or 'gemini'.")

    openai_key = settings.OPENAI_API_KEY
    gemini_key = settings.GEMINI_API_KEY

    # ── Guard: no keys at all ────────────────────────────────────────────────
    if not openai_key and not gemini_key:
        raise Exception(
            "No AI provider API key is configured. "
            "Please add OPENAI_API_KEY or GEMINI_API_KEY to your environment variables "
            "and redeploy the service."
        )

    # Always append the strict JSON schema instruction so the LLM output
    # matches our Pydantic schema regardless of how the admin prompt is written.
    enforced_system_prompt = system_prompt + _JSON_SCHEMA_INSTRUCTION

    # ── Resolve the actual provider to use after smart fallback ─────────────
    fell_back = False
    if requested == "openai":
        if openai_key:
            actual = "openai"
        else:
            # OpenAI key missing → fall back to Gemini
            logger.warning(
                "OPENAI_API_KEY is not configured. "
                "Falling back to Gemini for this generation."
            )
            actual = "gemini"
            fell_back = True
    else:  # requested == "gemini"
        if gemini_key:
            actual = "gemini"
        else:
            # Gemini key missing → fall back to OpenAI
            logger.warning(
                "GEMINI_API_KEY is not configured. "
                "Falling back to OpenAI for this generation."
            )
            actual = "openai"
            fell_back = True

    # If we fell back to a different provider, the caller's model_name is
    # provider-specific (e.g. "gpt-4o" can't be sent to Gemini) so clear it
    # and let each provider default to its own configured model.
    effective_model = None if fell_back else model_name

    # ── Execute the resolved provider call ───────────────────────────────────
    if actual == "openai":
        result = await _call_openai(openai_key, effective_model, user_prompt, enforced_system_prompt)
    else:
        result = await _call_gemini(gemini_key, effective_model, user_prompt, enforced_system_prompt)

    # Surface fallback info in logs so it's visible in server output
    if actual != requested:
        logger.info(
            f"AI generation used '{actual}' (requested: '{requested}') "
            f"— model: {result['model_used']}"
        )

    return result


async def generate_cv_service(
    submission_id: str,
    payload: CvGenerateRequest,
    current_admin: Admin,
    db: Session,
):
    """
    Executes the full CV Generation Pipeline:
    1. Validates submission & enforces sub-admin RBAC.
    2. Fetches active System Prompt & client chat messages context.
    3. Calls LLM provider (OpenAI or Gemini) or mock generator.
    4. Parses & validates returned output against StructuredCvData Pydantic schema.
    5. Records metadata in ai_generations table.
    6. Updates submission status to 'review' / 'ai_generated'.
    7. Broadcasts WebSocket event.
    """
    # 1. Fetch submission
    submission = db.query(Submission).filter(Submission.id == submission_id).first()
    if not submission:
        return error_response(
            status_code=status.HTTP_404_NOT_FOUND,
            message="Submission not found",
        )

    # Sub-admin RBAC check: sub-admins can only generate for assigned submissions
    is_restricted = current_admin.role in [AdminRole.SUB_ADMIN.value]
    if is_restricted and submission.assigned_to_id != current_admin.id:
        return error_response(
            status_code=status.HTTP_403_FORBIDDEN,
            message="You do not have permission to generate CV for this submission",
        )

def select_smart_prompt_for_submission(
    submission: Submission,
    prompt_id: Optional[str],
    db: Session,
) -> Optional[Prompt]:
    """
    Smart Prompt Selection Hierarchy:
    1. Explicit prompt_id passed by admin (Highest Priority).
    2. Category & Role matching against submission.target_position among Active Prompts.
    3. Default active prompt fallback.
    """
    if prompt_id:
        return db.query(Prompt).filter(Prompt.id == prompt_id).first()

    # Query active prompts
    active_prompts = db.query(Prompt).filter(Prompt.is_active == True).all()
    if not active_prompts:
        seed_default_prompts_if_empty(db)
        active_prompts = db.query(Prompt).filter(Prompt.is_active == True).all()

    if not active_prompts:
        return get_active_master_prompt(db)

    target_pos = (submission.target_position or "").lower()

    if target_pos:
        # Phase 1: Dynamic direct match against prompt category or prompt name
        for prompt in active_prompts:
            cat = (prompt.category or "").lower()
            name = (prompt.name or "").lower()
            if cat and cat in target_pos:
                return prompt
            if name and name in target_pos:
                return prompt

        # Phase 2: Expanded broad keyword dictionaries for role categories
        tech_keywords = [
            "software", "engineer", "developer", "backend", "frontend", "fullstack", "full-stack",
            "tech", "technology", "data", "database", "dba", "code", "coder", "programming", "programmer",
            "devops", "sre", "cloud", "sysadmin", "system", "systems", "network", "security", "cybersecurity",
            "qa", "test", "tester", "automation", "ai", "ml", "machine learning", "architect", "web",
            "webmaster", "mobile", "ios", "android", "firmware", "embedded", "technical"
        ]
        product_keywords = [
            "product", "pm", "scrum", "agile", "kanban", "sprint", "project manager", "project management",
            "program manager", "owner", "producer", "business analyst", "ba", "delivery manager",
            "operations manager", "ops manager", "product owner", "product lead"
        ]
        exec_keywords = [
            "executive", "director", "vp", "vice president", "chief", "cto", "ceo", "cfo", "coo", "cmo",
            "cpo", "cio", "ciso", "head of", "lead", "principal", "founder", "co-founder", "managing director",
            "partner", "general manager", "gm", "president", "chairman"
        ]
        marketing_keywords = [
            "marketing", "marketer", "growth", "seo", "sem", "ppc", "content", "copywriter", "brand",
            "branding", "social media", "smm", "public relations", "pr", "communications", "digital marketing",
            "email marketing", "sales", "account executive", "bizdev", "business development", "customer success",
            "demand gen", "growth hacker"
        ]

        desired_category = None
        if any(kw in target_pos for kw in tech_keywords):
            desired_category = "technology"
        elif any(kw in target_pos for kw in product_keywords):
            desired_category = "product"
        elif any(kw in target_pos for kw in exec_keywords):
            desired_category = "executive"
        elif any(kw in target_pos for kw in marketing_keywords):
            desired_category = "marketing"

        if desired_category:
            for prompt in active_prompts:
                cat = (prompt.category or "").lower()
                name = (prompt.name or "").lower()
                if desired_category in cat or desired_category in name:
                    return prompt

    return active_prompts[0]


async def generate_cv_service(
    submission_id: str,
    payload: CvGenerateRequest,
    current_admin: Admin,
    db: Session,
):
    """
    Executes the full CV Generation Pipeline:
    1. Validates submission & enforces sub-admin RBAC.
    2. Fetches active System Prompt using Smart Role Matching & client chat messages context.
    3. Calls LLM provider (OpenAI or Gemini) or mock generator.
    4. Parses & validates returned output against StructuredCvData Pydantic schema.
    5. Records metadata in ai_generations table & increments prompt usage count.
    6. Updates submission status to 'review' / 'ai_generated'.
    7. Broadcasts WebSocket event.
    """
    # 1. Fetch submission
    submission = db.query(Submission).filter(Submission.id == submission_id).first()
    if not submission:
        return error_response(
            status_code=status.HTTP_404_NOT_FOUND,
            message="Submission not found",
        )

    # Sub-admin RBAC check: sub-admins can only generate for assigned submissions
    is_restricted = current_admin.role in [AdminRole.SUB_ADMIN.value]
    if is_restricted and submission.assigned_to_id != current_admin.id:
        return error_response(
            status_code=status.HTTP_403_FORBIDDEN,
            message="You do not have permission to generate CV for this submission",
        )

    # 2. Smart System Prompt Selection
    master_prompt_obj = select_smart_prompt_for_submission(
        submission=submission,
        prompt_id=payload.prompt_id,
        db=db,
    )
    if not master_prompt_obj:
        master_prompt_obj = get_active_master_prompt(db)

    system_prompt_text = master_prompt_obj.content

    # 3. Fetch chat transcript if requested
    messages = []
    if payload.include_chat_history:
        conversation = db.query(Conversation).filter(Conversation.submission_id == submission_id).first()
        if conversation:
            messages = conversation.messages or []

    # Build context string
    user_context_prompt = build_generation_prompt_context(
        submission=submission,
        messages=messages,
        custom_instructions=payload.custom_instructions,
    )

    # 4. Call LLM Service
    try:
        llm_result = await call_llm_provider(
            provider=payload.provider,
            model_name=payload.model,
            user_prompt=user_context_prompt,
            system_prompt=system_prompt_text,
        )
    except Exception as exc:
        error_msg = str(exc)
        logger.error(f"AI Generation Failed: {error_msg}")

        # Detect "no API keys configured" and return a clear 503 instead of a generic 500
        no_keys_configured = "No AI provider API key is configured" in error_msg
        http_status = (
            status.HTTP_503_SERVICE_UNAVAILABLE if no_keys_configured
            else status.HTTP_500_INTERNAL_SERVER_ERROR
        )
        user_message = (
            error_msg if no_keys_configured
            else f"AI generation failed: {error_msg}"
        )

        # Log failure record in DB
        failed_generation = AiGeneration(
            submission_id=submission_id,
            model=payload.model or "unknown",
            input_tokens=0,
            output_tokens=0,
            cost=0.0,
            status=AiGenerationStatus.FAILED.value,
            error_message=error_msg,
        )
        db.add(failed_generation)
        db.commit()
        return error_response(
            status_code=http_status,
            message=user_message,
        )

    # Populate mock data if in mock mode
    if llm_result.get("is_mock"):
        structured_dict = _generate_mock_structured_cv(submission, payload.custom_instructions)
    else:
        structured_dict = llm_result["structured_cv"]

    # Validate against StructuredCvData schema
    try:
        structured_cv_obj = StructuredCvData.model_validate(structured_dict)
    except Exception as val_err:
        logger.error(f"JSON validation error: {str(val_err)}")

        # Log failed schema validation
        failed_gen = AiGeneration(
            submission_id=submission_id,
            model=llm_result["model_used"],
            input_tokens=llm_result["input_tokens"],
            output_tokens=llm_result["output_tokens"],
            cost=llm_result["cost"],
            status=AiGenerationStatus.FAILED.value,
            error_message=f"Output failed JSON schema validation: {str(val_err)}",
        )
        db.add(failed_gen)
        db.commit()
        return error_response(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            message=f"AI output failed CV JSON schema validation: {str(val_err)}",
        )

    # 5. Log successful AiGeneration record & increment prompt usage count
    ai_gen_record = AiGeneration(
        submission_id=submission_id,
        model=llm_result["model_used"],
        input_tokens=llm_result["input_tokens"],
        output_tokens=llm_result["output_tokens"],
        cost=llm_result["cost"],
        status=AiGenerationStatus.SUCCESS.value,
        error_message=None,
        structured_cv_json=structured_cv_obj.model_dump(),  # Persist for document rendering
    )
    db.add(ai_gen_record)

    # Increment usage counter on prompt
    master_prompt_obj.usage_count = (master_prompt_obj.usage_count or 0) + 1

    # 6. Update Submission status & audit activity
    submission.status = SubmissionStatus.REVIEW.value
    activity = SubmissionActivity(
        submission_id=submission.id,
        activity_type="status_changed",
        title="AI CV Generated",
        description=f"Structured CV generated using model '{llm_result['model_used']}' by {current_admin.first_name} {current_admin.last_name}",
        actor_id=current_admin.id,
    )
    db.add(activity)

    db.commit()
    db.refresh(ai_gen_record)

    # 7. Broadcast WebSocket event
    await manager.broadcast_to_submission(submission_id, {
        "event": "cv_generated",
        "data": {
            "submission_id": submission_id,
            "ai_generation_id": ai_gen_record.id,
            "model": ai_gen_record.model,
            "generated_by": f"{current_admin.first_name} {current_admin.last_name}",
        },
    })

    # Determine actual provider used (may differ from requested due to smart fallback)
    actual_provider = llm_result.get("provider_used", payload.provider)
    provider_note = (
        f"Requested '{payload.provider}', used '{actual_provider}' (smart fallback — "
        f"'{payload.provider}' API key not configured)."
        if actual_provider != payload.provider
        else None
    )

    return success_response(
        status_code=status.HTTP_200_OK,
        message="Structured CV generated successfully",
        data={
            "ai_generation_id": ai_gen_record.id,
            "submission_id": submission_id,
            "model": ai_gen_record.model,
            "provider_requested": payload.provider,
            "provider_used": actual_provider,
            **({"provider_fallback_note": provider_note} if provider_note else {}),
            "input_tokens": ai_gen_record.input_tokens,
            "output_tokens": ai_gen_record.output_tokens,
            "cost": ai_gen_record.cost,
            "status": ai_gen_record.status,
            "structured_cv": structured_cv_obj.model_dump(),
        },
    )


async def get_submission_generations_service(
    submission_id: str,
    current_admin: Admin,
    db: Session,
):
    """
    Returns the log of AI generations (tokens, cost, model, status) for a specific submission.
    """
    submission = db.query(Submission).filter(Submission.id == submission_id).first()
    if not submission:
        return error_response(
            status_code=status.HTTP_404_NOT_FOUND,
            message="Submission not found",
        )

    is_restricted = current_admin.role in [AdminRole.SUB_ADMIN.value]
    if is_restricted and submission.assigned_to_id != current_admin.id:
        return error_response(
            status_code=status.HTTP_403_FORBIDDEN,
            message="You do not have permission to view generation history for this submission",
        )

    generations = db.query(AiGeneration).filter(
        AiGeneration.submission_id == submission_id
    ).order_by(AiGeneration.created_at.desc()).all()

    return success_response(
        status_code=status.HTTP_200_OK,
        message="AI generation history fetched successfully",
        data=[
            {
                "id": g.id,
                "submission_id": g.submission_id,
                "model": g.model,
                "input_tokens": g.input_tokens,
                "output_tokens": g.output_tokens,
                "cost": g.cost,
                "status": g.status,
                "error_message": g.error_message,
                "created_at": g.created_at,
            }
            for g in generations
        ],
    )


# ---------------------------------------------------------------------------
# Cover-letter JSON schema — appended alongside the CV schema instruction
# so a single LLM call returns both documents.
# ---------------------------------------------------------------------------
_COVER_LETTER_SCHEMA_EXTENSION = """

Additionally, you MUST include a second top-level key "cover_letter" in the
SAME JSON object with EXACTLY this structure:

"cover_letter": {
  "date": "<full date string e.g. 'August 31, 2026' or null>",
  "salutation": "<e.g. 'Dear Hiring Manager,'>",
  "body_paragraphs": [
    "<paragraph 1>",
    "<paragraph 2>",
    "..."
  ],
  "sign_off": "<e.g. 'Warm regards,'>",
  "signatory_name": "<Full Name and credentials e.g. 'Ayobami Adegbite, PhD'>"
}

Cover letter guidelines:
- 3–4 concise, high-impact body paragraphs.
- Each paragraph serves a distinct purpose: opener (why this role/company),
  core achievement showcase, tool/method proof, culture/fit close.
- Tone: professional, direct, first-person. No fluff.
- Reference the target company and role specifically if known.
- Draw metrics and achievements from the resume data provided.
- Do NOT fabricate information not present in the source data.
"""


def build_tailor_prompt_context(
    submission,
    messages,
    custom_instructions: Optional[str] = None,
) -> str:
    """
    Build the LLM user-context string for a Tailor Resume call.

    Priority order for resume source:
    1. submission.saved_resume_text  (pasted and saved by sub-admin — primary)
    2. submission.raw_data           (structured JSON from intake form — fallback)
    """
    client = submission.client
    client_name = f"{client.first_name} {client.last_name}" if client else "Client"

    parts: list[str] = []

    # ── Client snapshot ───────────────────────────────────────────────────
    parts.append("=== CLIENT INFORMATION ===")
    parts.append(f"Full Name: {client_name}")
    if client:
        if client.email:
            parts.append(f"Email: {client.email}")
        if client.phone:
            parts.append(f"Phone: {client.phone}")
        if client.city or client.state or client.country:
            loc = ", ".join(p for p in [client.city, client.state, client.country] if p)
            parts.append(f"Location: {loc}")
        if client.linkedin_url:
            parts.append(f"LinkedIn: {client.linkedin_url}")
        if client.portfolio_url:
            parts.append(f"Portfolio: {client.portfolio_url}")
        # Desired job titles give the AI direct context about what roles to target
        if client.desired_job_titles:
            titles = (
                ", ".join(client.desired_job_titles)
                if isinstance(client.desired_job_titles, list)
                else str(client.desired_job_titles)
            )
            parts.append(f"Desired Job Titles: {titles}")
        if client.expected_salary_range:
            parts.append(f"Expected Salary Range: {client.expected_salary_range}")
        if client.preferred_work_arrangement:
            parts.append(f"Preferred Work Arrangement: {client.preferred_work_arrangement}")
        if client.citizenship_status:
            parts.append(f"Work Authorization: {client.citizenship_status}")

    if submission.target_position:
        parts.append(f"Target Position: {submission.target_position}")
    if submission.target_company:
        parts.append(f"Target Company: {submission.target_company}")

    # ── Job description ───────────────────────────────────────────────────
    if submission.job_description:
        parts.append(f"\n=== TARGET JOB DESCRIPTION ===\n{submission.job_description}")

    # ── Resume source (saved text takes priority) ─────────────────────────
    if submission.saved_resume_text and submission.saved_resume_text.strip():
        parts.append(
            f"\n=== CANDIDATE RESUME (PRIMARY SOURCE — use this to tailor) ===\n"
            f"{submission.saved_resume_text.strip()}"
        )
    elif submission.raw_data:
        parts.append(
            f"\n=== CANDIDATE BACKGROUND DATA (FALLBACK) ===\n{submission.raw_data}"
        )

    # ── Chat transcript ───────────────────────────────────────────────────
    if messages:
        parts.append(
            "\n=== CLIENT-ADMIN CHAT TRANSCRIPT (ADDITIONAL CONTEXT) ==="
        )
        for msg in messages:
            label = "CLIENT" if msg.sender_type == "client" else "ADMIN"
            parts.append(f"[{label}]: {msg.message}")

    # ── Admin instructions ────────────────────────────────────────────────
    if custom_instructions and custom_instructions.strip():
        parts.append(
            f"\n=== ADMIN ADDITIONAL INSTRUCTIONS ===\n{custom_instructions.strip()}"
        )

    return "\n".join(parts)


async def tailor_resume_service(
    submission_id: str,
    payload,               # TailorResumeRequest
    current_admin: Admin,
    db: Session,
):
    """
    Unified Tailor Resume pipeline — one admin action that:

    1. Validates submission + RBAC.
    2. Selects the AI prompt template.
    3. Calls LLM once — returns structured CV **and** cover letter JSON.
    4. Validates both outputs against their Pydantic schemas.
    5. Persists an AiGeneration record with both JSON blobs.
    6. Renders resume (PDF + DOCX) and cover letter (PDF + DOCX) — 4 files.
    7. Uploads all 4 to Cloudinary, saves Document records.
    8. Returns download links for all 4 files in a single response.

    The sub-admin clicks one button and gets everything back immediately.
    """
    from app.services.document_service import (
        render_cv_to_html,
        render_cover_letter_to_html,
        render_pdf_bytes,
        render_docx_bytes,
        render_cover_letter_docx_bytes,
        upload_to_cloudinary,
    )
    from app.models.documents import Document

    # ── 1. Validate submission ─────────────────────────────────────────────
    submission = db.query(Submission).filter(Submission.id == submission_id).first()
    if not submission:
        return error_response(
            status_code=status.HTTP_404_NOT_FOUND,
            message="Submission not found",
        )

    is_restricted = current_admin.role == AdminRole.SUB_ADMIN.value
    if is_restricted and submission.assigned_to_id != current_admin.id:
        return error_response(
            status_code=status.HTTP_403_FORBIDDEN,
            message="You are not assigned to this submission",
        )

    if not submission.saved_resume_text and not submission.raw_data:
        return error_response(
            status_code=status.HTTP_400_BAD_REQUEST,
            message=(
                "No resume content found. Please save the candidate's resume text "
                "before tailoring."
            ),
        )

    # ── 2. Prompt selection ────────────────────────────────────────────────
    prompt_obj = select_smart_prompt_for_submission(
        submission=submission,
        prompt_id=payload.prompt_id,
        db=db,
    )
    if not prompt_obj:
        prompt_obj = get_active_master_prompt(db)

    system_prompt = prompt_obj.content

    # ── 3. Build user context ──────────────────────────────────────────────
    messages = []
    if getattr(payload, "include_chat_history", True):
        from app.models.chats import Conversation
        conv = db.query(Conversation).filter(
            Conversation.submission_id == submission_id
        ).first()
        if conv:
            messages = conv.messages or []

    user_context = build_tailor_prompt_context(
        submission=submission,
        messages=messages,
        custom_instructions=getattr(payload, "custom_instructions", None),
    )

    # ── 4. LLM call — CV + cover letter in one shot ────────────────────────
    # Extend system prompt with cover letter schema so the model returns both.
    combined_system = system_prompt + _JSON_SCHEMA_INSTRUCTION + _COVER_LETTER_SCHEMA_EXTENSION

    try:
        llm_result = await call_llm_provider(
            provider=getattr(payload, "provider", "openai"),
            model_name=getattr(payload, "model", None),
            user_prompt=user_context,
            system_prompt=combined_system,
        )
    except Exception as exc:
        err_msg = str(exc)
        logger.error(f"Tailor Resume LLM call failed: {err_msg}")

        no_keys = "No AI provider API key is configured" in err_msg
        failed_gen = AiGeneration(
            submission_id=submission_id,
            model=getattr(payload, "model", None) or "unknown",
            input_tokens=0,
            output_tokens=0,
            cost=0.0,
            status=AiGenerationStatus.FAILED.value,
            error_message=err_msg,
        )
        db.add(failed_gen)
        db.commit()
        return error_response(
            status_code=(
                status.HTTP_503_SERVICE_UNAVAILABLE if no_keys
                else status.HTTP_500_INTERNAL_SERVER_ERROR
            ),
            message=err_msg if no_keys else f"AI generation failed: {err_msg}",
        )

    raw_output = llm_result["structured_cv"]

    # ── 5. Validate outputs ────────────────────────────────────────────────
    # Extract the cover_letter sub-key before validating the CV portion.
    cover_letter_raw = raw_output.pop("cover_letter", None)

    try:
        cv_data = StructuredCvData.model_validate(raw_output)
    except Exception as exc:
        logger.error(f"CV schema validation error: {exc}")
        failed_gen = AiGeneration(
            submission_id=submission_id,
            model=llm_result["model_used"],
            input_tokens=llm_result["input_tokens"],
            output_tokens=llm_result["output_tokens"],
            cost=llm_result["cost"],
            status=AiGenerationStatus.FAILED.value,
            error_message=f"CV schema validation failed: {exc}",
        )
        db.add(failed_gen)
        db.commit()
        return error_response(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            message=f"AI CV output failed schema validation: {exc}",
        )

    cover_letter: Optional[StructuredCoverLetter] = None
    if cover_letter_raw:
        try:
            cover_letter = StructuredCoverLetter.model_validate(cover_letter_raw)
        except Exception as exc:
            logger.warning(f"Cover letter schema validation failed: {exc} — continuing without cover letter")

    # ── 6. Persist AiGeneration record ────────────────────────────────────
    ai_gen = AiGeneration(
        submission_id=submission_id,
        model=llm_result["model_used"],
        input_tokens=llm_result["input_tokens"],
        output_tokens=llm_result["output_tokens"],
        cost=llm_result["cost"],
        status=AiGenerationStatus.SUCCESS.value,
        structured_cv_json=cv_data.model_dump(),
        cover_letter_json=cover_letter.model_dump() if cover_letter else None,
    )
    db.add(ai_gen)
    prompt_obj.usage_count = (prompt_obj.usage_count or 0) + 1

    # Update submission status
    submission.status = SubmissionStatus.REVIEW.value
    from app.models.activities import SubmissionActivity
    db.add(SubmissionActivity(
        submission_id=submission.id,
        activity_type="status_changed",
        title="Resume Tailored",
        description=(
            f"Resume and cover letter generated using model "
            f"'{llm_result['model_used']}' by "
            f"{current_admin.first_name} {current_admin.last_name}"
        ),
        actor_id=current_admin.id,
    ))

    db.flush()  # get ai_gen.id before creating Document records

    # ── 7. Render + upload all 4 files ────────────────────────────────────
    client_first = (
        submission.client.first_name.strip()
        if submission.client and submission.client.first_name
        else f"document_{submission_id[:8]}"
    )

    def _next_version(kind: str, fmt: str) -> int:
        return (
            db.query(Document)
            .filter(
                Document.submission_id == submission_id,
                Document.file_type == fmt,
                Document.document_kind == kind,
            )
            .count()
        ) + 1

    def _render_and_upload(
        kind: str,
        fmt: str,
        file_bytes: bytes,
        version: int,
    ) -> dict:
        suffix = "" if kind == "resume" else "_cover_letter"
        file_name = f"{client_first}{suffix}.{fmt}"
        public_id = (
            f"ai_cv_generator/documents/{submission_id}"
            f"/{kind}_{fmt}_v{version}"
        )
        cloud = upload_to_cloudinary(
            file_bytes=file_bytes,
            public_id=public_id,
            resource_type="raw",
            format=fmt,
        )
        doc = Document(
            submission_id=submission_id,
            ai_generation_id=ai_gen.id,
            file_url=cloud["secure_url"],
            file_name=file_name,
            public_id=cloud["public_id"],
            file_type=fmt,
            document_kind=kind,
            version=version,
        )
        db.add(doc)
        db.flush()
        return {
            "id":            doc.id,
            "file_name":     doc.file_name,
            "file_url":      doc.file_url,
            "file_type":     doc.file_type,
            "document_kind": doc.document_kind,
            "version":       doc.version,
        }

    created_docs = []
    errors = []

    # Pre-render HTML once each (shared by PDF step)
    cv_html = render_cv_to_html(cv_data)
    cl_html = render_cover_letter_to_html(cv_data, cover_letter) if cover_letter else None

    for fmt in ("pdf", "docx"):
        # ── Resume ────────────────────────────────────────────────────────
        try:
            rb = render_pdf_bytes(cv_html) if fmt == "pdf" else render_docx_bytes(cv_data)
            created_docs.append(
                _render_and_upload("resume", fmt, rb, _next_version("resume", fmt))
            )
        except Exception as exc:
            logger.error(f"Resume {fmt.upper()} render/upload failed: {exc}")
            errors.append(f"resume_{fmt}: {exc}")

        # ── Cover letter ──────────────────────────────────────────────────
        if cover_letter and cl_html:
            try:
                cb = (
                    render_pdf_bytes(cl_html)
                    if fmt == "pdf"
                    else render_cover_letter_docx_bytes(cv_data, cover_letter)
                )
                created_docs.append(
                    _render_and_upload(
                        "cover_letter", fmt, cb,
                        _next_version("cover_letter", fmt),
                    )
                )
            except Exception as exc:
                logger.error(f"Cover letter {fmt.upper()} render/upload failed: {exc}")
                errors.append(f"cover_letter_{fmt}: {exc}")

    db.commit()

    # ── 8. WebSocket broadcast ────────────────────────────────────────────
    await manager.broadcast_to_submission(submission_id, {
        "event": "resume_tailored",
        "data": {
            "submission_id":    submission_id,
            "ai_generation_id": ai_gen.id,
            "model":            ai_gen.model,
            "documents":        created_docs,
            "generated_by":     f"{current_admin.first_name} {current_admin.last_name}",
        },
    })

    actual_provider = llm_result.get("provider_used", getattr(payload, "provider", "openai"))

    return success_response(
        status_code=status.HTTP_201_CREATED,
        message=(
            f"Resume tailored successfully — "
            f"{len(created_docs)} file(s) ready for download"
            + (f". Warnings: {'; '.join(errors)}" if errors else "")
        ),
        data={
            "ai_generation_id": ai_gen.id,
            "submission_id":    submission_id,
            "model":            ai_gen.model,
            "provider_used":    actual_provider,
            "input_tokens":     ai_gen.input_tokens,
            "output_tokens":    ai_gen.output_tokens,
            "cost":             ai_gen.cost,
            "documents":        created_docs,
        },
    )


# ---------------------------------------------------------------------------
# OpenAI model listing — for the frontend dropdown
# ---------------------------------------------------------------------------

# Non-chat model types to exclude — this is a blocklist, not an allowlist.
# ANY gpt-* model that doesn't match these tags is treated as chat-capable.
# New GPT generations (gpt-5, gpt-6, gpt-7 …) are included automatically
# without any code changes.
_NON_CHAT_TAGS = (
    "instruct",
    "vision",
    "ft:",          # fine-tuned variants
    "whisper",
    "tts",
    "dall-e",
    "embed",
    "davinci",
    "babbage",
    "curie",
    "ada",
    "search",
    "similarity",
    "code-",        # legacy Codex
    "realtime",     # audio/realtime models
    "audio",
    "transcribe",
    "translate",
)

# Optional static metadata for well-known models.
# Used to provide nicer labels, tier badges, and cost notes.
# Unknown models get auto-generated values — no need to add new entries here
# as new models are released.
_MODEL_METADATA: dict[str, dict] = {
    # ── GPT-6 ────────────────────────────────────────────────────────────
    "gpt-6-astra":             {"label": "GPT-6 Astra",        "tier": "flagship",    "note": "Most capable — Critical safety tier"},
    # ── GPT-5 ────────────────────────────────────────────────────────────
    "gpt-5":                   {"label": "GPT-5",              "tier": "flagship",    "note": "Latest flagship model"},
    "gpt-5-mini":              {"label": "GPT-5 Mini",         "tier": "standard",    "note": "Fast & cost-efficient"},
    # ── GPT-4o ───────────────────────────────────────────────────────────
    "gpt-4o":                  {"label": "GPT-4o",             "tier": "recommended", "note": "Best quality — fast"},
    "gpt-4o-mini":             {"label": "GPT-4o Mini",        "tier": "standard",    "note": "Fast & cost-efficient"},
    # ── GPT-4 ────────────────────────────────────────────────────────────
    "gpt-4-turbo":             {"label": "GPT-4 Turbo",        "tier": "standard",    "note": "Long-context tasks"},
    "gpt-4-turbo-preview":     {"label": "GPT-4 Turbo Preview","tier": "standard",    "note": "Preview channel"},
    "gpt-4":                   {"label": "GPT-4",              "tier": "standard",    "note": "Stable, reliable"},
    # ── GPT-3.5 ──────────────────────────────────────────────────────────
    "gpt-3.5-turbo":           {"label": "GPT-3.5 Turbo",      "tier": "budget",      "note": "Fastest — testing only"},
}


def _is_chat_model(model_id: str) -> bool:
    """
    Return True if the model ID looks like a chat-capable GPT model.

    Strategy: accept anything that starts with 'gpt-' and does NOT contain
    a non-chat tag.  This automatically includes every future GPT generation
    without needing a code change.
    """
    if not model_id.startswith("gpt-"):
        return False
    return not any(tag in model_id for tag in _NON_CHAT_TAGS)


def _generation_rank(model_id: str) -> tuple:
    """
    Return a sort key so newer / higher-capability models float to the top.

    Key: (-major_version, -has_no_suffix, model_id)
      - Higher major version  → smaller negative → sorts first
      - Base model (no suffix) sorts before variants in the same generation
    """
    import re
    # Extract the leading integer after 'gpt-'  e.g. gpt-6 → 6, gpt-4o → 4
    match = re.match(r"gpt-(\d+)", model_id)
    major = int(match.group(1)) if match else 0
    # Models with no suffix after the version number rank higher
    is_base = model_id in (f"gpt-{major}", f"gpt-{major}o", f"gpt-{major}-astra")
    return (-major, 0 if is_base else 1, model_id)


def _auto_enrich(model_id: str) -> dict:
    """
    Generate a label, tier, and note for a model that isn't in _MODEL_METADATA.
    Produces human-readable output for any future gpt-N / gpt-N-* model.
    """
    import re
    # Pretty-print: gpt-6-astra → "GPT-6 Astra", gpt-4o-mini → "GPT-4o Mini"
    label = re.sub(r"^gpt-", "GPT-", model_id)
    label = re.sub(r"-", " ", label).title()

    # Infer tier from name
    if any(k in model_id for k in ("mini", "nano", "3.5")):
        tier = "budget"
    elif any(k in model_id for k in ("astra", "pro", "ultra", "max")):
        tier = "flagship"
    elif "preview" in model_id or "beta" in model_id:
        tier = "preview"
    else:
        tier = "standard"

    return {"label": label, "tier": tier, "note": ""}


# Static curated fallback — shown when the OpenAI API is unreachable.
# Covers all well-known models so the frontend is never left empty.
_CURATED_FALLBACK = [
    {
        "id":    mid,
        "label": meta["label"],
        "tier":  meta["tier"],
        "note":  meta["note"],
    }
    for mid, meta in _MODEL_METADATA.items()
]


async def get_ai_models_service(current_admin) -> dict:
    """
    Fetch all chat-capable OpenAI models dynamically and return a sorted list
    for the frontend model-selection dropdown.

    Uses a blocklist approach — every gpt-* model that isn't a non-chat type
    (whisper, tts, dall-e, etc.) is included.  New GPT generations appear
    automatically without any code changes.

    Falls back to a curated static list if the OpenAI API is unreachable.
    """
    openai_key = settings.OPENAI_API_KEY

    if not openai_key:
        logger.warning("OPENAI_API_KEY not configured — returning curated model list")
        return success_response(
            status_code=200,
            message="Model list returned from curated defaults (no API key configured)",
            data={"models": _CURATED_FALLBACK, "source": "curated"},
        )

    url = "https://api.openai.com/v1/models"
    headers = {"Authorization": f"Bearer {openai_key}"}

    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.get(url, headers=headers)

        if resp.status_code != 200:
            logger.warning(f"OpenAI /v1/models returned {resp.status_code} — using curated fallback")
            return success_response(
                status_code=200,
                message="Model list returned from curated defaults",
                data={"models": _CURATED_FALLBACK, "source": "curated"},
            )

        all_models = resp.json().get("data", [])

    except Exception as exc:
        logger.warning(f"OpenAI /v1/models call failed: {exc} — using curated fallback")
        return success_response(
            status_code=200,
            message="Model list returned from curated defaults",
            data={"models": _CURATED_FALLBACK, "source": "curated"},
        )

    # ── Filter to chat-capable GPT models only ────────────────────────────
    chat_models = [m for m in all_models if _is_chat_model(m["id"])]

    # Sort: newest generation first, base model before variants, then alpha
    chat_models.sort(key=lambda m: _generation_rank(m["id"]))

    # ── Enrich each model with label / tier / note ────────────────────────
    enriched = []
    for m in chat_models:
        mid = m["id"]
        meta = _MODEL_METADATA.get(mid) or _auto_enrich(mid)
        enriched.append({
            "id":    mid,
            "label": meta["label"],
            "tier":  meta["tier"],
            "note":  meta["note"],
        })

    return success_response(
        status_code=200,
        message=f"{len(enriched)} chat model(s) available",
        data={"models": enriched, "source": "openai_api"},
    )
