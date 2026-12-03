import streamlit as st
import os
import json
import re
from pypdf import PdfReader
from google import genai

# --------------------------------------------------
# AI-POWERED SMART LEARNING PLATFORM
# Team: TECHTRIO
# --------------------------------------------------

MODEL_NAME = "gemini-3.5-flash-lite"
MAX_CHUNK_CHARS = 12000

st.set_page_config(
    page_title="AI-Powered Smart Learning Platform",
    page_icon="📚",
    layout="wide"
)

# --------------------------------------------------
# SESSION STATE
# --------------------------------------------------

defaults = {
    "pdf_text": "",
    "file_name": "",
    "chunks": [],
    "pre_quiz": [],
    "pre_score": None,
    "weak_topics": []
}

for key, value in defaults.items():
    if key not in st.session_state:
        st.session_state[key] = value


# --------------------------------------------------
# GEMINI API CONNECTION
# --------------------------------------------------

def get_gemini_client():

    api_key = os.getenv("GEMINI_API_KEY")

    if not api_key:
        try:
            api_key = st.secrets["GEMINI_API_KEY"]
        except Exception:
            api_key = None

    if not api_key:
        st.error("Gemini API key is missing.")
        return None

    return genai.Client(api_key=api_key)


def ask_gemini(prompt):

    client = get_gemini_client()

    if client is None:
        return None

    try:
        response = client.models.generate_content(
            model=MODEL_NAME,
            contents=prompt
        )

        return response.text

    except Exception as error:
        st.error(f"Gemini API error: {error}")
        return None


# --------------------------------------------------
# JSON EXTRACTION
# --------------------------------------------------

def extract_json(text):

    if not text:
        return None

    text = re.sub(r"```json|```", "", text).strip()

    try:
        return json.loads(text)

    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", text, re.DOTALL)

        if match:
            try:
                return json.loads(match.group())

            except json.JSONDecodeError:
                return None

    return None


# --------------------------------------------------
# PDF PROCESSING
# --------------------------------------------------

def extract_pdf_text(uploaded_file):

    reader = PdfReader(uploaded_file)

    pages = []

    for page_number, page in enumerate(reader.pages, start=1):

        text = page.extract_text() or ""

        if text.strip():
            pages.append(
                f"\n--- Page {page_number} ---\n{text}"
            )

    return "\n".join(pages)


def split_into_chunks(text):

    chunks = []

    for start in range(0, len(text), MAX_CHUNK_CHARS):

        chunks.append(
            text[start:start + MAX_CHUNK_CHARS]
        )

    return chunks


def get_relevant_context(question):

    chunks = st.session_state.chunks

    if not chunks:
        return ""

    question_words = set(
        re.findall(r"\w+", question.lower())
    )

    scored_chunks = []

    for chunk in chunks:

        chunk_words = set(
            re.findall(r"\w+", chunk.lower())
        )

        score = len(
            question_words.intersection(chunk_words)
        )

        scored_chunks.append((score, chunk))

    scored_chunks.sort(
        key=lambda item: item[0],
        reverse=True
    )

    selected = [
        chunk for score, chunk in scored_chunks[:3]
        if score > 0
    ]

    if not selected:
        selected = chunks[:1]

    return "\n\n".join(selected)


# --------------------------------------------------
# DOUBT RESOLUTION
# --------------------------------------------------

def answer_question(question):

    context = get_relevant_context(question)

    if not context:
        return "No relevant information was found in the uploaded PDF."

    prompt = f"""
You are an academic doubt-resolution assistant.

Answer the student's question using ONLY the supplied study material.

Student's question:
{question}

Instructions:
- Explain in simple language.
- Keep the answer relevant.
- Use headings and points when useful.
- Do not invent information.
- If the answer is unavailable in the material, clearly say so.

Study material:
{context}
"""

    return ask_gemini(prompt)


# --------------------------------------------------
# QUIZ GENERATION
# --------------------------------------------------

def generate_quiz(context):

    prompt = f"""
You are an educational assessment assistant.

Create exactly 5 multiple-choice pre-assessment questions
using ONLY the supplied study material.

Each question must contain:
- A clear question.
- Four options labelled A, B, C and D.
- Exactly one correct answer.
- The correct option.
- The topic tested.
- A short explanation.

Return ONLY valid JSON in this format:

{{
  "questions": [
    {{
      "question": "Question text",
      "options": {{
        "A": "Option A",
        "B": "Option B",
        "C": "Option C",
        "D": "Option D"
      }},
      "answer": "A",
      "topic": "Topic name",
      "explanation": "Explanation"
    }}
  ]
}}

Study material:
{context}
"""

    result = ask_gemini(prompt)

    data = extract_json(result)

    if not isinstance(data, dict):
        return []

    questions = data.get("questions", [])

    if not isinstance(questions, list):
        return []

    valid_questions = []

    for question in questions:

        if not isinstance(question, dict):
            continue

        options = question.get("options", {})
        answer = question.get("answer", "")

        if (
            isinstance(options, dict)
            and all(k in options for k in ["A", "B", "C", "D"])
            and answer in ["A", "B", "C", "D"]
            and question.get("question")
        ):
            valid_questions.append(question)

    return valid_questions[:5]


# --------------------------------------------------
# SCORE CALCULATION
# --------------------------------------------------

def calculate_score(questions, answers):

    score = 0

    for index, question in enumerate(questions):

        if answers.get(str(index)) == question["answer"]:
            score += 1

    return score


# --------------------------------------------------
# WEAK TOPIC IDENTIFICATION
# --------------------------------------------------

def identify_weak_topics(questions, answers):

    weak_topics = []

    for index, question in enumerate(questions):

        if answers.get(str(index)) != question["answer"]:

            weak_topics.append(
                question.get("topic", "General")
            )

    return list(set(weak_topics))


# --------------------------------------------------
# MAIN APPLICATION
# --------------------------------------------------

st.title("📚 AI-Powered Smart Learning Platform")

st.subheader(
    "An Intelligent Study Assistant for Interactive Learning"
)

st.write(
    "Upload your academic PDF, assess your understanding "
    "and clear your doubts using AI."
)

st.info(
    "Designed for undergraduate engineering students "
    "across different branches."
)


# --------------------------------------------------
# SIDEBAR NAVIGATION
# --------------------------------------------------

st.sidebar.title("Navigation")

page = st.sidebar.radio(
    "Choose a feature:",
    [
        "Home",
        "Upload Study Material",
        "Ask Doubts",
        "Pre-Assessment"
    ]
)


# --------------------------------------------------
# HOME
# --------------------------------------------------

if page == "Home":

    st.header("Welcome to Smart Learning!")

    st.write("""
    Our platform helps engineering students learn
    using their own academic study materials.

    **Available Features:**

    - PDF study material upload
    - PDF text extraction
    - AI-powered doubt resolution
    - Pre-assessment quiz
    - Automatic score calculation
    - Weak-topic identification
    """)

    st.success(
        "Upload your subject PDF to get started!"
    )


# --------------------------------------------------
# UPLOAD STUDY MATERIAL
# --------------------------------------------------

elif page == "Upload Study Material":

    st.header("Upload Your Study Material")

    uploaded_file = st.file_uploader(
        "Choose a PDF file",
        type=["pdf"]
    )

    if uploaded_file:

        if st.button("Process PDF"):

            with st.spinner("Extracting PDF text..."):

                try:

                    extracted_text = extract_pdf_text(
                        uploaded_file
                    )

                    if not extracted_text.strip():

                        st.error(
                            "No readable text found. "
                            "The PDF may be scanned or image-based."
                        )

                    else:

                        st.session_state.pdf_text = extracted_text

                        st.session_state.file_name = uploaded_file.name

                        st.session_state.chunks = split_into_chunks(
                            extracted_text
                        )

                        st.session_state.pre_quiz = []
                        st.session_state.pre_score = None
                        st.session_state.weak_topics = []

                        st.success("PDF processed successfully!")

                        st.write(
                            f"**File:** {uploaded_file.name}"
                        )

                        st.write(
                            f"**Pages:** {len(PdfReader(uploaded_file).pages)}"
                        )

                        st.write(
                            f"**Extracted characters:** {len(extracted_text)}"
                        )

                except Exception as error:

                    st.error(
                        f"PDF processing failed: {error}"
                    )

    if st.session_state.pdf_text:

        st.success(
            f"Currently loaded: {st.session_state.file_name}"
        )


# --------------------------------------------------
# ASK DOUBTS
# --------------------------------------------------

elif page == "Ask Doubts":

    st.header("Ask Your Doubts")

    if not st.session_state.pdf_text:

        st.warning("Please upload a PDF first.")

    else:

        question = st.text_area(
            "Enter your question about the uploaded material:"
        )

        if st.button("Get Answer"):

            if question.strip():

                with st.spinner("Finding your answer..."):

                    answer = answer_question(question)

                    if answer:
                        st.markdown("### AI Explanation")
                        st.write(answer)


# --------------------------------------------------
# PRE-ASSESSMENT
# --------------------------------------------------

elif page == "Pre-Assessment":

    st.header("Pre-Assessment Quiz")

    if not st.session_state.pdf_text:

        st.warning("Please upload a PDF first.")

    else:

        st.write(
            "Answer these questions to check your initial "
            "understanding of the uploaded material."
        )

        if st.button("Generate Pre-Assessment Quiz"):

            with st.spinner("Generating questions..."):

                context = "\n\n".join(
                    st.session_state.chunks[:3]
                )

                st.session_state.pre_quiz = generate_quiz(
                    context
                )

                st.session_state.pre_score = None

                st.session_state.weak_topics = []

        questions = st.session_state.pre_quiz

        if questions:

            with st.form("pre_assessment_form"):

                answers = {}

                for index, question in enumerate(questions):

                    st.markdown(
                        f"### Question {index + 1}: "
                        f"{question['question']}"
                    )

                    selected = st.radio(
                        "Select your answer:",
                        options=["A", "B", "C", "D"],
                        format_func=lambda option, q=question:
                            f"{option}. {q['options'][option]}",
                        key=f"pre_question_{index}"
                    )

                    answers[str(index)] = selected

                    st.divider()

                submitted = st.form_submit_button(
                    "Submit Quiz"
                )

            if submitted:

                score = calculate_score(
                    questions,
                    answers
                )

                st.session_state.pre_score = score

                st.session_state.weak_topics = identify_weak_topics(
                    questions,
                    answers
                )

                st.success(
                    f"Your score: {score}/{len(questions)}"
                )

                for index, question in enumerate(questions):

                    selected = answers[str(index)]
                    correct = question["answer"]

                    if selected == correct:

                        st.success(
                            f"Question {index + 1}: Correct"
                        )

                    else:

                        st.error(
                            f"Question {index + 1}: "
                            f"Correct answer is {correct}"
                        )

                    st.write(
                        question.get("explanation", "")
                    )

                if st.session_state.weak_topics:

                    st.subheader("Topics to Review")

                    for topic in st.session_state.weak_topics:
                        st.write(f"- {topic}")

                else:

                    st.success(
                        "You answered all questions correctly!"
                    )


# --------------------------------------------------
# FOOTER
# --------------------------------------------------

st.sidebar.divider()

st.sidebar.write("**TECHTRIO**")

st.sidebar.write(
    "AI for Education & Smart Learning"
)

st.sidebar.caption(
    "AI-Powered Smart Learning Platform | 2026"
)