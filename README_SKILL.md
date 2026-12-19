# AI CV Generator - Standalone Skill

**A production-ready AI-powered CV/resume and cover letter generator that runs entirely locally.**

Generate tailored, ATS-optimized resumes and cover letters from candidate data using OpenAI GPT or Google Gemini with professional PDF and DOCX output.

## 🚀 Quick Start

### 1. Install Dependencies

```bash
pip install -r requirements-skill.txt
```

### 2. Set API Key

```bash
# OpenAI (recommended)
export OPENAI_API_KEY="sk-..."

# OR Google Gemini
export GEMINI_API_KEY="..."
```

### 3. Run Example

```bash
python scripts/generate_cv.py \
  --input example_input.json \
  --output ./output \
  --provider openai \
  --model gpt-4o
```

**Output:**
```
✓ Created: output/Sarah_Chen_Resume.pdf
✓ Created: output/Sarah_Chen_Resume.docx
✓ Created: output/Sarah_Chen_CoverLetter.pdf
✓ Created: output/Sarah_Chen_CoverLetter.docx
✓ Created: output/structured_cv.json
```

## 📋 What You Get

- **Resume PDF** - ATS-optimized, professional LaTeX-style formatting
- **Resume DOCX** - Fully editable Microsoft Word format
- **Cover Letter PDF** - Tailored to the target company and role
- **Cover Letter DOCX** - Editable cover letter
- **Structured JSON** - Raw data for further customization

## ✨ Features

- ✅ **100% Local** - No database, web server, or cloud storage required
- ✅ **ATS-Optimized** - Keyword matching from job descriptions
- ✅ **Professional Formatting** - Times New Roman, single-column, clean layout
- ✅ **Quantified Achievements** - Automatically emphasizes metrics and results
- ✅ **Dual AI Support** - Works with OpenAI or Google Gemini
- ✅ **Smart Fallback** - Auto-switches providers if one fails
- ✅ **Multi-Format** - Generates PDF and DOCX simultaneously

## 📖 Usage

### Basic Generation

Create an input JSON file (see `example_input.json`):

```json
{
  "name": "Your Name",
  "email": "your.email@example.com",
  "phone": "+1 (555) 123-4567",
  "location": "City, State",
  "target_position": "Target Job Title",
  "target_company": "Company Name",
  "job_description": "[Full job description text]",
  "background": "[Your work experience, skills, education...]",
  "custom_instructions": "Emphasize specific metrics or achievements"
}
```

Then run:

```bash
python scripts/generate_cv.py --input your_input.json
```

### Advanced Options

```bash
# Use Gemini instead of OpenAI
python scripts/generate_cv.py \
  --input candidate.json \
  --provider gemini \
  --model gemini-1.5-flash

# Generate only PDF (skip DOCX)
python scripts/generate_cv.py \
  --input candidate.json \
  --formats pdf

# Render-only mode (skip AI, use existing JSON)
python scripts/generate_cv.py \
  --render-only \
  --structured-cv structured_cv.json \
  --output ./new_output
```

## 🎯 For AI Assistants (Claude, Cursor, etc.)

This skill is designed to be invoked by AI coding assistants. The full workflow is documented in `SKILL.md`:

1. **Collect** candidate information from user
2. **Structure** data into JSON format
3. **Generate** documents with the script
4. **Verify** quality automatically
5. **Deliver** PDF and DOCX files to user

See `SKILL.md` for complete AI assistant integration instructions.

## 📦 Package Contents

```
.
├── SKILL.md                    # Complete skill documentation
├── README_SKILL.md            # This file
├── requirements-skill.txt      # Minimal dependencies
├── scripts/
│   └── generate_cv.py         # Standalone generation script
├── example_input.json         # Example candidate data
└── output/                    # Generated files (created on first run)
```

## 🛠️ System Requirements

- **Python:** 3.8 or higher
- **OS:** Linux, macOS, or Windows
- **RAM:** 2GB minimum
- **Dependencies:** See `requirements-skill.txt`

### macOS Setup

```bash
# Install system dependencies for WeasyPrint
brew install python3 cairo pango gdk-pixbuf libffi

# Install Python packages
pip install -r requirements-skill.txt
```

### Ubuntu/Debian Setup

```bash
# Install system dependencies
sudo apt-get install python3-dev python3-pip python3-cffi \
  libcairo2 libpango-1.0-0 libpangocairo-1.0-0 \
  libgdk-pixbuf2.0-0 libffi-dev shared-mime-info

# Install Python packages
pip install -r requirements-skill.txt
```

### Windows Setup

```bash
# Install Python packages (WeasyPrint requires GTK)
pip install -r requirements-skill.txt

# Note: If PDF rendering fails, use DOCX-only:
python scripts/generate_cv.py --input candidate.json --formats docx
```

## 💰 API Costs

**OpenAI:**
- gpt-4o: ~$0.02-0.05 per CV
- gpt-4o-mini: ~$0.01-0.02 per CV (recommended)

**Google Gemini:**
- gemini-1.5-flash: **FREE** (20 requests/day)
- gemini-1.5-pro: ~$0.03 per CV

## 🔒 Security & Privacy

- ✅ All processing happens **locally**
- ✅ No data stored remotely
- ✅ API keys read from environment only
- ✅ No telemetry or analytics
- ✅ Generated files stay on your machine

## 📝 Quality Standards

Every generated resume follows strict rules:

- ✅ No fabricated information
- ✅ Quantified achievements with metrics
- ✅ Strong action verbs (Architected, Optimized, Led)
- ✅ ATS-safe formatting (no graphics or fancy fonts)
- ✅ Professional tone, tailored to target role
- ✅ 1-2 pages maximum

See `SKILL.md` for complete quality and formatting rules.

## 🐛 Troubleshooting

**"No API key found"**
```bash
export OPENAI_API_KEY="sk-..."
```

**"Rate limit exceeded"**
- OpenAI: Check limits at platform.openai.com
- Gemini: Free tier = 20/day, wait or upgrade

**"WeasyPrint installation failed"**
- Install system dependencies (see System Requirements above)
- Or use DOCX-only: `--formats docx`

**"Generated resume looks wrong"**
- Ensure Times New Roman font is installed
- Use PDF for most consistent formatting
- Open DOCX in Microsoft Word (not Google Docs)

## 📄 License

This skill is provided as-is for use with AI assistants and standalone execution.

## 🙏 Credits

Built with:
- OpenAI GPT / Google Gemini - Content generation
- WeasyPrint - PDF rendering
- python-docx - DOCX creation
- Jinja2 - Templating
- Pydantic - Validation

---

**Ready to generate your first resume?**

```bash
python scripts/generate_cv.py --input example_input.json
```

For complete documentation, see `SKILL.md`.
