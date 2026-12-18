"""
JobPilot - Your AI Career Assistant
Streamlit + Groq API

Run:  streamlit run app.py
"""

import io
import json
import os
import re

import streamlit as st
from Groq import Groq

# ----------------------------------------------------------------------------
# Page config & styling
# ----------------------------------------------------------------------------
st.set_page_config(
    page_title="JobPilot - AI Career Assistant",
    page_icon="🧭",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
    <style>
    .block-container {padding-top: 2rem; max-width: 1200px;}
    .jp-hero {
        background: linear-gradient(135deg, #4f46e5 0%, #7c3aed 100%);
        color: white; padding: 1.6rem 2rem; border-radius: 16px; margin-bottom: 1.2rem;
    }
    .jp-hero h1 {margin: 0; font-size: 2rem; color: white;}
    .jp-hero p {margin: .3rem 0 0 0; opacity: .92;}
    .jp-chip {
        display: inline-block; padding: 4px 12px; margin: 3px 4px 3px 0;
        border-radius: 999px; font-size: .85rem; font-weight: 500;
    }
    .jp-ok {background: #dcfce7; color: #166534;}
    .jp-miss {background: #fee2e2; color: #991b1b;}
    .jp-neutral {background: #e0e7ff; color: #3730a3;}
    div.stButton > button:first-child {border-radius: 10px; font-weight: 600;}
    </style>
    """,
    unsafe_allow_html=True,
)

MODELS = {
    "Llama 3.3 70B (best quality)": "llama-3.3-70b-versatile",
    "Llama 3.1 8B (fastest)": "llama-3.1-8b-instant",
}

PROFILE_FIELDS = [
    "full_name", "email", "phone", "location", "links", "target_role",
    "summary", "education", "skills", "experience", "projects",
    "certifications", "languages", "career_goals",
]

# ----------------------------------------------------------------------------
# Session state
# ----------------------------------------------------------------------------
for field in PROFILE_FIELDS:
    st.session_state.setdefault(field, "")
st.session_state.setdefault("outputs", {})


# ----------------------------------------------------------------------------
# Groq helpers
# ----------------------------------------------------------------------------
def get_api_key() -> str:
    key = st.session_state.get("api_key_input", "").strip()
    if key:
        return key
    try:
        if "GROQ_API_KEY" in st.secrets:
            return st.secrets["GROQ_API_KEY"]
    except Exception:
        pass
    return os.getenv("GROQ_API_KEY", "")


def ask_ai(system: str, prompt: str, temperature: float = 0.6,
           json_mode: bool = False, max_tokens: int = 3500) -> str:
    api_key = get_api_key()
    if not api_key:
        st.error("Add your Groq API key in the sidebar (or set GROQ_API_KEY).")
        st.stop()

    client = Groq(api_key=api_key)
    kwargs = dict(
        model=MODELS[st.session_state.get("model_label", list(MODELS)[0])],
        messages=[
            {"role": "system", "content": system},
            {"role": "user", "content": prompt},
        ],
        temperature=temperature,
        max_tokens=max_tokens,
    )
    if json_mode:
        kwargs["response_format"] = {"type": "json_object"}

    try:
        resp = client.chat.completions.create(**kwargs)
        return resp.choices[0].message.content.strip()
    except Exception as exc:  # network, auth, rate limit...
        st.error(f"Groq API error: {exc}")
        st.stop()


def profile_text() -> str:
    s = st.session_state
    parts = [
        ("Full name", s.full_name), ("Email", s.email), ("Phone", s.phone),
        ("Location", s.location), ("Links", s.links),
        ("Target role", s.target_role), ("Professional summary", s.summary),
        ("Education", s.education), ("Skills", s.skills),
        ("Work experience", s.experience), ("Projects", s.projects),
        ("Certifications", s.certifications), ("Languages", s.languages),
        ("Career goals", s.career_goals),
    ]
    return "\n".join(f"{k}: {v}" for k, v in parts if str(v).strip())


def require_profile() -> bool:
    s = st.session_state
    if not (s.full_name.strip() and s.skills.strip()):
        st.warning("Fill in at least your name and skills in the **Profile** tab first.")
        return False
    return True


# ----------------------------------------------------------------------------
# Export helpers
# ----------------------------------------------------------------------------
def to_docx(text: str) -> bytes:
    """Very small Markdown -> DOCX converter (headings, bullets, bold)."""
    from docx import Document

    doc = Document()

    def add_runs(paragraph, line):
        for i, chunk in enumerate(re.split(r"\*\*(.+?)\*\*", line)):
            run = paragraph.add_run(chunk)
            run.bold = i % 2 == 1

    for raw in text.splitlines():
        line = raw.rstrip()
        if not line.strip():
            continue
        if line.startswith("### "):
            doc.add_heading(line[4:], level=3)
        elif line.startswith("## "):
            doc.add_heading(line[3:], level=2)
        elif line.startswith("# "):
            doc.add_heading(line[2:], level=1)
        elif re.match(r"^\s*[-*•]\s+", line):
            add_runs(doc.add_paragraph(style="List Bullet"),
                     re.sub(r"^\s*[-*•]\s+", "", line))
        else:
            add_runs(doc.add_paragraph(), line)

    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def download_buttons(text: str, basename: str):
    c1, c2, _ = st.columns([1, 1, 3])
    c1.download_button("⬇️ Markdown", text, file_name=f"{basename}.md",
                       mime="text/markdown", use_container_width=True)
    try:
        c2.download_button(
            "⬇️ Word (.docx)", to_docx(text), file_name=f"{basename}.docx",
            mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            use_container_width=True,
        )
    except ImportError:
        c2.caption("Install python-docx for Word export.")


def parse_json(text: str) -> dict:
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", text, re.S)
        return json.loads(match.group(0)) if match else {}


# ----------------------------------------------------------------------------
# Sidebar
# ----------------------------------------------------------------------------
with st.sidebar:
    st.markdown("## 🧭 JobPilot")
    st.caption("Your AI career assistant")
    st.text_input("Groq API key", type="password", key="api_key_input",
                  help="Get a free key at console.groq.com. Never commit it to GitHub.")
    st.selectbox("Model", list(MODELS), key="model_label")
    st.divider()

    st.markdown("**Save / load profile**")
    profile_json = json.dumps({f: st.session_state[f] for f in PROFILE_FIELDS}, indent=2)
    st.download_button("💾 Export profile (JSON)", profile_json,
                       file_name="jobpilot_profile.json", mime="application/json",
                       use_container_width=True)
    uploaded = st.file_uploader("Import profile", type=["json"])
    if uploaded is not None and st.button("Load imported profile", use_container_width=True):
        try:
            data = json.load(uploaded)
            for f in PROFILE_FIELDS:
                st.session_state[f] = data.get(f, "")
            st.success("Profile loaded.")
            st.rerun()
        except Exception:
            st.error("Invalid profile file.")
    st.divider()
    st.caption("Your data stays in this session and is sent only to Groq to generate results.")

# ----------------------------------------------------------------------------
# Header
# ----------------------------------------------------------------------------
st.markdown(
    """
    <div class="jp-hero">
      <h1>🧭 JobPilot</h1>
      <p>Build ATS-friendly CVs, tailored cover letters, interview prep and career guidance in minutes.</p>
    </div>
    """,
    unsafe_allow_html=True,
)

tab_profile, tab_cv, tab_cover, tab_interview, tab_analyzer, tab_guidance = st.tabs(
    ["👤 Profile", "📄 CV Generator", "✉️ Cover Letter",
     "🎤 Interview Prep", "🔍 Job Analyzer", "🧠 Career Guidance"]
)

# ----------------------------------------------------------------------------
# Profile
# ----------------------------------------------------------------------------
with tab_profile:
    st.subheader("Your profile")
    st.caption("The more detail you give, the better every tool below becomes.")

    c1, c2 = st.columns(2)
    c1.text_input("Full name *", key="full_name")
    c2.text_input("Target job title", key="target_role", placeholder="e.g. Data Analyst")
    c1.text_input("Email", key="email")
    c2.text_input("Phone", key="phone")
    c1.text_input("Location", key="location", placeholder="City, Country")
    c2.text_input("Links", key="links", placeholder="LinkedIn, GitHub, portfolio")

    st.text_area("Professional summary", key="summary", height=90,
                 placeholder="2-3 sentences about who you are professionally (optional).")
    st.text_area("Education", key="education", height=110,
                 placeholder="Degree, university, years, GPA/honors...")
    st.text_area("Skills *", key="skills", height=110,
                 placeholder="Python, SQL, Excel, Communication, Project management...")
    st.text_area("Work experience", key="experience", height=200,
                 placeholder="Job title - Company (dates)\n- What you did and achieved, with numbers if possible")
    st.text_area("Projects", key="projects", height=110)
    c3, c4 = st.columns(2)
    c3.text_area("Certifications", key="certifications", height=90)
    c4.text_area("Languages", key="languages", height=90)
    st.text_area("Career goals", key="career_goals", height=100,
                 placeholder="Where do you want to be in 1, 3, 5 years?")

# ----------------------------------------------------------------------------
# CV generator
# ----------------------------------------------------------------------------
with tab_cv:
    st.subheader("ATS-friendly CV")
    c1, c2 = st.columns([2, 1])
    cv_job = c1.text_area("Optional: target job description (to tailor the CV)", height=130,
                          key="cv_job")
    cv_style = c2.selectbox("Style", ["Classic", "Modern", "Concise (1 page)", "Technical"])
    c2.caption("Output uses plain Markdown headings and bullets so ATS parsers read it cleanly.")

    if st.button("Generate CV", type="primary", key="btn_cv"):
        if require_profile():
            system = (
                "You are an expert resume writer and ATS specialist. Write clean, single-column, "
                "ATS-friendly CVs using standard section headings (Summary, Skills, Experience, "
                "Education, Projects, Certifications). Use strong action verbs and quantified "
                "achievements. NEVER invent employers, degrees, dates or metrics that are not "
                "in the user data; if a metric is missing, phrase the bullet without a number."
            )
            prompt = (
                f"Candidate data:\n{profile_text()}\n\n"
                f"Style: {cv_style}\n"
                f"Target job description:\n{cv_job or 'None provided - write a strong general CV for the target role.'}\n\n"
                "Output the CV in Markdown: '# Full Name' first, a contact line, then '## ' sections. "
                "Use '- ' bullets. Mirror relevant keywords from the job description where truthful."
            )
            with st.spinner("Writing your CV..."):
                st.session_state.outputs["cv"] = ask_ai(system, prompt, temperature=0.4)

    if st.session_state.outputs.get("cv"):
        cv = st.session_state.outputs["cv"]
        st.markdown("---")
        st.markdown(cv)
        download_buttons(cv, "JobPilot_CV")

# ----------------------------------------------------------------------------
# Cover letter
# ----------------------------------------------------------------------------
with tab_cover:
    st.subheader("Customized cover letter")
    c1, c2 = st.columns(2)
    cl_title = c1.text_input("Job title", key="cl_title")
    cl_company = c2.text_input("Company name", key="cl_company")
    cl_desc = st.text_area("Job description", height=180, key="cl_desc")
    c3, c4 = st.columns(2)
    cl_tone = c3.selectbox("Tone", ["Professional", "Enthusiastic", "Confident", "Warm & personable"])
    cl_len = c4.selectbox("Length", ["Short (~200 words)", "Standard (~300 words)", "Detailed (~400 words)"], index=1)

    if st.button("Generate cover letter", type="primary", key="btn_cl"):
        if require_profile():
            if not (cl_title.strip() and cl_company.strip()):
                st.warning("Enter the job title and company name.")
            else:
                system = (
                    "You are a career coach who writes persuasive, specific cover letters. "
                    "Avoid clichés and generic filler. Connect the candidate's real experience to "
                    "the company's needs. Never fabricate facts."
                )
                prompt = (
                    f"Candidate data:\n{profile_text()}\n\n"
                    f"Job title: {cl_title}\nCompany: {cl_company}\n"
                    f"Job description:\n{cl_desc or 'Not provided.'}\n\n"
                    f"Tone: {cl_tone}. Length: {cl_len}.\n"
                    "Write the full letter (greeting, 3-4 paragraphs, closing, signature) in plain text."
                )
                with st.spinner("Drafting your letter..."):
                    st.session_state.outputs["cover"] = ask_ai(system, prompt, temperature=0.7)

    if st.session_state.outputs.get("cover"):
        cover = st.session_state.outputs["cover"]
        st.markdown("---")
        st.markdown(cover)
        download_buttons(cover, "JobPilot_CoverLetter")

# ----------------------------------------------------------------------------
# Interview prep
# ----------------------------------------------------------------------------
with tab_interview:
    st.subheader("Interview preparation")
    c1, c2 = st.columns(2)
    iv_role = c1.text_input("Role", value=st.session_state.target_role, key="iv_role")
    iv_company = c2.text_input("Company (optional)", key="iv_company")
    iv_desc = st.text_area("Job description (optional)", height=120, key="iv_desc")
    c3, c4 = st.columns(2)
    iv_types = c3.multiselect("Question types", ["Technical", "HR", "Behavioral"],
                              default=["Technical", "HR", "Behavioral"])
    iv_count = c4.slider("Questions per type", 3, 10, 5)

    if st.button("Generate interview Q&A", type="primary", key="btn_iv"):
        if require_profile():
            if not iv_role.strip() or not iv_types:
                st.warning("Enter a role and choose at least one question type.")
            else:
                system = (
                    "You are a senior interviewer and interview coach. Produce realistic questions "
                    "and strong, personalised suggested answers based on the candidate's real background. "
                    "Use the STAR method for behavioral answers. Never invent experience."
                )
                prompt = (
                    f"Candidate data:\n{profile_text()}\n\n"
                    f"Role: {iv_role}\nCompany: {iv_company or 'N/A'}\n"
                    f"Job description:\n{iv_desc or 'N/A'}\n\n"
                    f"Create {iv_count} questions for each of: {', '.join(iv_types)}.\n"
                    "Format in Markdown: a '## ' heading per type; each question as '### Q1. ...', then "
                    "**Why they ask:** one line, then **Suggested answer:** a concise answer in first person, "
                    "then **Tip:** one line."
                )
                with st.spinner("Preparing questions..."):
                    st.session_state.outputs["interview"] = ask_ai(
                        system, prompt, temperature=0.6, max_tokens=6000)

    if st.session_state.outputs.get("interview"):
        iv = st.session_state.outputs["interview"]
        st.markdown("---")
        st.markdown(iv)
        download_buttons(iv, "JobPilot_InterviewPrep")

# ----------------------------------------------------------------------------
# Job analyzer
# ----------------------------------------------------------------------------
with tab_analyzer:
    st.subheader("Job description analyzer")
    ja_desc = st.text_area("Paste the job description", height=240, key="ja_desc")

    if st.button("Analyze match", type="primary", key="btn_ja"):
        if require_profile():
            if len(ja_desc.strip()) < 40:
                st.warning("Paste a longer job description.")
            else:
                system = (
                    "You are an ATS and recruiting analyst. Respond with VALID JSON only, using exactly "
                    "these keys: job_title (string), seniority (string), required_skills (array of strings), "
                    "preferred_skills (array of strings), keywords (array of strings), "
                    "matched_skills (array of strings found in BOTH the job and the candidate profile), "
                    "missing_skills (array of required skills the candidate lacks), "
                    "match_score (integer 0-100), verdict (string, 1-2 sentences), "
                    "recommendations (array of 4-6 concrete actions to improve the application)."
                )
                prompt = f"CANDIDATE PROFILE:\n{profile_text()}\n\nJOB DESCRIPTION:\n{ja_desc}"
                with st.spinner("Analyzing..."):
                    raw = ask_ai(system, prompt, temperature=0.2, json_mode=True)
                try:
                    st.session_state.outputs["analysis"] = parse_json(raw)
                except Exception:
                    st.error("Could not parse the analysis. Please try again.")

    data = st.session_state.outputs.get("analysis")
    if data:
        st.markdown("---")
        score = int(data.get("match_score", 0) or 0)
        m1, m2 = st.columns([1, 3])
        m1.metric("Match score", f"{score}%")
        m2.progress(min(max(score, 0), 100) / 100)
        m2.write(data.get("verdict", ""))

        def chips(items, css):
            return "".join(f'<span class="jp-chip {css}">{i}</span>' for i in items or [])

        st.markdown(f"**Role:** {data.get('job_title', '-')} &nbsp;|&nbsp; **Level:** {data.get('seniority', '-')}")
        st.markdown("**✅ Matched skills**")
        st.markdown(chips(data.get("matched_skills"), "jp-ok") or "_None found_", unsafe_allow_html=True)
        st.markdown("**⚠️ Missing skills**")
        st.markdown(chips(data.get("missing_skills"), "jp-miss") or "_None - great fit!_", unsafe_allow_html=True)
        st.markdown("**Required skills**")
        st.markdown(chips(data.get("required_skills"), "jp-neutral"), unsafe_allow_html=True)
        st.markdown("**Preferred skills**")
        st.markdown(chips(data.get("preferred_skills"), "jp-neutral") or "_None listed_", unsafe_allow_html=True)
        st.markdown("**ATS keywords to include in your CV**")
        st.markdown(chips(data.get("keywords"), "jp-neutral"), unsafe_allow_html=True)
        st.markdown("**Recommendations**")
        for rec in data.get("recommendations", []):
            st.markdown(f"- {rec}")

# ----------------------------------------------------------------------------
# Career guidance
# ----------------------------------------------------------------------------
with tab_guidance:
    st.subheader("Personalized career guidance")
    focus = st.selectbox(
        "What do you need help with?",
        ["Overall career roadmap", "Skills to learn next", "Job search strategy",
         "Salary negotiation", "Switching careers", "Networking & LinkedIn", "Custom question"],
    )
    question = st.text_area("Your question or situation (optional)", height=110, key="cg_q")

    if st.button("Get guidance", type="primary", key="btn_cg"):
        if require_profile():
            system = (
                "You are an experienced, honest career counselor. Give practical, prioritized, "
                "personalised advice grounded in the candidate's data. Be specific (tools, courses, "
                "actions, timelines) and realistic. Structure with Markdown headings and short bullets."
            )
            prompt = (
                f"Candidate data:\n{profile_text()}\n\nFocus: {focus}\n"
                f"Question/situation: {question or 'None - give a general plan.'}\n\n"
                "Include: 1) honest assessment, 2) a 30/60/90-day action plan, "
                "3) skills & resources to prioritize, 4) common mistakes to avoid."
            )
            with st.spinner("Thinking..."):
                st.session_state.outputs["guidance"] = ask_ai(system, prompt, temperature=0.6)

    if st.session_state.outputs.get("guidance"):
        g = st.session_state.outputs["guidance"]
        st.markdown("---")
        st.markdown(g)
        download_buttons(g, "JobPilot_CareerGuidance")

st.markdown("---")
st.caption("JobPilot • AI suggestions can contain mistakes - always review before sending applications.")
