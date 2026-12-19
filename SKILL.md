---
name: ai-cv-generator
description: Generate tailored, ATS-optimized resumes and cover letters from candidate data and job descriptions using OpenAI GPT or Google Gemini. Use when the user asks to create, tailor, optimize, format, or generate a CV, resume, or cover letter for a specific job application.
---

# AI CV Generator

## Overview

The AI CV Generator produces professional, ATS-friendly resumes and cover letters tailored to specific job applications. It transforms raw candidate background data into polished documents optimized for applicant tracking systems and human reviewers.

**Key Capabilities:**
- Generates both resume and cover letter in one AI call
- Outputs PDF and DOCX formats locally (no cloud services required)
- ATS keyword matching from job descriptions
- Quantified achievement bullets with strong action verbs
- Professional LaTeX-style formatting (Times New Roman, clean single-column)
- Supports OpenAI GPT-4o/4o-mini and Google Gemini models
- Smart provider fallback (if one API fails, tries the other)

**Output Formats:**
- PDF: Professional single-column layout via WeasyPrint
- DOCX: Editable Microsoft Word format via python-docx
- JSON: Structured data for further processing

## Prerequisites

**Required:**
- Python 3.8 or higher
- At least one AI API key: `OPENAI_API_KEY` **OR** `GEMINI_API_KEY`

**Installation:**
```bash
pip install -r requirements-skill.txt
```

**Environment Setup:**
```bash
# Set at least one API key
export OPENAI_API_KEY="sk-..."
# OR
export GEMINI_API_KEY="..."
```

**Dependencies:**
- `pydantic` - Data validation
- `jinja2` - HTML templating
- `httpx` - HTTP client for API calls
- `weasyprint` - PDF rendering
- `python-docx` - DOCX rendering

**Note:** This skill runs **entirely locally**. No database, web server, or cloud storage required.

## Workflow for AI Assistants

When a user requests CV/resume generation, follow this exact workflow:

### Step 1: Collect Required Information

Ask the user for the following (do NOT proceed without collecting this data):

**Personal Information:**
- Full name (required)
- Email address (required)
- Phone number (required)
- Location (city, state/country)
- LinkedIn URL (optional)
- Portfolio/website URL (optional)

**Professional Background:**
- Work experience history:
  - Company name
  - Job title
  - Employment dates (start/end)
  - Location
  - Key achievements with **specific metrics** (percentages, dollar amounts, numbers)
  - 3-5 bullet points per role
- Skills (grouped by category: e.g., "Programming Languages", "Frameworks", "Cloud Platforms")
- Education:
  - Degree(s) obtained
  - Institution name
  - Graduation year
  - GPA or honors (if notable)
- Certifications (name, issuer, date)
- Projects (optional but recommended for technical roles)

**Target Job Information:**
- Target job title/position (required)
- Target company name (optional but recommended)
- **Full job description** (CRITICAL for ATS optimization)
- Any special instructions or metrics to emphasize

**Example dialogue:**
```
AI: I'll help you create a tailored resume and cover letter. I need some information first:

1. What's the target job title and company?
2. Can you paste the full job description?
3. Tell me about your most recent role (company, title, dates, key achievements with numbers/metrics)
4. What are your top technical skills?
...
```

### Step 2: Structure the Input Data

Create a JSON file containing all collected information:

**Format:**
```json
{
  "name": "Sarah Chen",
  "email": "sarah.chen@example.com",
  "phone": "+1 (555) 123-4567",
  "location": "San Francisco, CA",
  "target_position": "Senior Backend Engineer",
  "target_company": "TechCorp Inc.",
  "job_description": "[FULL JOB DESCRIPTION TEXT]",
  "background": "WORK EXPERIENCE:\n\n[Company Name], [Location]\n[Job Title] | [Start Date] - [End/Present]\n• [Achievement with metric]\n• [Achievement with metric]\n...\n\nSKILLS:\n[Category]: [skill1, skill2, ...]\n\nEDUCATION:\n[Degree], [Institution], [Year]\n...",
  "custom_instructions": "Emphasize the 40% latency reduction metric and cloud architecture experience"
}
```

**Save this as:** `candidate_input.json`

### Step 3: Generate Documents

Run the generation script:

```bash
python scripts/generate_cv.py \
  --input candidate_input.json \
  --output ./output \
  --provider openai \
  --model gpt-4o \
  --formats pdf,docx
```

**Parameters:**
- `--input`: Path to your JSON input file (required)
- `--output`: Output directory for generated files (default: `./output`)
- `--provider`: AI provider - `openai` or `gemini` (default: `openai`)
- `--model`: Specific model name:
  - OpenAI: `gpt-4o` (best quality), `gpt-4o-mini` (faster/cheaper)
  - Gemini: `gemini-1.5-flash` (default), `gemini-1.5-pro`
- `--formats`: Output formats - `pdf`, `docx`, or `pdf,docx` (default: `pdf,docx`)

**Alternative: Render-Only Mode**

If you've already generated the structured JSON (from a previous run or manual AI call), you can skip the AI generation and just render:

```bash
python scripts/generate_cv.py \
  --render-only \
  --structured-cv structured_cv.json \
  --output ./output \
  --formats pdf,docx
```

### Step 4: Verify Quality

The script automatically validates:
- ✓ All required fields present
- ✓ Professional summary is 3-5 sentences
- ✓ Work experience has quantified achievements
- ✓ No fabricated data
- ✓ ATS-safe formatting

**Manual verification checklist:**
1. Contact information accurate
2. No spelling errors in company/school names
3. Dates are consistent and accurate
4. Metrics match what user provided
5. Strong action verbs used (Architected, Optimized, Led, Implemented)
6. Cover letter mentions correct company and role
7. All sections properly formatted

### Step 5: Deliver to User

Present the generated files to the user:

```
✓ SUCCESS! I've generated your tailored resume and cover letter for the [Position] role at [Company].

Here are your files:
📄 Resume PDF: output/Sarah_Chen_Resume.pdf
📄 Resume DOCX: output/Sarah_Chen_Resume.docx
📝 Cover Letter PDF: output/Sarah_Chen_CoverLetter.pdf
📝 Cover Letter DOCX: output/Sarah_Chen_CoverLetter.docx
📋 Structured JSON: output/structured_cv.json

The documents are ATS-optimized with keywords from the job description and formatted professionally. The DOCX files are fully editable if you need to make any adjustments.

Would you like me to:
1. Regenerate with different emphasis?
2. Adjust any specific sections?
3. Create a version for a different job posting?
```

## Quality & Formatting Rules

### MUST Follow (Non-Negotiable):

**Content Rules:**
1. **No Fabrication:** Never invent experience, dates, companies, metrics, or qualifications not provided by the user
2. **Quantify Everything:** Every bullet point should include specific metrics (percentages, dollar amounts, user counts, time savings)
3. **Action Verbs:** Start every bullet with strong verbs: Architected, Optimized, Led, Implemented, Developed, Designed, Accelerated, Reduced, Increased, Scaled
4. **ATS Keywords:** Extract keywords from job description and naturally incorporate them
5. **Professional Tone:** Direct, confident, results-focused - avoid fluff and clichés

**Format Rules:**
1. **Font:** Times New Roman 11pt (body), 16pt (name)
2. **Margins:** 0.6 inches all sides
3. **Page Size:** US Letter (8.5" × 11")
4. **Length:** 1-2 pages maximum for resume
5. **Section Headings:** ALL-CAPS, bold, with bottom border line
6. **Contact Info:** Pipe-separated, centered below name
7. **Dates:** Consistent format - "Sept 2024" or "Sept 2024 – Present"
8. **Phone:** "+1 (555) 123-4567" format
9. **No Graphics:** No photos, logos, or fancy formatting (ATS systems reject these)

**Resume Section Order:**
1. Name (centered, bold, ALL-CAPS)
2. Contact information (centered, pipe-separated)
3. Professional Summary (3-5 sentences)
4. Professional Experience (reverse chronological)
5. Core Skills (grouped by category)
6. Technical & Industry Tools (comma-separated list)
7. Certifications
8. Education
9. Projects (optional)

**Cover Letter Structure:**
1. Same header as resume (name + contact)
2. Date line (current date or job application date)
3. Salutation ("Dear Hiring Manager," or specific name if known)
4. Body: 3-4 concise paragraphs:
   - **Paragraph 1:** Opening hook - why this specific role/company excites you
   - **Paragraph 2:** Core achievement showcase with specific metrics from resume
   - **Paragraph 3:** Technical skills/methods proof - tools and approaches used
   - **Paragraph 4:** Culture fit and clear call-to-action
5. Sign-off: "Warm regards," or "Best regards,"
6. Signature: Full name (and credentials like PhD if applicable)

### Anti-Patterns to AVOID:

**❌ NEVER:**
- Use clichés: "team player," "detail-oriented," "hard worker," "go-getter"
- Write vague statements: "improved system performance" (no metric)
- Use passive voice: "was responsible for managing..."
- Include personal pronouns in resume bullets: "I developed..."
- Fabricate or exaggerate numbers
- Include hobbies, references, or "Objective" statements
- Use fancy fonts, colors, tables, or graphics
- Write multi-page cover letters (1 page maximum)
- Send generic cover letters that don't mention company/role

**✓ INSTEAD:**
- Specific, metric-rich bullets: "Optimized PostgreSQL query performance, reducing P99 latency from 2.1s to 850ms (60% improvement)"
- Active voice: "Led cross-functional team of 6 engineers..."
- Start bullets with action verbs, omit pronouns
- Verify all numbers against user-provided data
- Focus on recent (last 10-15 years), relevant experience
- Professional, ATS-safe formatting only
- Concise, targeted cover letters (3-4 paragraphs)
- Personalize every document with company/role-specific details

## Error Handling

### Missing or Incomplete Information

**If candidate data is missing critical fields:**

```
I need more information to create a high-quality, ATS-optimized resume:

MISSING:
❌ Full job description (critical for keyword matching)
❌ Quantified achievements for [Company Name] role
❌ Education details (degree, institution, year)

Please provide:
1. The complete job posting text
2. For each job, include 3-5 achievements with specific numbers/metrics
   Example: "Increased revenue by 40%" or "Managed team of 12"
3. Your degree(s), school(s), and graduation year(s)

Would you like me to generate a draft now, or should we complete this information first?
(Note: Without the job description, I can't optimize for ATS systems)
```

**If job description is missing:**

```
⚠️ Important: I strongly recommend providing the full job description.

Without it:
- The resume won't be optimized for ATS keyword matching
- You're less likely to pass automated screening
- The cover letter can't reference company-specific requirements

Options:
1. Paste the job description now (RECOMMENDED)
2. Generate a general resume without job-specific optimization
3. I can render an existing resume into clean PDF/DOCX format

Which would you prefer?
```

### API or Technical Failures

**If no API keys are configured:**

```
❌ Error: No AI API key found in environment.

This skill requires at least one of:
- OPENAI_API_KEY (for GPT-4o, GPT-4o-mini)
- GEMINI_API_KEY (for Gemini 1.5 Flash/Pro)

To fix:
1. Get an API key from OpenAI (https://platform.openai.com/api-keys)
   OR Google AI Studio (https://aistudio.google.com/app/apikey)
2. Set environment variable:
   export OPENAI_API_KEY="sk-..."
3. Run the script again

The system will automatically use whichever key is available.
```

**If rate limit is hit:**

```
⚠️ API rate limit reached. Attempting automatic recovery...

[The script will automatically retry with exponential backoff]

If this persists:
- OpenAI: Check your usage quota at platform.openai.com
- Gemini: Free tier allows 20 requests/day, resets at midnight UTC
- Consider upgrading to paid tier for higher limits
- Or try switching providers with --provider gemini (or openai)
```

**If rendering fails (missing dependencies):**

```
❌ Error: WeasyPrint not installed

PDF rendering requires system dependencies. Install:

macOS:
  brew install python3 cairo pango gdk-pixbuf libffi

Ubuntu/Debian:
  sudo apt-get install python3-dev python3-pip python3-cffi libcairo2 libpango-1.0-0 libpangocairo-1.0-0 libgdk-pixbuf2.0-0 libffi-dev shared-mime-info

Then: pip install weasyprint

Alternatively, use DOCX-only output:
  python scripts/generate_cv.py --input candidate.json --formats docx
```

**If JSON validation fails:**

```
❌ Error: AI output failed schema validation

Details: [specific field error]

This usually means:
1. The AI returned an unexpected format
2. A required field is missing from your input

Fix:
- Check that all required fields are in candidate_input.json
- Try regenerating with --provider [other provider]
- Use --render-only with manually created structured_cv.json
```

### Smart Recovery Strategies

The script includes automatic recovery:
- **Provider Fallback:** If OpenAI fails → auto-tries Gemini (and vice versa)
- **Retry Logic:** Rate limit errors → exponential backoff (3 retries)
- **Partial Success:** If cover letter generation fails, still delivers resume
- **Validation:** Pre-validates input before calling AI (saves API costs)

## Advanced Usage

### Example 1: Entry-Level Software Engineer

**Input:**
```json
{
  "name": "Alex Martinez",
  "email": "alex.martinez@example.com",
  "phone": "+1 (555) 234-5678",
  "location": "Austin, TX",
  "target_position": "Junior Software Engineer",
  "target_company": "StartupCo",
  "job_description": "We're seeking a junior engineer with Python and React experience...",
  "background": "EDUCATION:\nB.S. Computer Science, University of Texas at Austin, 2024\nGPA: 3.8/4.0\n\nINTERNSHIP:\nTechStartup Inc., Remote\nSoftware Engineering Intern | June 2023 - Aug 2023\n• Built REST API using FastAPI, reducing response time from 1.2s to 400ms\n• Implemented user authentication with JWT, supporting 10k+ users\n• Wrote 85 unit tests achieving 92% code coverage\n\nPROJECTS:\n1. Recipe Sharing Platform\n   - Full-stack app with React + Node.js + MongoDB\n   - 500+ registered users, 2000+ recipes shared\n   - Deployed on AWS EC2 with nginx\n2. Machine Learning Image Classifier\n   - PyTorch CNN model, 94% accuracy on CIFAR-10\n   - Deployed as Flask API endpoint\n\nSKILLS:\nLanguages: Python, JavaScript, TypeScript, SQL\nFrameworks: React, FastAPI, Flask, Node.js\nTools: Git, Docker, AWS, MongoDB, PostgreSQL",
  "custom_instructions": "Emphasize projects since work experience is limited. Highlight the internship API performance improvement."
}
```

**Command:**
```bash
python scripts/generate_cv.py \
  --input alex_input.json \
  --provider openai \
  --model gpt-4o-mini \
  --formats pdf,docx
```

**Result:** 1-page resume emphasizing education, internship metrics, and strong projects. Cover letter positions Alex as a motivated new grad with hands-on experience.

### Example 2: Senior Executive (20+ Years Experience)

**Input:**
```json
{
  "name": "Dr. Patricia Johnson",
  "email": "pjohnson@example.com",
  "phone": "+1 (555) 345-6789",
  "location": "New York, NY",
  "target_position": "Chief Technology Officer",
  "target_company": "Fortune 500 FinTech",
  "job_description": "[Executive JD emphasizing P&L ownership, digital transformation, M&A integration...]",
  "background": "EXECUTIVE EXPERIENCE:\n\nGlobal Bank Corp, New York, NY\nSenior Vice President of Engineering | 2019 - Present\n• Led digital transformation initiative across 15 countries, $120M budget, 300+ engineers\n• Architected cloud migration strategy saving $18M annually in infrastructure costs\n• Drove acquisition integration of 3 fintech startups ($250M combined valuation)\n• Reduced time-to-market for new products from 18 months to 4 months (78% improvement)\n• Built API platform now processing 2.5B transactions/month with 99.99% uptime\n\n[Additional 2-3 previous VP/Director roles with similar metrics]\n\nEDUCATION:\nPhD in Computer Science, MIT, 2001\nMBA, Harvard Business School, 2008\n\nBOARD POSITIONS:\n• Board Member, TechFoundation Non-Profit\n• Advisory Board, Stanford CS Department",
  "custom_instructions": "Emphasize P&L ownership, M&A integration experience, and board-level strategic thinking. This is C-suite level."
}
```

**Command:**
```bash
python scripts/generate_cv.py \
  --input patricia_input.json \
  --provider openai \
  --model gpt-4o \
  --formats pdf,docx
```

**Result:** 2-page executive resume with strategic focus, emphasizing business outcomes. Cover letter addresses board-level concerns and demonstrates executive presence.

### Example 3: Career Transition (Marketing → Product Management)

**Input:**
```json
{
  "name": "Jordan Lee",
  "email": "jordan.lee@example.com",
  "phone": "+1 (555) 456-7890",
  "location": "Seattle, WA",
  "target_position": "Product Manager",
  "target_company": "B2B SaaS Startup",
  "job_description": "[PM job requiring data analysis, roadmap planning, stakeholder management...]",
  "background": "WORK EXPERIENCE:\n\nTech Marketing Inc., Seattle, WA\nSenior Marketing Manager | 2020 - Present\n• Led product launch strategy for 3 SaaS products generating $12M ARR\n• Analyzed customer data (SQL + Tableau) to identify feature gaps, influencing product roadmap\n• Managed cross-functional go-to-market team of 8 (eng, design, sales)\n• Increased product adoption by 65% through data-driven onboarding optimization\n• Conducted 100+ customer interviews to gather product feedback and prioritize features\n\nPrevious roles in marketing/growth...\n\nSKILLS:\nProduct Skills: SQL, Tableau, A/B Testing, User Research, Roadmap Planning\nTechnical: Python basics, Jira, Figma, Google Analytics\nBusiness: Stakeholder Management, Data Analysis, Go-to-Market Strategy",
  "custom_instructions": "Reframe marketing experience to emphasize product-relevant skills: data analysis, customer research, roadmap influence, cross-functional leadership. De-emphasize pure marketing tactics like SEO/ads."
}
```

**Command:**
```bash
python scripts/generate_cv.py \
  --input jordan_input.json \
  --provider gemini \
  --model gemini-1.5-flash \
  --formats pdf,docx
```

**Result:** Resume highlighting transferable product skills, quantified impact on product metrics. Cover letter addresses career transition narrative convincingly.

## Output Files

After successful generation, you'll find these files in the output directory:

```
output/
├── John_Smith_Resume.pdf          # ATS-optimized resume (PDF)
├── John_Smith_Resume.docx         # Editable resume (DOCX)
├── John_Smith_CoverLetter.pdf     # Cover letter (PDF)
├── John_Smith_CoverLetter.docx    # Editable cover letter (DOCX)
└── structured_cv.json             # Raw structured data (for re-rendering)
```

**File naming:** Files use candidate's first+last name (spaces replaced with underscores).

**structured_cv.json format:**
```json
{
  "personal_info": { "full_name": "...", "email": "...", ... },
  "professional_summary": "...",
  "work_experience": [...],
  "skills": {...},
  "technical_tools": "...",
  "education": [...],
  "projects": [...],
  "certifications": [...],
  "cover_letter": {
    "date": "...",
    "salutation": "...",
    "body_paragraphs": [...],
    "sign_off": "...",
    "signatory_name": "..."
  }
}
```

This JSON can be used for:
- Re-rendering with different formats
- Manual edits before rendering
- Integration with other tools
- Version control / tracking changes

## Model Recommendations

**OpenAI:**
- **gpt-4o** (Recommended)
  - Best quality and accuracy
  - Fast response times
  - Excellent at following complex instructions
  - Cost: ~$0.02-0.05 per CV generation
- **gpt-4o-mini** (Budget Option)
  - 60% cheaper than gpt-4o
  - Still produces high-quality output
  - Faster response times
  - Cost: ~$0.01-0.02 per CV generation

**Google Gemini:**
- **gemini-1.5-flash** (Default)
  - Very fast and cost-effective
  - Free tier: 20 requests/day
  - Good quality for most use cases
  - Cost: ~$0.01 per CV generation (paid tier)
- **gemini-1.5-pro** (High Quality)
  - Better for complex executive resumes
  - More nuanced language
  - Cost: ~$0.03 per CV generation

**Recommendation by Use Case:**
- Entry-level / Simple: `gpt-4o-mini` or `gemini-1.5-flash`
- Mid-level / Standard: `gpt-4o` or `gemini-1.5-flash`
- Senior / Executive: `gpt-4o` or `gemini-1.5-pro`
- Career Transition: `gpt-4o` (best at reframing experience)

## Troubleshooting

### Common Issues

**Issue: "No module named 'weasyprint'"**
```bash
# Install system dependencies first (see Prerequisites section)
# Then:
pip install weasyprint
```

**Issue: "No API key found"**
```bash
# Set environment variable
export OPENAI_API_KEY="sk-..."
# Verify it's set
echo $OPENAI_API_KEY
```

**Issue: "Rate limit exceeded"**
- OpenAI: Check usage at platform.openai.com/account/limits
- Gemini: Free tier = 20 requests/day, resets midnight UTC
- Solution: Wait or upgrade to paid tier

**Issue: Generated resume looks different from examples**
- Ensure Times New Roman font is installed on your system
- Try opening DOCX in Microsoft Word (not Google Docs)
- PDF rendering is most consistent across platforms

**Issue: ATS systems still rejecting resume**
- Verify no images/graphics in document
- Check that job description was included in input
- Ensure contact info is in standard format
- Use PDF format for submission (more reliable than DOCX)

### Getting Help

**Check logs:** The script outputs detailed progress and error messages.

**Validate input:** Before running, check your JSON is valid:
```bash
python -m json.tool candidate_input.json
```

**Test with minimal input:**
```json
{
  "name": "Test User",
  "email": "test@example.com",
  "phone": "+1 (555) 000-0000",
  "location": "City, State",
  "target_position": "Software Engineer",
  "job_description": "Sample job description here",
  "background": "WORK EXPERIENCE:\nCompany, Location\nEngineer | 2020 - Present\n• Achievement 1\n• Achievement 2"
}
```

## Technical Notes

**Architecture:**
- Standalone Python script (no server/database required)
- Embeds HTML templates for portability
- Uses httpx for HTTP calls (supports both OpenAI and Gemini)
- Pydantic for robust JSON validation
- WeasyPrint for PDF rendering (uses Cairo/Pango)
- python-docx for native DOCX generation

**Performance:**
- AI generation: 5-30 seconds (depending on model/provider)
- PDF rendering: 1-2 seconds
- DOCX rendering: <1 second
- Total end-to-end: typically 10-35 seconds

**Limitations:**
- English language only (templates are English)
- US Letter page size (can be adapted for A4)
- Requires internet connection for AI API calls
- WeasyPrint requires system fonts (Times New Roman)

**Security:**
- API keys read from environment (never hardcoded)
- No data stored remotely (all local processing)
- No telemetry or analytics
- Generated files stay on your machine

## License & Credits

Built with:
- OpenAI GPT for content generation
- Google Gemini for content generation  
- WeasyPrint for PDF rendering
- python-docx for DOCX creation
- Jinja2 for templating
- Pydantic for validation

Professional resume formatting based on ATS optimization best practices and recruiter feedback from Fortune 500 hiring processes.
