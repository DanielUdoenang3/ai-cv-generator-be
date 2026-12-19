# AI CV Generator

**Professional, ATS-optimized CV/resume and cover letter generator powered by AI**

Generate tailored resumes and cover letters using OpenAI GPT or Google Gemini with professional PDF and DOCX output.

---

## 🎯 Two Ways to Use This Project

This repository contains **two distinct products**:

### 1. 🌐 **Full-Stack Web Application** (FastAPI Backend)
Complete SaaS platform with admin dashboard, client portal, real-time chat, and document management.

### 2. 🤖 **Standalone AI Skill** (Marketplace-Ready)
Lightweight script that runs in AI assistants (Claude, Cursor) with zero infrastructure.

Choose the one that fits your needs!

---

## 🤖 Option 1: Standalone AI Skill (Recommended for Individual Use)

**Perfect for:** Job seekers, freelancers, AI assistant users

### Quick Start (3 Commands)

```bash
# 1. Install dependencies
pip install -r requirements-skill.txt

# 2. Set API key
export OPENAI_API_KEY="sk-..."

# 3. Generate CV
python scripts/generate_cv.py --input example_input.json --output ./output
```

### What You Get
- ✅ **Resume PDF** - ATS-optimized, professional formatting
- ✅ **Resume DOCX** - Fully editable
- ✅ **Cover Letter PDF** - Tailored to target company
- ✅ **Cover Letter DOCX** - Editable
- ✅ **10-30 seconds** generation time
- ✅ **100% Local** - No server required

### Documentation
- **[SKILL.md](SKILL.md)** - Complete guide for AI assistant integration
- **[README_SKILL.md](README_SKILL.md)** - Quick start and troubleshooting
- **[example_input.json](example_input.json)** - Working example

### Requirements
- Python 3.8+
- OpenAI API key OR Google Gemini API key
- 6 dependencies (see `requirements-skill.txt`)

---

## 🌐 Option 2: Full-Stack Web Application

**Perfect for:** SaaS platforms, recruiting firms, career coaching businesses

### Features

**For Admins:**
- 📊 Dashboard with submission analytics
- 👥 Multi-admin role management (Admin, Sub-Admin)
- 🤖 AI-powered CV generation with multiple prompt templates
- 💬 Real-time chat with clients via WebSocket
- 📄 PDF and DOCX document rendering
- ☁️ Cloudinary integration for document storage
- 📧 Email notifications via Resend
- 🔐 JWT authentication with refresh tokens
- 🎯 Smart prompt selection based on job role
- 💰 Cost tracking per AI generation
- 📈 Usage analytics and audit logs

**For Clients:**
- 📝 Multi-step intake form for background submission
- 💬 Real-time chat with assigned admin
- 📥 Document download portal with access tokens
- 📱 Mobile-responsive interface
- 🔒 Secure submission access

### Tech Stack

**Backend:**
- FastAPI (Python 3.11+)
- SQLAlchemy ORM with PostgreSQL
- Alembic for migrations
- Redis for WebSocket pub/sub
- Pydantic for validation
- WeasyPrint for PDF rendering
- python-docx for DOCX generation

**AI Integration:**
- OpenAI GPT-4o, GPT-4o-mini
- Google Gemini 1.5 Flash/Pro
- Automatic provider fallback
- Rate limit handling with exponential backoff

**Infrastructure:**
- Docker support
- WebSocket (single or multi-worker)
- Cloudinary for file storage
- Resend for transactional emails

### Installation (Web App)

#### Prerequisites
```bash
# Install system dependencies (Ubuntu/Debian)
sudo apt-get install python3-dev python3-pip libcairo2 libpango-1.0-0 \
  libpangocairo-1.0-0 libgdk-pixbuf2.0-0 libffi-dev postgresql redis-server

# macOS
brew install python3 cairo pango gdk-pixbuf libffi postgresql redis
```

#### Setup

1. **Clone and Install**
   ```bash
   cd backend
   python3 -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   ```

2. **Configure Environment**
   ```bash
   cp .env.example .env
   # Edit .env with your credentials
   ```

3. **Database Setup**
   ```bash
   # Create database
   createdb ai_cv_generator
   
   # Run migrations
   alembic upgrade head
   ```

4. **Start Services**
   ```bash
   # Start Redis (for WebSocket)
   redis-server
   
   # Start development server
   make dev
   # or
   uvicorn app.main:app --reload
   ```

5. **Access Application**
   - API: http://localhost:8000
   - Docs: http://localhost:8000/docs
   - Admin Dashboard: Connect your frontend to the API

### Environment Variables (Web App)

```bash
# Database
DB_HOST=localhost
DB_PORT=5432
DB_USER=postgres
DB_PASSWORD=your_password
DB_NAME=ai_cv_generator

# AI Providers (at least one required)
OPENAI_API_KEY=sk-...
OPENAI_MODEL=gpt-4o
GEMINI_API_KEY=...
GEMINI_MODEL=gemini-1.5-flash

# Security
SECRET_KEY=your-secret-key-change-in-production
JWT_ALGORITHM=HS256
ACCESS_TOKEN_EXPIRES_IN=86400

# Redis (for WebSocket)
REDIS_HOST=localhost
REDIS_PORT=6379
WS_BACKEND=redis  # or "memory" for single-worker

# Cloudinary (for document storage)
CLOUDINARY_CLOUD_NAME=...
CLOUDINARY_API_KEY=...
CLOUDINARY_API_SECRET=...

# Email (Resend)
RESEND_API_KEY=...
RESEND_EMAIL=noreply@yourdomain.com

# Frontend URL
DASHBOARD=http://localhost:3000
```

### API Endpoints (Web App)

#### Admin Authentication
- `POST /api/admin/auth/register` - Register new admin
- `POST /api/admin/auth/login` - Admin login
- `POST /api/admin/auth/refresh` - Refresh access token
- `POST /api/admin/auth/forgot-password` - Request password reset
- `POST /api/admin/auth/reset-password` - Reset password

#### Submissions
- `GET /api/admin/submissions` - List all submissions
- `GET /api/admin/submissions/{id}` - Get submission details
- `PATCH /api/admin/submissions/{id}/assign` - Assign to sub-admin
- `PATCH /api/admin/submissions/{id}/status` - Update status

#### AI Generation
- `POST /api/admin/submissions/{id}/tailor` - Generate CV + cover letter
- `POST /api/admin/submissions/{id}/generate-cv` - Generate CV only (legacy)
- `GET /api/admin/submissions/{id}/generations` - View generation history
- `GET /api/admin/ai/models` - List available AI models

#### Documents
- `POST /api/admin/submissions/{id}/render` - Render documents (PDF/DOCX)
- `GET /api/admin/submissions/{id}/documents` - List documents
- `GET /api/admin/submissions/{id}/documents/{doc_id}/download` - Download

#### Prompts (Template Management)
- `GET /api/admin/prompts` - List prompt templates
- `POST /api/admin/prompts` - Create prompt
- `PUT /api/admin/prompts/{id}` - Update prompt
- `DELETE /api/admin/prompts/{id}` - Delete prompt

#### Real-Time Chat
- `WebSocket /api/admin/ws/{submission_id}` - Admin chat connection
- `WebSocket /api/client/ws/{submission_id}` - Client chat connection

#### Client Portal
- `POST /api/client/submissions` - Submit new application
- `GET /api/client/submissions/{id}/documents` - View documents
- `GET /api/client/submissions/{id}/documents/{doc_id}/download` - Download

### Database Migrations

```bash
# Create new migration
alembic revision --autogenerate -m "description"

# Apply migrations
alembic upgrade head

# Rollback
alembic downgrade -1
```

### Testing (Web App)

```bash
# Run tests
pytest tests/ -v

# With coverage
pytest tests/ --cov=app --cov-report=html
```

### Docker Deployment

```bash
# Build image
docker build -t ai-cv-generator .

# Run container
docker run -d \
  --name ai-cv-generator \
  -p 8000:8000 \
  --env-file .env \
  ai-cv-generator

# With docker-compose (recommended)
docker-compose up -d
```

### Production Deployment

```bash
# Using gunicorn with uvicorn workers
gunicorn app.main:app \
  --workers 4 \
  --worker-class uvicorn.workers.UvicornWorker \
  --bind 0.0.0.0:8000 \
  --timeout 120

# Or use the production Makefile command
make prod
```

---

## 📚 Documentation

### For Standalone Skill
- **[SKILL.md](SKILL.md)** - Complete AI assistant integration guide
- **[README_SKILL.md](README_SKILL.md)** - Quick start and troubleshooting
- **[PACKAGING.md](PACKAGING.md)** - Marketplace packaging instructions

### For Web Application
- **[API Documentation](http://localhost:8000/docs)** - Interactive API docs (Swagger)
- **[Database Schema](alembic/versions/)** - Migration files
- **[Environment Variables](#environment-variables-web-app)** - Configuration reference

---

## 🎨 Architecture

### Standalone Skill
```
User Input (JSON)
    ↓
AI Provider (OpenAI/Gemini)
    ↓
Structured CV JSON
    ↓
Rendering (WeasyPrint/python-docx)
    ↓
Local Files (PDF + DOCX)
```

### Web Application
```
Frontend (React/Vue)
    ↓
FastAPI Backend
    ↓
PostgreSQL (submissions, users, documents)
    ↓
AI Service (OpenAI/Gemini)
    ↓
Document Renderer (PDF/DOCX)
    ↓
Cloudinary (storage)
    ↓
Client Download
```

---

## 💰 Cost Breakdown

### Standalone Skill
- **OpenAI gpt-4o:** ~$0.02-0.05 per CV
- **OpenAI gpt-4o-mini:** ~$0.01-0.02 per CV (recommended)
- **Gemini 1.5 Flash:** FREE (20/day) or ~$0.01 per CV (paid)

### Web Application (Additional Costs)
- **PostgreSQL:** Free (self-hosted) or $5-50/month (managed)
- **Redis:** Free (self-hosted) or $5-20/month (managed)
- **Cloudinary:** Free tier (25GB) or $89+/month (Pro)
- **Server:** $5-50/month (VPS) or $20-100/month (cloud)

---

## 🔒 Security

### Standalone Skill
- ✅ API keys read from environment only
- ✅ No data stored remotely
- ✅ All processing local

### Web Application
- ✅ JWT authentication with refresh tokens
- ✅ Password hashing with bcrypt
- ✅ SQL injection protection via SQLAlchemy ORM
- ✅ CORS configuration
- ✅ Rate limiting (recommended in production)
- ✅ Secure file upload validation
- ✅ Environment variable protection

---

## 🤝 Contributing

Contributions are welcome! Please follow these guidelines:

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/amazing-feature`)
3. Commit your changes (`git commit -m 'Add amazing feature'`)
4. Push to the branch (`git push origin feature/amazing-feature`)
5. Open a Pull Request

### Development Setup

```bash
# Install development dependencies
pip install -r requirements-dev.txt  # if you have one

# Run pre-commit hooks
pre-commit install

# Format code
black app/
isort app/

# Lint
flake8 app/
pylint app/
```

---

## 🐛 Troubleshooting

### Common Issues

**"No module named 'weasyprint'"**
```bash
# Install system dependencies first
# Ubuntu: sudo apt-get install libcairo2 libpango-1.0-0
# macOS: brew install cairo pango
pip install weasyprint
```

**"Connection refused to PostgreSQL"**
```bash
# Check PostgreSQL is running
sudo systemctl status postgresql  # Linux
brew services list  # macOS

# Check connection settings in .env
```

**"Redis connection failed"**
```bash
# Start Redis
redis-server
# or
sudo systemctl start redis  # Linux
brew services start redis  # macOS

# For single-worker development, set WS_BACKEND=memory in .env
```

**"OpenAI API Error 429 (Rate Limit)"**
```bash
# Check usage at platform.openai.com/account/limits
# Try Gemini as fallback: set GEMINI_API_KEY in .env
# The system will auto-fallback if one provider fails
```

**"PDF rendering fails on Windows"**
```bash
# WeasyPrint has limited Windows support
# Use DOCX-only: python scripts/generate_cv.py --formats docx
# Or use WSL2 for full functionality
```

---

## 📄 License

[Specify your license here - MIT, Apache 2.0, etc.]

---

## 🙏 Credits

Built with:
- **FastAPI** - Modern Python web framework
- **SQLAlchemy** - SQL toolkit and ORM
- **WeasyPrint** - PDF rendering
- **python-docx** - DOCX generation
- **OpenAI GPT** - AI content generation
- **Google Gemini** - AI content generation
- **Jinja2** - Templating engine

Resume formatting based on ATS optimization best practices and recruiter feedback from Fortune 500 hiring processes.

---

## 📞 Support

- **Issues:** [GitHub Issues](https://github.com/yourusername/ai-cv-generator/issues)
- **Email:** your.email@example.com
- **Documentation:** See [SKILL.md](SKILL.md) for detailed guides

---

## 🗺️ Roadmap

### Standalone Skill
- [ ] Additional AI providers (Anthropic Claude, Cohere)
- [ ] Multiple resume templates
- [ ] LinkedIn profile import
- [ ] Multi-language support

### Web Application
- [ ] GraphQL API
- [ ] Advanced analytics dashboard
- [ ] Bulk CV generation
- [ ] Template marketplace
- [ ] White-label solution
- [ ] Mobile apps (iOS/Android)

---

## ⭐ Star History

If you find this project useful, please consider giving it a star!

---

**Made with ❤️ by [Your Name]**
