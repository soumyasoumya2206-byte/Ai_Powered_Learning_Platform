import os
import json
import re
import streamlit as st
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
    "post_quiz": [],
    "post_score": None,
    "weak_topics": [],
    "chat_history": [],
    "flashcards": []
}

for key, value in defaults.items():
    if key not in st.session_state:
        st.session_state[key] = value

# --------------------------------------------------
# GEMINI CONNECTION
# --------------------------------------------------

def get_gemini_client():
    api_key = os.getenv("GEMINI_API_KEY")

    if not api_key:
        try:
            api_key = st.secrets["GEMINI_API_KEY"]
        except Exception:
            api_key = None

    if not api_key:
        st.error("Gemini API key is missing. Configure GEMINI_API_KEY.")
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


def extract_json(text):
    if not text:
        return None

    text = text.strip()
    text = re.sub(r"```json|```", "", text).strip()

    try:
        return json.loads(text)
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}|\[.*\]", text, re.DOTALL)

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


def split_into_chunks(text, chunk_size=MAX_CHUNK_CHARS):
    chunks = []

    for start in range(0, len(text), chunk_size):
        chunks.append(text[start:start + chunk_size])

    return chunks


def get_relevant_context(question, max_chunks=3):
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

        score = len(question_words.intersection(chunk_words))
        scored_chunks.append((score, chunk))

    scored_chunks.sort(
        key=lambda item: item[0],
        reverse=True
    )

    selected = [
        chunk for score, chunk in scored_chunks[:max_chunks]
        if score > 0
    ]

    if not selected:
        selected = chunks[:1]

    return "\n\n".join(selected)


# --------------------------------------------------
# QUIZ GENERATION
# --------------------------------------------------

def generate_quiz(context, quiz_type):
    prompt = f"""
You are an educational assessment assistant.

Create a {quiz_type} quiz using ONLY the supplied study material.

Generate exactly 5 multiple-choice questions.

Each question must have:
- A clear question.
- Four options labelled A, B, C and D.
- Exactly one correct answer.
- The correct option value.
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


def calculate_score(questions, answers):
    score = 0

    for index, question in enumerate(questions):
        if answers.get(str(index)) == question["answer"]:
            score += 1

    return score


def show_quiz(questions, quiz_name, score_key):
    if not questions:
        st.warning("No quiz questions are available.")
        return

    with st.form(quiz_name):
        answers = {}

        for index, question in enumerate(questions):
            st.markdown(
                f"### Question {index + 1}: {question['question']}"
            )

            selected = st.radio(
                "Select your answer:",
                options=["A", "B", "C", "D"],
                format_func=lambda option, q=question:
                    f"{option}. {q['options'][option]}",
                key=f"{quiz_name}_{index}"
            )

            answers[str(index)] = selected
            st.divider()

        submitted = st.form_submit_button("Submit Quiz")

    if submitted:
        score = calculate_score(questions, answers)
        st.session_state[score_key] = score

        st.success(f"Your score: {score}/5")

        for index, question in enumerate(questions):
            selected = answers[str(index)]
            correct = question["answer"]

            if selected == correct:
                st.success(f"Question {index + 1}: Correct")
            else:
                st.error(
                    f"Question {index + 1}: Correct answer is {correct}"
                )

            st.write(question.get("explanation", ""))


# --------------------------------------------------
# WEAK TOPIC IDENTIFICATION
# --------------------------------------------------

def identify_weak_topics(questions, answers):
    weak_topics = []

    for index, question in enumerate(questions):
        if answers.get(str(index)) != question["answer"]:
            weak_topics.append(question.get("topic", "General"))

    return list(set(weak_topics))


# --------------------------------------------------
# PERSONALIZED EXPLANATIONS
# --------------------------------------------------

def generate_personalized_explanation(topic, style):
    context = get_relevant_context(topic)

    if not context:
        return "No relevant content was found in the uploaded material."

    prompt = f"""
You are a personalised learning assistant.

Explain the following topic using ONLY the study material.

Topic: {topic}

Student's preferred explanation style: {style}

Give:
1. A clear explanation.
2. Important points.
3. A simple example if supported by the material.
4. A short summary.

If the material does not contain enough information,
clearly say so instead of inventing facts.

Study material:
{context}
"""

    return ask_gemini(prompt)


# --------------------------------------------------
# DOUBT RESOLUTION
# --------------------------------------------------

def answer_question(question):
    context = get_relevant_context(question)

    if not context:
        return "The uploaded material does not contain enough relevant information."

    prompt = f"""
You are an academic doubt-resolution assistant.

Answer the student's question using ONLY the supplied study material.

Student's question:
{question}

Instructions:
- Explain in simple language.
- Keep the answer relevant to the question.
- Use headings and points when useful.
- Do not invent information.
- If the answer is not available in the material, say so.

Study material:
{context}
"""

    return ask_gemini(prompt)


# --------------------------------------------------
# FLASHCARD GENERATION
# --------------------------------------------------

def generate_flashcards(context):
    prompt = f"""
    You are an educational AI assistant.

    Create exactly 10 useful flashcards using the study material below.

    IMPORTANT INSTRUCTIONS:

    1. Each flashcard must contain one clear question.
    2. Provide a proper, meaningful answer for every question.
    3. For questions requiring explanations, provide 2 to 4
       complete sentences.
    4. Do not give one-word answers when an explanation is needed.
    5. For questions asking for a name, term, formula or abbreviation,
       a short answer is acceptable.
    6. Use simple academic language.
    7. Cover different important concepts from the study material.
    8. Do not repeat questions.
    9. Do not add information that is not supported by the study material.

    Return ONLY valid JSON in this format:

    {{
        "flashcards": [
            {{
                "question": "What is ...?",
                "answer": "A meaningful explanation..."
            }}
        ]
    }}

    Study Material:
    {context}
    """

    try:
        response = ask_gemini(prompt)

        data = extract_json(response)

        if isinstance(data, dict):
            cards = data.get("flashcards", [])

        elif isinstance(data, list):
            cards = data

        else:
            return []

        valid_cards = []

        for card in cards:
            if not isinstance(card, dict):
                continue

            question = str(card.get("question", "")).strip()
            answer = str(card.get("answer", "")).strip()

            if question and answer:
                valid_cards.append({
                    "question": question,
                    "answer": answer
                })

        return valid_cards[:10]

    except Exception as e:
        st.error(f"Unable to generate flashcards: {e}")
        return []

# --------------------------------------------------
# MAIN APPLICATION
# --------------------------------------------------

st.title("📚 AI-Powered Smart Learning Platform")

st.subheader(
    "An Intelligent Study Assistant for Interactive Learning"
)

st.write(
    "Upload your academic PDF, assess your understanding, "
    "clear doubts and revise using AI-generated flashcards."
)

st.info(
    "Designed for undergraduate engineering students "
    "across different branches."
)

# --------------------------------------------------
# SIDEBAR
# --------------------------------------------------

st.sidebar.title("Navigation")

page = st.sidebar.radio(
    "Choose a feature:",
    [
        "Home",
        "Upload Study Material",
        "Pre-Assessment",
        "Personalized Learning",
        "Ask Doubts",
        "Post-Assessment",
        "Learning Progress",
        "Flashcards"
    ]
)

# --------------------------------------------------
# HOME
# --------------------------------------------------

if page == "Home":

    st.header("Welcome to Smart Learning!")

    st.write("""
    Our platform helps engineering students learn
    through their own academic study materials.

    **Main Features:**

    - PDF study material upload
    - Pre-assessment quiz
    - Weak-topic identification
    - Personalised explanations
    - AI-powered doubt resolution
    - Post-assessment quiz
    - Score comparison and feedback
    - Automatic Q&A flashcards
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
                    extracted_text = extract_pdf_text(uploaded_file)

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

                        # Reset assessment data for the new PDF
                        st.session_state.pre_quiz = []
                        st.session_state.pre_score = None
                        st.session_state.post_quiz = []
                        st.session_state.post_score = None
                        st.session_state.weak_topics = []
                        st.session_state.flashcards = []

                        st.success("PDF processed successfully!")

                        st.write(
                            f"**File:** {uploaded_file.name}"
                        )

                        st.write(
                            f"**Pages:** {len(PdfReader(uploaded_file).pages)}"
                        )

                        st.write(
                            f"**Text length:** {len(extracted_text)} characters"
                        )

                except Exception as error:
                    st.error(f"PDF processing failed: {error}")

    if st.session_state.pdf_text:
        st.success(
            f"Currently loaded: {st.session_state.file_name}"
        )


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
                    context,
                    "pre-assessment"
                )

                st.session_state.pre_score = None

        if st.session_state.pre_quiz:
            show_quiz(
                st.session_state.pre_quiz,
                "pre_assessment_form",
                "pre_score"
            )

            if st.session_state.pre_score is not None:
                answers = {
                    str(i): st.session_state.get(
                        f"pre_assessment_form_{i}"
                    )
                    for i in range(len(st.session_state.pre_quiz))
                }

                st.session_state.weak_topics = identify_weak_topics(
                    st.session_state.pre_quiz,
                    answers
                )

                if st.session_state.weak_topics:
                    st.info(
                        "Topics to review: "
                        + ", ".join(st.session_state.weak_topics)
                    )


# --------------------------------------------------
# PERSONALIZED LEARNING
# --------------------------------------------------

elif page == "Personalized Learning":

    st.header("Personalized Learning")

    if not st.session_state.pdf_text:
        st.warning("Please upload a PDF first.")

    else:
        st.write(
            "Choose a topic to receive an explanation "
            "based on your uploaded material."
        )

        topic = st.text_input("Enter the topic")

        style = st.selectbox(
            "Choose explanation style:",
            [
                "Simple explanation",
                "Detailed explanation",
                "Exam-oriented answer"
            ]
        )

        if st.button("Generate Explanation"):

            if topic.strip():

                with st.spinner("Preparing your explanation..."):

                    explanation = generate_personalized_explanation(
                        topic,
                        style
                    )

                    if explanation:
                        st.markdown(explanation)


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

                        st.session_state.chat_history.append({
                            "question": question,
                            "answer": answer
                        })

        if st.session_state.chat_history:

            st.divider()
            st.subheader("Previous Questions")

            for item in reversed(
                st.session_state.chat_history
            ):
                st.markdown(
                    f"**Question:** {item['question']}"
                )
                st.write(item["answer"])
                st.divider()


# --------------------------------------------------
# POST-ASSESSMENT
# --------------------------------------------------

elif page == "Post-Assessment":

    st.header("Post-Assessment Quiz")

    if not st.session_state.pdf_text:
        st.warning("Please upload a PDF first.")

    elif st.session_state.pre_score is None:
        st.warning(
            "Complete the pre-assessment before taking "
            "the post-assessment."
        )

    else:
        st.write(
            "Test your understanding after studying "
            "the explanations."
        )

        if st.button("Generate Post-Assessment Quiz"):

            with st.spinner("Generating post-assessment..."):

                context = "\n\n".join(
                    st.session_state.chunks[:3]
                )

                st.session_state.post_quiz = generate_quiz(
                    context,
                    "post-assessment"
                )

                st.session_state.post_score = None

        if st.session_state.post_quiz:
            show_quiz(
                st.session_state.post_quiz,
                "post_assessment_form",
                "post_score"
            )


# --------------------------------------------------
# LEARNING PROGRESS
# --------------------------------------------------

elif page == "Learning Progress":

    st.header("Learning Progress and Feedback")

    pre_score = st.session_state.pre_score
    post_score = st.session_state.post_score

    if pre_score is None:
        st.warning(
            "Complete the pre-assessment to view your progress."
        )

    else:
        st.metric(
            "Pre-Assessment Score",
            f"{pre_score}/5"
        )

        if post_score is None:
            st.info(
                "Complete the post-assessment to compare your scores."
            )

        else:
            st.metric(
                "Post-Assessment Score",
                f"{post_score}/5",
                delta=f"{post_score - pre_score} marks"
            )

            difference = post_score - pre_score

            if difference > 0:
                st.success(
                    f"Your score increased by {difference} marks."
                )

            elif difference == 0:
                st.info(
                    "Your scores are the same. Continue practising "
                    "to strengthen your understanding."
                )

            else:
                st.warning(
                    f"Your post-assessment score is "
                    f"{abs(difference)} marks lower."
                )
                st.subheader("Learning Feedback")

            if st.session_state.weak_topics:
                st.write("Topics identified for revision:")

                for topic in st.session_state.weak_topics:
                    st.write(f"- {topic}")

            st.write(
                "Review the topics you found difficult and "
                "practise them again."
            )

            st.caption(
                "Quiz scores indicate performance on these questions "
                "only; they are not a complete measure of your knowledge."
            )


# --------------------------------------------------
# FLASHCARDS
# --------------------------------------------------

elif page == "Flashcards":

    st.header("AI-Generated Flashcards")

    if not st.session_state.pdf_text:
        st.warning("Please upload a PDF first.")

    else:

        if st.button("Generate Flashcards"):

            with st.spinner("Creating flashcards..."):

                context = "\n\n".join(
                    st.session_state.chunks[:3]
                )

                st.session_state.flashcards = generate_flashcards(
                    context
                )

        if st.session_state.flashcards:

            st.write(
                "Try answering each question before revealing its answer."
            )

            for index, card in enumerate(
                st.session_state.flashcards
            ):

                with st.expander(
                    f"Flashcard {index + 1}: {card['question']}"
                ):

                    st.markdown("**Answer:**")
                    st.write(card["answer"])


# --------------------------------------------------
# FOOTER
# --------------------------------------------------

st.sidebar.divider()

st.sidebar.write("**TECHTRIO**")
st.sidebar.write("AI for Education & Smart Learning")
st.sidebar.caption(
    "AI-Powered Smart Learning Platform | 2026"
)