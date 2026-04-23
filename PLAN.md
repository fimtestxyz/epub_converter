This **PLAN.md** is restructured into a checklist format, optimized for a coding agent to track progress and maintain context across a full-stack build.

---

# ✅ EPUB-to-MD Conversion System: Implementation Checklist

## 🟦 Phase 1: Core Conversion Engine (Python)
- [ ] **Environment Setup**: Initialize Python project with `poetry` or `pip` (EbookLib, BeautifulSoup4, markdownify).
- [ ] **Metadata Extractor**: Logic to pull `dc:title`, `dc:creator`, and `language` from EPUB OPF files.
- [ ] **Spine Parser**: Ensure chapters are processed in the correct linear order defined by the book's spine.
- [ ] **HTML Sanitizer**: Remove `<style>`, `<script>`, and inline CSS while preserving semantic tags (`<b>`, `<i>`, `<a>`).
- [ ] **Markdown Generator**:
    - [ ] Implement ATX-style headers (`#`, `##`).
    - [ ] Generate YAML Frontmatter block for **PageIndex** compatibility.
    - [ ] Handle relative image pathing.
- [ ] **Unit Tests**: Create a test suite using a sample public domain EPUB.

## 🟩 Phase 2: Backend API & Orchestration (FastAPI)
- [ ] **API Scaffolding**: Setup FastAPI with Pydantic schemas for request/response validation.
- [ ] **Asynchronous Tasking**: 
    - [ ] Integrate **Celery** with **Redis** as the message broker.
    - [ ] Create a `background_convert` task to prevent request timeouts on large books.
- [ ] **File Management**: 
    - [ ] Implement secure file upload (check magic bytes/MIME).
    - [ ] Set up temporary storage logic (Local `tmp/` for dev, S3-compatible for prod).
- [ ] **Status Endpoints**: Create a polling endpoint to track conversion % and return the final file URL.

## 🟨 Phase 3: Scalable Frontend (Next.js + shadcn/ui)
- [ ] **Project Init**: Next.js 14 (App Router) + Tailwind CSS + Lucide Icons.
- [ ] **UI Components**:
    - [ ] **UploadZone**: Drag-and-drop area using `react-dropzone`.
    - [ ] **ConversionDashboard**: A list view showing active/past conversion jobs with status badges.
    - [ ] **PreviewPane**: Integration of `react-markdown` to view the MD output before downloading.
- [ ] **State Management**: Use `TanStack Query` (React Query) for polling the backend status endpoint.
- [ ] **Error Handling**: Toast notifications for failed uploads or malformed EPUBs.

## 🏗️ Phase 4: Production Hardening & DevOps
- [ ] **Dockerization**: 
    - [ ] `Dockerfile.api`: Python environment with system-level dependencies (e.g., `libmagic`).
    - [ ] `Dockerfile.web`: Optimized multi-stage build for Next.js.
    - [ ] `docker-compose.yml`: Orchestrate Web, API, Redis, and Worker containers.
- [ ] **Security Checklist**:
    - [ ] Filename sanitization to prevent path traversal.
    - [ ] Rate limiting on the `/convert` endpoint.
    - [ ] Auto-cleanup cron job for expired MD files.
- [ ] **PageIndex Optimization**: Ensure final output uses standard UTF-8 encoding and lacks non-printable control characters.

---

**Agent Directive:** > "Start with **Phase 1**. Implement the `EpubConverter` class. It should take a file path as input and return a string containing the YAML frontmatter followed by the cleaned Markdown content. Do not proceed to the API layer until the conversion logic handles nested chapters correctly."
