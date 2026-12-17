from pathlib import Path
from dotenv import load_dotenv
load_dotenv(Path(__file__).parent / ".env", override=True)
import os
import streamlit as st
from dotenv import load_dotenv
load_dotenv(override=True)
from backend.generator import DEFAULT_MODEL, compare_models, generate_integration
from backend.templates import profile
from backend.parser import analyze_documentation
from backend.sandbox import run_sandbox_tests
from backend.package import build_package
from backend.validator import validate_package, allowed_hosts
st.set_page_config(page_title="CloudEagle | AI Integration Builder", page_icon="©️", layout="wide")

st.markdown("""

<style>
/* ---------- Light Theme ---------- */
.stApp {
    background: #f7f9fc;
    color: #172033;
    font-family: "Inter", "Segoe UI", sans-serif;
    color-scheme: light;
}

.block-container {
    padding: 2rem 2.5rem 3rem;
    max-width: 1550px;
}

/* ---------- Sidebar: Always Light ---------- */
[data-testid="stSidebar"] {
    background: #ffffff;
    border-right: 1px solid #e5eaf2;
    min-width: 270px;
}

[data-testid="stSidebar"] > div:first-child {
    background: #ffffff;
}

[data-testid="stSidebar"] * {
    color: #26364d;
}

[data-testid="stSidebar"] h1 {
    color: #172b4d;
    font-size: 1.65rem;
    font-weight: 750;
    letter-spacing: -0.7px;
}

[data-testid="stSidebar"] [data-testid="stCaptionContainer"] {
    color: #8491a5;
}

[data-testid="stSidebar"] hr {
    border-color: #e8edf4;
}

[data-testid="stSidebar"] [data-testid="stRadio"] label {
    padding: 9px 12px;
    border-radius: 8px;
    font-size: 0.94rem;
    transition: background 0.2s ease;
}

[data-testid="stSidebar"] [data-testid="stRadio"] label:hover {
    background: #f0f5ff;
}

[data-testid="stSidebar"] [data-testid="stAlert"] {
    background: #f0f6ff;
    border: 1px solid #dce8fb;
    border-radius: 10px;
}

/* Keep sidebar open */
[data-testid="stSidebarCollapseButton"],
[data-testid="stSidebarHeader"] button {
    display: none !important;
}

/* ---------- Main Header ---------- */
[data-testid="stHeader"] {
    background: #f7f9fc;
}

h1 {
    color: #172b4d;
    font-size: 2.15rem !important;
    font-weight: 750 !important;
    letter-spacing: -1px;
}

h2, h3 {
    color: #243650;
    font-weight: 680 !important;
    letter-spacing: -0.4px;
}

/* ---------- Metrics ---------- */
[data-testid="stMetric"] {
    background: #ffffff;
    padding: 20px;
    border: 1px solid #e5eaf2;
    border-radius: 13px;
    box-shadow: 0 2px 8px rgba(20, 35, 60, 0.035);
}

[data-testid="stMetricLabel"] {
    color: #64748b;
    font-size: 0.87rem;
    font-weight: 550;
}

[data-testid="stMetricValue"] {
    color: #172b4d;
    font-weight: 750;
}

/* ---------- Cards ---------- */
[data-testid="stVerticalBlockBorderWrapper"] {
    background: #ffffff;
    border: 1px solid #e5eaf2;
    border-radius: 13px;
}

.ce-step {
    padding: 20px;
    border: 1px solid #e3eaf4;
    border-radius: 12px;
    background: #ffffff;
    box-shadow: 0 2px 8px rgba(20, 35, 60, 0.035);
    line-height: 1.8;
}

.ce-muted {
    color: #718096;
    font-size: 0.9rem;
}

/* ---------- Buttons ---------- */
.stButton > button,
.stDownloadButton > button {
    background: #2563eb;
    color: #ffffff;
    border: 1px solid #2563eb;
    border-radius: 9px;
    padding: 0.55rem 1.1rem;
    font-weight: 600;
    transition: all 0.2s ease;
}

.stButton > button:hover,
.stDownloadButton > button:hover {
    background: #1d4ed8;
    border-color: #1d4ed8;
    color: #ffffff;
}

/* ---------- Inputs ---------- */
.stTextInput input,
.stTextArea textarea,
.stSelectbox [data-baseweb="select"],
.stFileUploader {
    background: #ffffff;
    color: #172033;
    border-radius: 9px;
}

/* ---------- Expanders ---------- */
[data-testid="stExpander"] {
    background: #ffffff;
    border: 1px solid #e5eaf2;
    border-radius: 11px;
    margin-bottom: 10px;
}

[data-testid="stExpander"] summary {
    font-weight: 600;
    color: #243650;
}

/* ---------- Dataframes ---------- */
[data-testid="stDataFrame"] {
    border: 1px solid #e5eaf2;
    border-radius: 10px;
    overflow: hidden;
}

/* ---------- Alerts ---------- */
[data-testid="stAlert"] {
    border-radius: 10px;
}

/* ---------- Dividers ---------- */
hr {
    border-color: #e5eaf2;
}

/* ---------- Code ---------- */
[data-testid="stCodeBlock"] {
    border: 1px solid #e2e8f0;
    border-radius: 10px;
}

/* ---------- Responsive ---------- */
@media (max-width: 768px) {
    .block-container {
        padding: 1.2rem 1rem 2rem;
    }

    h1 {
        font-size: 1.7rem !important;
    }
}
</style>

""", unsafe_allow_html=True)

if "analysis" not in st.session_state: st.session_state.analysis = None
if "package" not in st.session_state: st.session_state.package = None
if "validation" not in st.session_state: st.session_state.validation = None
if "sandbox" not in st.session_state: st.session_state.sandbox = None
if "approved" not in st.session_state: st.session_state.approved = False

def _start_building():
    for k, v in (("analysis", None), ("package", None), ("validation", None), ("sandbox", None), ("approved", False)):
        st.session_state[k] = v
    st.session_state.page = "Documentation"  # callbacks may set the radio's key before it is drawn

with st.sidebar:
    st.title("©️ CloudEagle")
    st.caption("AI Integration Builder")
    st.sidebar.caption("API key loaded: " + str(bool(os.getenv("OPENROUTER_API_KEY"))))
    page = st.radio("WORKSPACE", ["Overview", "Documentation", "Code generator", "Testing center", "Deployment"], key="page")
    st.divider()
    st.caption("MVP · Public specs profile(Calendly) + OpenAPI-driven integrations")
    st.info("Safe-by-default: generated code is reviewed and tested locally.")

st.title("AI Integration Builder")
st.caption("Turn API documentation into a reviewed, testable SaaS integration.")
cols = st.columns(4)
cols[0].metric("Integrations", "01" if st.session_state.package else "00")
cols[1].metric("Documentation", "Analyzed" if st.session_state.analysis else "Pending")
cols[2].metric("Validation", "Passed" if st.session_state.validation and st.session_state.validation["passed"] else ("Pending" if not st.session_state.validation else "Issues"))
cols[3].metric("Deployment", "Approval required" if st.session_state.package else "Not ready")

if page == "Overview":
    st.subheader("Integration workspace")
    st.markdown("### Build your first integration")
    a,b = st.columns([1.3,1])
    with a:
        st.markdown('<div class="ce-step"><b>Calendly</b><br><span class="ce-muted">Users, scheduled events and usage-oriented data</span></div>', unsafe_allow_html=True)
        st.write("")
        st.write("**Workflow**")
        st.write("1. Analyze API documentation")
        st.write("2. Generate integration modules")
        st.write("3. Validate generated code")
        st.write("4. Run the client against a mock API in a separate process")
        st.write("5. Review production-readiness checklist")
    with b:
        st.info("This MVP ships a documented Calendly connector template. For any other app, upload an OpenAPI JSON/YAML file or paste a URL that serves one; the client is built from its base URL and GET endpoints.")
        st.button("Start building", type="primary", use_container_width=True, on_click=_start_building)
    if st.session_state.package:
        st.success("A generated integration package is available. Continue in Code generator or Testing center.")

elif page == "Documentation":
    st.subheader("1. Analyze API documentation")
    default_url = "https://developer.calendly.com/api-docs/4b402d5ab3edd-calendly-developer"
    url = st.text_input("Documentation URL", value=default_url)
    st.caption("A URL that serves an OpenAPI JSON/YAML file is fetched and parsed (HTTPS only, private addresses blocked). Calendly's docs page is JavaScript-rendered, so a built-in starter profile is used for it and labelled as such. Other doc pages need an uploaded spec.")
    uploaded = st.file_uploader("Or upload an OpenAPI specification", type=["json", "yaml", "yml"])
    base_override = st.text_input("API base URL (optional)", value="", placeholder="https://api.example.com/v1",
                                  help="Only needed when the spec has no absolute https server URL (e.g. uploaded specs with relative or missing servers).")
    if st.button("Analyze documentation", type="primary"):
        with st.spinner("Analyzing documentation..."):
            try:
                st.session_state.analysis = analyze_documentation(url, uploaded.getvalue() if uploaded else None, uploaded.name if uploaded else None, base_override)
                st.session_state.package = None
                st.session_state.validation = None
                st.session_state.sandbox = None
                st.session_state.approved = False
                st.success("Documentation analysis completed.")
            except Exception as e:
                st.error(f"Analysis failed: {e}")
    if st.session_state.analysis:
        info = st.session_state.analysis
        x,y,z = st.columns(3)
        x.metric("Application", info["application"])
        y.metric("Endpoints identified", len(info["endpoints"]))
        z.metric("Auth", info["auth"])
        st.markdown("**Detected capabilities**")
        st.write(", ".join(info["capabilities"]))
        st.markdown("**Endpoints**")
        st.dataframe(info["endpoints"], use_container_width=True, hide_index=True)
        st.caption(f"Source: {info['source']}. {info['notes']}")
        st.warning("Review extracted endpoint details against the provider's current documentation before using real credentials.")

elif page == "Code generator":
    st.subheader("2. Generate integration code")
    if not st.session_state.analysis:
        st.info("Analyze documentation first.")
    else:
        use_ai = st.toggle("Generate with AI (OpenRouter)", value=False, help="Needs OPENROUTER_API_KEY. Off = deterministic template (Calendly profile, or generic from the analyzed endpoints), no AI call.")
        model = st.text_input("Model", value=os.getenv("OPENROUTER_MODEL", DEFAULT_MODEL), disabled=not use_ai)
        if st.button("Generate integration", type="primary"):
            with st.spinner("Generating, validating and repairing if needed..."):
                try:
                    st.session_state.package = generate_integration(st.session_state.analysis, use_ai=use_ai, model=model)
                    st.session_state.validation = None
                    st.session_state.sandbox = None
                    st.session_state.approved = False
                    st.success("Integration package generated.")
                except Exception as e:
                    st.error(f"Generation failed: {e}")
        with st.expander("Compare models on this API"):
            models = st.text_input("Models (comma-separated)", value="openai/gpt-4o-mini, z-ai/glm-5.3:free")
            if st.button("Run comparison"):
                with st.spinner("Generating with each model..."):
                    st.session_state.compare = compare_models(st.session_state.analysis, [m.strip() for m in models.split(",") if m.strip()])
            if st.session_state.get("compare"):
                st.dataframe(st.session_state.compare, use_container_width=True, hide_index=True)
                st.caption("Single first-attempt run per model, no repair loop. Small sample: use it as evidence, not proof.")
        if st.session_state.package:
            pkg = st.session_state.package
            st.caption(f"Generation mode: {pkg['generation_mode']}")
            for name, code in pkg["files"].items():
                with st.expander(name, expanded=name == "client.py"):
                    st.code(code, language="python")
            archive = build_package(pkg["files"])
            st.download_button("Download integration package (.zip)", archive, f"cloudeagle_{profile(st.session_state.analysis)['slug']}_integration.zip", "application/zip", type="primary")

elif page == "Testing center":
    st.subheader("3. Validate and test safely")
    if not st.session_state.package:
        st.info("Generate an integration package first.")
    else:
        st.write("**Static validation** checks Python syntax and basic dangerous-code patterns. It does not prove provider compatibility.")
        if st.button("Run validation", type="primary"):
            st.session_state.validation = validate_package(st.session_state.package["files"], allowed_hosts(st.session_state.analysis))
        if st.session_state.validation:
            v = st.session_state.validation
            (st.success if v["passed"] else st.error)(v["summary"])
            for item in v["checks"]:
                st.write(("✅ " if item["passed"] else "❌ ") + item["name"] + " — " + item["detail"])
        st.divider()
        st.write("**Mock API tests** run the generated client in a separate process against a fake API (paging, 429 retry, endless-cursor guard, host allow-list, GET-only). Sockets are disabled; no real request is made. This is not a hardened container.")
        if st.button("Run mock API tests"):
            st.session_state.sandbox = run_sandbox_tests(st.session_state.package["files"], st.session_state.analysis)
        if st.session_state.sandbox:
            s = st.session_state.sandbox
            (st.success if s["passed"] else st.error)(s["summary"])
            for test in s["tests"]: st.write(("✅ " if test["passed"] else "❌ ") + test["name"] + " — " + test["detail"])

elif page == "Deployment":
    st.subheader("4. Production readiness and approval")
    if not st.session_state.package:
        st.info("Generate an integration package first.")
    else:
        st.warning("This prototype does not deploy code or connect to a production account. Approval below records a demo decision only.")
        validation_ok = bool(st.session_state.validation and st.session_state.validation["passed"])
        sandbox_ok = bool(st.session_state.sandbox and st.session_state.sandbox["passed"])
        st.write("**Readiness checklist**")
        st.checkbox("Generated code reviewed by an engineer", key="reviewed")
        st.checkbox("OAuth scopes and data access reviewed", key="scopes")
        st.checkbox("Production credentials stored in a secrets manager", key="secrets")
        st.checkbox("Rollback and monitoring plan documented", key="rollback")
        st.write(f"{'✅' if validation_ok else '⬜'} Static validation passed")
        st.write(f"{'✅' if sandbox_ok else '⬜'} Mock API tests passed")
        ready = validation_ok and sandbox_ok and all(st.session_state.get(k, False) for k in ["reviewed","scopes","secrets","rollback"])
        if st.button("Record production approval", disabled=not ready, type="primary"):
            st.session_state.approved = True
        if st.session_state.approved:
            st.success("Demo approval recorded. No production deployment was executed.")
        else:
            st.caption("Approval remains locked until all checks are complete.")
