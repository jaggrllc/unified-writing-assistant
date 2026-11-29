import json
import os
from openai import OpenAI
import requests
import streamlit as st
import textstat

# --- PAGE CONFIGURATION ---
st.set_page_config(page_title="All-in-One Writing Assistant", layout="wide")
st.title("✍️ All-in-One Writing Studio")
st.caption("Grammar Checking • Readability Scoring • Paraphrasing • Fact-Checking")

# --- SIDEBAR: API KEYS ---
with st.sidebar:
    st.header("🔑 API Configuration")
    openai_key = st.text_input("OpenAI API Key", type="password", value=os.getenv("OPENAI_API_KEY", ""))
    serpapi_key = st.text_input("SerpApi Key", type="password", value=os.getenv("SERPAPI_API_KEY", ""))
    st.divider()
    st.markdown("**How to use:** Paste your text on the left, then choose a tool on the right.")

# --- MAIN LAYOUT ---
col1, col2 = st.columns([1.1, 1])

with col1:
    st.subheader("Your Document")
    user_text = st.text_area(
        "Paste or type your draft here:",
        height=420,
        placeholder="Enter your text to check grammar, readability, or paraphrase..."
    )

with col2:
    st.subheader("Analysis & Rewriting")
    tab_read, tab_gram, tab_para, tab_fact = st.tabs([
        "📊 Readability",
        "✅ Grammar",
        "🔄 Paraphrase",
        "🔍 Fact-Check"
    ])

    # 1. READABILITY TAB (Hemingway Alternative - Instant & Local)
    with tab_read:
        if user_text.strip():
            grade = textstat.flesch_kincaid_grade(user_text)
            ease = textstat.flesch_reading_ease(user_text)
            words = textstat.lexicon_count(user_text, removepunct=True)
            sentences = textstat.sentence_count(user_text)

            m1, m2, m3 = st.columns(3)
            m1.metric("Grade Level", f"Grade {grade}")
            m2.metric("Words", words)
            m3.metric("Sentences", sentences)

            if grade <= 8:
                st.success(f"Great readability! (Reading Ease Score: {ease}/100)")
            elif grade <= 12:
                st.warning(f"Moderately complex. Consider shortening long sentences. (Ease: {ease}/100)")
            else:
                st.error(f"Very dense/academic. Aim for Grade 8 or lower for general readers. (Ease: {ease}/100)")
        else:
            st.info("Start typing on the left to see live readability metrics.")

    # 2. GRAMMAR TAB (Grammarly Alternative - OpenAI)
    with tab_gram:
        if st.button("Check Grammar & Clarity", type="primary"):
            if not openai_key:
                st.error("Please enter your OpenAI API key in the sidebar.")
            elif not user_text.strip():
                st.warning("Please enter some text first.")
            else:
                with st.spinner("Analyzing grammar and style..."):
                    client = OpenAI(api_key=openai_key)
                    response = client.chat.completions.create(
                        model="gpt-4o-mini",
                        messages=[
                            {
                                "role": "system",
                                "content": (
                                    "You are an expert copy editor. Review the user's text for grammar, spelling, "
                                    "punctuation, and awkward phrasing. First, provide the fully corrected version. "
                                    "Second, provide a concise bulleted list explaining each correction."
                                )
                            },
                            {"role": "user", "content": user_text}
                        ]
                    )
                    st.markdown(response.choices[0].message.content)

    # 3. PARAPHRASING TAB (QuillBot Alternative - OpenAI)
    with tab_para:
        tone = st.selectbox("Select Rewriting Mode:", ["Standard / Fluent", "Formal / Professional", "Concise / Shorten", "Creative"])
        if st.button("Paraphrase Text", type="primary"):
            if not openai_key:
                st.error("Please enter your OpenAI API key in the sidebar.")
            elif not user_text.strip():
                st.warning("Please enter some text first.")
            else:
                with st.spinner(f"Rewriting in {tone} mode..."):
                    client = OpenAI(api_key=openai_key)
                    response = client.chat.completions.create(
                        model="gpt-4o-mini",
                        messages=[
                            {
                                "role": "system",
                                "content": f"Rewrite the user's text in a {tone} tone while preserving the original meaning. Output only the rewritten text."
                            },
                            {"role": "user", "content": user_text}
                        ]
                    )
                    st.text_area("Rewritten Output:", value=response.choices[0].message.content, height=250)

    # 4. FACT-CHECK TAB (SerpApi + OpenAI)
    with tab_fact:
        claim = st.text_input("Enter a specific claim or sentence to verify via Google Search:")
        if st.button("Verify Claim", type="primary"):
            if not serpapi_key or not openai_key:
                st.error("Please enter both your OpenAI and SerpApi keys in the sidebar.")
            elif not claim.strip():
                st.warning("Please enter a claim to check.")
            else:
                with st.spinner("Searching Google via SerpApi..."):
                    search_params = {
                        "q": claim,
                        "api_key": serpapi_key,
                        "num": 3
                    }
                    search_res = requests.get("https://serpapi.com/search", params=search_params).json()
                    organic = search_res.get("organic_results", [])
                    sources = [
                        {"title": r.get("title", ""), "link": r.get("link", ""), "snippet": r.get("snippet", "")}
                        for r in organic
                    ]

                    client = OpenAI(api_key=openai_key)
                    verdict = client.chat.completions.create(
                        model="gpt-4o-mini",
                        messages=[
                            {
                                "role": "system",
                                "content": (
                                    "Compare the user's claim against the provided Google search snippets. "
                                    "State clearly whether the claim is Supported, Contradicted, or Inconclusive, "
                                    "and briefly explain why."
                                )
                            },
                            {"role": "user", "content": f"Claim: {claim}\n\nSearch Results:\n{json.dumps(sources)}"}
                        ]
                    )
                    st.markdown(verdict.choices[0].message.content)
                    if sources:
                        st.markdown("**Sources Checked:**")
                        for s in sources:
                            st.markdown(f"- [{s['title']}]({s['link']})")
