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