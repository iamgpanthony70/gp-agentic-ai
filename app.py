
import json
from datetime import datetime

import pandas as pd
import streamlit as st

from database import (
    init_db,
    save_assessment,
    get_assessments,
    get_assessment_by_id,
    get_metrics,
    delete_assessment,
    delete_all_assessments,
)

from agents import extract_text
from llm import generate_candidate_analysis


st.set_page_config(
    page_title="AI Recruitment Screening System",
    layout="wide",
)

init_db()


if "assessment_data" not in st.session_state:
    st.session_state.assessment_data = None


st.title("AI-Powered Recruitment Screening System")

st.caption(
    "Automated CV analysis, job matching, screening outcomes and recommendations"
)


with st.sidebar:
    st.header("AI Recruitment System")

    st.write(
        "The LLM evaluates candidate CV evidence against job requirements "
        "and generates structured screening reports."
    )

    page = st.radio(
        "Navigation",
        [
            "Assess a candidate",
            "Assessment history",
            "Recruitment analytics",
            "AI methodology",
        ],
    )


# =========================================================
# 1. ASSESS A CANDIDATE
# =========================================================

if page == "Assess a candidate":

    st.subheader("Job requirements")

    col1, col2 = st.columns(2)

    with col1:
        job_title = st.text_input(
            "Job title",
            "Junior Python Developer",
        )

        company = st.text_input(
            "Company / organisation",
            "Organisation",
        )

    with col2:
        required_qualification = st.text_input(
            "Required qualification",
            "BSc Computer Science",
        )

        min_years = st.number_input(
            "Minimum relevant experience (years)",
            min_value=0,
            max_value=50,
            value=1,
        )

    required_skills_text = st.text_area(
        "Essential skills",
        "Python, SQL, data analysis",
    )

    preferred_skills_text = st.text_area(
        "Preferred skills",
        "Pandas, Streamlit, Git",
    )

    st.divider()

    st.subheader("Candidate CV")

    candidate_name = st.text_input("Candidate name")

    uploaded_cv = st.file_uploader(
        "Upload CV (PDF, DOCX or TXT)",
        type=["pdf", "docx", "txt"],
    )

    manual_cv = st.text_area(
        "Or paste CV text",
        height=180,
        placeholder="Paste the candidate's CV text here...",
    )

    if st.button(
        "Run Screening",
        type="primary",
        use_container_width=True,
    ):

        if not candidate_name.strip():
            st.error("Enter the candidate's name.")

        elif not uploaded_cv and not manual_cv.strip():
            st.error("Upload a CV or paste the CV text.")

        elif not job_title.strip():
            st.error("Enter the job title.")

        else:

            try:

                with st.spinner(
                    "AI is analysing the CV and generating the recruitment assessment..."
                ):

                    cv_text = (
                        extract_text(uploaded_cv)
                        if uploaded_cv
                        else manual_cv
                    )

                    if not cv_text or not cv_text.strip():
                        raise ValueError(
                            "No readable text was found in the CV."
                        )

                    job = {
                        "title": job_title.strip(),
                        "company": company.strip(),
                        "qualification": required_qualification.strip(),
                        "min_years": int(min_years),

                        "required_skills": [
                            x.strip()
                            for x in required_skills_text.split(",")
                            if x.strip()
                        ],

                        "preferred_skills": [
                            x.strip()
                            for x in preferred_skills_text.split(",")
                            if x.strip()
                        ],
                    }

                    # Generate complete LLM assessment
                    analysis = generate_candidate_analysis(
                        cv_text=cv_text,
                        job=job,
                        candidate_name=candidate_name.strip(),
                    )

                    # Validate essential LLM output
                    if not isinstance(analysis, dict):
                        raise ValueError(
                            "The AI returned an invalid assessment format."
                        )

                    if "fit_score" not in analysis:
                        raise ValueError(
                            "The AI assessment did not return a fit score."
                        )

                    # Save the COMPLETE assessment to SQLite
                    save_assessment(
                        candidate_name.strip(),
                        job_title.strip(),
                        analysis,
                    )

                    assessment_time = datetime.now().strftime(
                        "%Y-%m-%d %H:%M:%S"
                    )

                    st.session_state.assessment_data = {
                        "candidate_name": candidate_name.strip(),
                        "job": job,
                        "analysis": analysis,
                        "assessed_at": assessment_time,
                    }

                st.success(
                    "AI screening completed. The full assessment has been saved."
                )

            except Exception as exc:

                st.error(f"AI screening failed: {exc}")


    # =====================================================
    # DISPLAY CURRENT ASSESSMENT
    # =====================================================

    data = st.session_state.assessment_data

    if data:

        result = data["analysis"]

        st.divider()

        st.subheader("AI screening outcome")

        st.write(
            f"**Candidate:** {data['candidate_name']}  |  "
            f"**Role:** {data['job']['title']}"
        )

        a, b, c = st.columns(3)

        score = max(
            0,
            min(100, int(result.get("fit_score", 0)))
        )

        a.metric("Job-fit score", f"{score}/100")

        b.metric(
            "Fit classification",
            result.get("fit_category", "Not provided"),
        )

        c.metric(
            "AI confidence",
            result.get("confidence", "Not provided"),
        )

        st.progress(score / 100)

        st.markdown("### Screening recommendation")

        st.subheader(
            result.get(
                "screening_decision",
                "Further Assessment",
            )
        )

        st.write(
            result.get(
                "decision_rationale",
                "No decision rationale was returned.",
            )
        )

        st.markdown("### Candidate overview")

        st.write(
            result.get(
                "candidate_overview",
                "No overview returned.",
            )
        )

        # Job criteria assessment
        st.markdown("### Job criteria assessment")

        criteria = result.get("criteria_assessment", [])

        if criteria:

            criteria_df = pd.DataFrame(criteria)

            st.dataframe(
                criteria_df,
                use_container_width=True,
                hide_index=True,
            )

        else:

            st.info("No criteria breakdown was returned.")

        # Strengths and gaps
        left, right = st.columns(2)

        with left:

            st.markdown("### Candidate strengths")

            for item in result.get("strengths", []):
                st.write(f"• {item}")

            if not result.get("strengths"):
                st.write("No specific strengths identified.")

        with right:

            st.markdown("### Skills gaps / missing evidence")

            for item in result.get("skills_gaps", []):
                st.write(f"• {item}")

            if not result.get("skills_gaps"):
                st.write("No specific gaps identified.")

        # Experience
        st.markdown("### Experience assessment")

        st.write(
            result.get(
                "experience_assessment",
                "Not provided.",
            )
        )

        # Qualifications
        st.markdown("### Qualification assessment")

        st.write(
            result.get(
                "qualification_assessment",
                "Not provided.",
            )
        )

        # Recommended next steps
        st.markdown("### AI-recommended next steps")

        next_steps = result.get("recommended_next_steps", [])

        for item in next_steps:
            st.write(f"• {item}")

        if not next_steps:
            st.write("No next steps returned.")

        # Alternative roles
        alternative_roles = result.get(
            "alternative_role_suggestions",
            [],
        )

        if alternative_roles:

            st.markdown("### Alternative role suggestions")

            for item in alternative_roles:
                st.write(f"• {item}")

        # Risk flags
        risk_flags = result.get("risk_flags", [])

        if risk_flags:

            st.markdown("### Items requiring verification")

            for item in risk_flags:
                st.write(f"• {item}")

        # Evidence limitations
        limitations = result.get("evidence_limitations", [])

        if limitations:

            st.markdown("### Assessment evidence limitations")

            for item in limitations:
                st.write(f"• {item}")

        # Download complete assessment
        report = {
            "candidate": data["candidate_name"],
            "job": data["job"],
            "assessed_at": data["assessed_at"],
            "ai_assessment": result,
        }

        st.download_button(
            "Download full AI assessment (JSON)",

            data=json.dumps(
                report,
                indent=2,
                ensure_ascii=False,
            ),

            file_name=(
                f"{data['candidate_name'].replace(' ', '_')}"
                "_AI_assessment.json"
            ),

            mime="application/json",

            use_container_width=True,
        )


# =========================================================
# 2. ASSESSMENT HISTORY
# =========================================================


elif page == "Assessment history":

    st.subheader("Candidate screening history")

    rows = get_assessments()

    if rows:

        history_df = pd.DataFrame(
            rows,
            columns=[
                "ID",
                "Candidate",
                "Job title",
                "AI screening recommendation",
                "Job-fit score",
                "Created",
            ],
        )

        st.dataframe(
            history_df,
            use_container_width=True,
            hide_index=True,
        )

        st.divider()

        st.subheader("Assessment records")

        assessment_ids = [row[0] for row in rows]

        selected_id = st.selectbox(
            "Select assessment ID to delete",
            assessment_ids,
        )

        if st.button(
            "Delete selected assessment",
            type="primary",
        ):

            delete_assessment(selected_id)

            st.session_state.assessment_data = None

            if st.session_state.get("selected_assessment"):
                st.session_state.selected_assessment = None

            st.success(
                f"Assessment record #{selected_id} deleted successfully."
            )

            st.rerun()

        st.divider()

        st.subheader("Clear assessment history")

        confirm_delete = st.checkbox(
            "I understand that this will permanently delete all assessment records."
        )

        if st.button(
            "Delete all assessment records",
            type="secondary",
            disabled=not confirm_delete,
        ):

            delete_all_assessments()

            st.session_state.assessment_data = None
            st.session_state.selected_assessment = None

            st.success("All assessment records have been deleted.")

            st.rerun()

    else:

        st.info("No assessments have been saved yet.")



# =========================================================
# 3. RECRUITMENT ANALYTICS
# =========================================================

elif page == "Recruitment analytics":

    st.subheader("Recruitment Analytics")

    metrics = get_metrics()

    x, y, z = st.columns(3)

    x.metric(
        "Assessments completed",
        metrics["total"],
    )

    y.metric(
        "Distinct candidates",
        metrics["candidates"],
    )

    z.metric(
        "Average job-fit score",
        f"{metrics['average_match']}/100",
    )

    st.divider()

    col1, col2 = st.columns(2)

    with col1:

        st.markdown("### Assessments by job role")

        if metrics["by_job"]:

            chart_df = pd.DataFrame(
                metrics["by_job"],
                columns=["Job title", "Assessments"],
            ).set_index("Job title")

            st.bar_chart(chart_df)

        else:

            st.info("No job assessment data available.")

    with col2:

        st.markdown("### Screening recommendations")

        if metrics.get("by_recommendation"):

            recommendation_df = pd.DataFrame(
                metrics["by_recommendation"],
                columns=["Recommendation", "Candidates"],
            ).set_index("Recommendation")

            st.bar_chart(recommendation_df)

        else:

            st.info("No recommendation data available.")


# =========================================================
# 4. AI METHODOLOGY
# =========================================================

else:

    st.subheader("How the AI screening engine works")

    st.markdown(
        """
        ### 1. CV extraction

        The system extracts candidate information from uploaded
        PDF, DOCX or TXT documents.

        ### 2. Evidence analysis

        The LLM identifies documented skills, qualifications,
        experience and professional achievements.

        ### 3. Job matching

        Candidate evidence is compared against essential and
        preferred job requirements.

        ### 4. AI scoring

        The model generates a job-fit score from 0 to 100
        and assigns a candidate fit classification.

        ### 5. Automated screening recommendation

        The LLM recommends whether the candidate should proceed
        to interview, undergo further assessment or not be
        recommended for interview.

        ### 6. Detailed AI reporting

        The application stores the complete assessment,
        including strengths, skills gaps, experience evaluation,
        qualification evaluation and recommended next steps.

        ### 7. Recruitment analytics

        Historical assessments are used to generate recruitment
        statistics and screening insights.

        ---

        **Assessment integrity**

        The job-fit score represents the model's assessment of
        CV evidence against the supplied requirements. It is not
        a statistically validated probability of job performance.

        The system should be tested for accuracy and fairness
        against job-related outcomes before its recommendations
        are used in operational recruitment.
        """
    )
