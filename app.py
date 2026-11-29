from io import BytesIO
import json
import os
import re
from docx import Document
from fpdf import FPDF
from openai import OpenAI
import requests
import streamlit as st
import textstat

st.set_page_config(page_title="All-in-One Writing Studio", layout="wide")

DEFAULT_STATE = {
    "doc_text": "",
    "read_suggestion": "",
    "gram_report": "",
    "gram_suggestion": "",
    "para_suggestion": "",
    "fact_report": "",
    "fact_suggestion": "",
}
for key, val in DEFAULT_STATE.items():
    if key not in st.session_state:
        st.session_state[key] = val


def apply_to_document(new_text: str):
    if new_text and new_text.strip():
        st.session_state.doc_text = new_text.strip()


def wipe_session_data():
    for key in list(st.session_state.keys()):
        del st.session_state[key]
    st.cache_data.clear()
    st.cache_resource.clear()


def create_docx(text: str) -> BytesIO:
    doc = Document()
    for paragraph in text.split("\n"):
        doc.add_paragraph(paragraph)
    buffer = BytesIO()
    doc.save(buffer)
    buffer.seek(0)
    return buffer


def create_pdf(text: str) -> bytes:
    pdf = FPDF()
    pdf.add_page()
    pdf.set_auto_page_break(auto=True, margin=15)
    pdf.set_font("Helvetica", size=11)
    safe_text = text.encode("latin-1", "replace").decode("latin-1")
    pdf.multi_cell(0, 7, safe_text)
    return bytes(pdf.output())


def highlight_hemingway(text: str) -> str:
    sentences = re.split(r"(?<=[.!?])\s+", text.strip())
    html_parts = []
    for s in sentences:
        if not s:
            continue
        word_count = len(re.findall(r"\b\w+\b", s))
        s_marked = re.sub(
            r"\b(\w+ly)\b",
            r"<span style='background-color:#cce5ff; color:#004085; padding:1px 3px; border-radius:3px;'>\1</span>",
            s,
            flags=re.IGNORECASE,
        )
        if word_count >= 25:
            html_parts.append(
                f"<span style='background-color:#f8d7da; color:#721c24; padding:2px 4px; border-radius:4px;'>{s_marked}</span>"
            )
        elif word_count >= 15:
            html_parts.append(
                f"<span style='background-color:#fff3cd; color:#856404; padding:2px 4px; border-radius:4px;'>{s_marked}</span>"
            )
        else:
            html_parts.append(s_marked)
    return " ".join(html_parts)
st.title("✍️ All-in-One Writing Studio")
st.caption("Grammar Checking • Readability Highlighting • Custom Paraphrasing • Fact-Checking")

with st.sidebar:
    st.header("🔑 API Configuration")
    openai_key = st.text_input("OpenAI API Key", type="password", value=os.getenv("OPENAI_API_KEY", ""))
    serpapi_key = st.text_input("SerpApi Key", type="password", value=os.getenv("SERPAPI_API_KEY", ""))

    st.divider()
    st.header("🔒 Privacy & Data Control")
    st.caption("Erase all text, suggestions, and cached session state from server memory.")
    if st.button("🗑️ Clear Session & Wipe Data", type="secondary", use_container_width=True):
        wipe_session_data()
        st.rerun()

col1, col2 = st.columns([1.1, 1])

with col1:
    st.subheader("Your Document")
    st.text_area(
        "Paste or type your draft here:",
        key="doc_text",
        height=400,
        placeholder="Enter your text here. Clicking 'GRAMMARTIZE ME' on the right will automatically update this draft...",
    )

    if st.session_state.doc_text.strip():
        dl1, dl2 = st.columns(2)
        with dl1:
            st.download_button(
                label="📄 Download Word (.docx)",
                data=create_docx(st.session_state.doc_text),
                file_name="edited_document.docx",
                mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                use_container_width=True,
            )
        with dl2:
            st.download_button(
                label="📕 Download PDF (.pdf)",
                data=create_pdf(st.session_state.doc_text),
                file_name="edited_document.pdf",
                mime="application/pdf",
                use_container_width=True,
            )

with col2:
    st.subheader("Analysis & Rewriting")
    tab_read, tab_gram, tab_para, tab_fact = st.tabs([
        "📊 Readability",
        "✅ Grammar",
        "🔄 Paraphrase",
        "🔍 Fact-Check",
    ])

    with tab_read:
        current_text = st.session_state.doc_text.strip()
        if current_text:
            grade = textstat.flesch_kincaid_grade(current_text)
            ease = textstat.flesch_reading_ease(current_text)
            words = textstat.lexicon_count(current_text, removepunct=True)
            sentences = textstat.sentence_count(current_text)

            m1, m2, m3 = st.columns(3)
            m1.metric("Grade Level", f"Grade {grade}")
            m2.metric("Words", words)
            m3.metric("Sentences", sentences)

            if grade <= 8:
                st.success(f"Great readability! (Reading Ease Score: {ease}/100)")
            elif grade <= 12:
                st.warning(f"Moderately complex. Shorten yellow/red sentences. (Ease: {ease}/100)")
            else:
                st.error(f"Very dense. Aim for Grade 8 or lower. (Ease: {ease}/100)")

            st.markdown("**Hemingway Highlights:** 🟨 Hard (15+ words) | 🟥 Very Hard (25+ words) | 🟦 Adverb")
            st.markdown(
                f"<div style='padding:12px; border:1px solid #ddd; border-radius:6px; line-height:1.6; max-height:220px; overflow-y:auto;'>"
                f"{highlight_hemingway(current_text)}</div>",
                unsafe_allow_html=True,
            )
            st.write("")

            b1, b2 = st.columns(2)
            with b1:
                if st.button("Simplify for Readability", type="primary", use_container_width=True):
                    if not openai_key:
                        st.error("Enter your OpenAI API key in the sidebar.")
                    else:
                        with st.spinner("Simplifying complex sentences..."):
                            client = OpenAI(api_key=openai_key)
                            res = client.chat.completions.create(
                                model="gpt-4o-mini",
                                messages=[
                                    {
                                        "role": "system",
                                        "content": (
                                            "Rewrite the user's text to achieve a Grade 6-8 reading level. "
                                            "Split long sentences, remove unnecessary adverbs, and replace passive voice "
                                            "with active verbs while keeping the exact meaning. Output ONLY the improved text."
                                        ),
                                    },
                                    {"role": "user", "content": current_text},
                                ],
                            )
                            st.session_state.read_suggestion = res.choices[0].message.content
            with b2:
                st.button(
                    "GRAMMARTIZE ME",
                    key="gm_read",
                    disabled=not bool(st.session_state.read_suggestion),
                    on_click=apply_to_document,
                    args=(st.session_state.read_suggestion,),
                    use_container_width=True,
                )

            if st.session_state.read_suggestion:
                st.info("**Preview of Readability Improvements:**\n\n" + st.session_state.read_suggestion)
        else:
            st.info("Start typing on the left to see live readability metrics and sentence highlights.")
    with tab_gram:
        b1, b2 = st.columns(2)
        with b1:
            if st.button("Check Grammar & Clarity", type="primary", use_container_width=True):
                if not openai_key:
                    st.error("Enter your OpenAI API key in the sidebar.")
                elif not st.session_state.doc_text.strip():
                    st.warning("Enter some text on the left first.")
                else:
                    with st.spinner("Analyzing grammar and style..."):
                        client = OpenAI(api_key=openai_key)
                        res = client.chat.completions.create(
                            model="gpt-4o-mini",
                            response_format={"type": "json_object"},
                            messages=[
                                {
                                    "role": "system",
                                    "content": (
                                        "You are an expert copy editor. Return a JSON object with two keys: "
                                        "'corrected_text' (the full text with all grammar, spelling, punctuation, "
                                        "and clarity fixes applied) and 'explanations' (a markdown bulleted list of changes made)."
                                    ),
                                },
                                {"role": "user", "content": st.session_state.doc_text},
                            ],
                        )
                        data = json.loads(res.choices[0].message.content)
                        st.session_state.gram_suggestion = data.get("corrected_text", "")
                        st.session_state.gram_report = data.get("explanations", "")
        with b2:
            st.button(
                "GRAMMARTIZE ME",
                key="gm_gram",
                disabled=not bool(st.session_state.gram_suggestion),
                on_click=apply_to_document,
                args=(st.session_state.gram_suggestion,),
                use_container_width=True,
            )

        if st.session_state.gram_report:
            st.markdown("**Suggested Corrections:**")
            st.markdown(st.session_state.gram_report)
            with st.expander("Preview Corrected Full Text"):
                st.write(st.session_state.gram_suggestion)

    with tab_para:
        tone_preset = st.selectbox(
            "Select Rewriting Preset:",
            [
                "Standard / Fluent",
                "Formal / Executive",
                "Concise / Punchy",
                "Academic / Scholarly",
                "Empathetic & Warm",
                "Persuasive / Sales",
                "Custom Tone...",
            ],
        )
        custom_tone = ""
        if tone_preset == "Custom Tone...":
            custom_tone = st.text_input("Describe your custom tone (e.g., 'Witty, 8th-grade reading level, bulleted'):")

        active_tone = custom_tone if (tone_preset == "Custom Tone..." and custom_tone.strip()) else tone_preset

        b1, b2 = st.columns(2)
        with b1:
            if st.button("Paraphrase Text", type="primary", use_container_width=True):
                if not openai_key:
                    st.error("Enter your OpenAI API key in the sidebar.")
                elif not st.session_state.doc_text.strip():
                    st.warning("Enter some text on the left first.")
                else:
                    with st.spinner(f"Rewriting in {active_tone} mode..."):
                        client = OpenAI(api_key=openai_key)
                        res = client.chat.completions.create(
                            model="gpt-4o-mini",
                            messages=[
                                {
                                    "role": "system",
                                    "content": (
                                        f"Rewrite the user's text in a '{active_tone}' tone while preserving "
                                        "the core facts and meaning. Output ONLY the rewritten text."
                                    ),
                                },
                                {"role": "user", "content": st.session_state.doc_text},
                            ],
                        )
                        st.session_state.para_suggestion = res.choices[0].message.content
        with b2:
            st.button(
                "GRAMMARTIZE ME",
                key="gm_para",
                disabled=not bool(st.session_state.para_suggestion),
                on_click=apply_to_document,
                args=(st.session_state.para_suggestion,),
                use_container_width=True,
            )

        if st.session_state.para_suggestion:
            st.text_area("Paraphrased Preview:", value=st.session_state.para_suggestion, height=230)
    with tab_fact:
        claim = st.text_input("Enter a specific claim from your text to verify via Google Search:")
        b1, b2 = st.columns(2)
        with b1:
            if st.button("Verify & Suggest Fix", type="primary", use_container_width=True):
                if not serpapi_key or not openai_key:
                    st.error("Enter both your OpenAI and SerpApi keys in the sidebar.")
                elif not claim.strip():
                    st.warning("Enter a claim to verify.")
                elif not st.session_state.doc_text.strip():
                    st.warning("Make sure your full document is in the left box so we can update it.")
                else:
                    with st.spinner("Searching Google via SerpApi..."):
                        search_params = {"q": claim, "api_key": serpapi_key, "num": 3}
                        search_res = requests.get("https://serpapi.com/search", params=search_params).json()
                        organic = search_res.get("organic_results", [])
                        sources = [
                            {"title": r.get("title", ""), "link": r.get("link", ""), "snippet": r.get("snippet", "")}
                            for r in organic
                        ]

                        client = OpenAI(api_key=openai_key)
                        verdict = client.chat.completions.create(
                            model="gpt-4o-mini",
                            response_format={"type": "json_object"},
                            messages=[
                                {
                                    "role": "system",
                                    "content": (
                                        "You are a fact-checking editor. Compare the user's claim against the search results. "
                                        "Return a JSON object with two keys: "
                                        "'report' (markdown stating Supported, Contradicted, or Inconclusive with a brief explanation and links) "
                                        "and 'revised_document' (the user's full document updated to reflect accurate facts based on the search results)."
                                    ),
                                },
                                {
                                    "role": "user",
                                    "content": (
                                        f"Claim to check: {claim}\n\n"
                                        f"Search Results: {json.dumps(sources)}\n\n"
                                        f"Full Document:\n{st.session_state.doc_text}"
                                    ),
                                },
                            ],
                        )
                        fact_data = json.loads(verdict.choices[0].message.content)
                        st.session_state.fact_report = fact_data.get("report", "")
                        st.session_state.fact_suggestion = fact_data.get("revised_document", "")
        with b2:
            st.button(
                "GRAMMARTIZE ME",
                key="gm_fact",
                disabled=not bool(st.session_state.fact_suggestion),
                on_click=apply_to_document,
                args=(st.session_state.fact_suggestion,),
                use_container_width=True,
            )

        if st.session_state.fact_report:
            st.markdown(st.session_state.fact_report)
            with st.expander("Preview Fact-Corrected Document"):
                st.write(st.session_state.fact_suggestion)
