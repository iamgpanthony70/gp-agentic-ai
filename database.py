
import sqlite3
import json
from pathlib import Path
from datetime import datetime

DB_PATH = Path(__file__).parent / "rdss.db"


def connect():
    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row
    return con


def init_db():
    """Create the assessments table and upgrade existing databases."""

    with connect() as con:
        con.execute("""
            CREATE TABLE IF NOT EXISTS assessments (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                candidate_name TEXT NOT NULL,
                job_title TEXT NOT NULL,
                recommendation TEXT NOT NULL,
                match_percentage INTEGER NOT NULL,
                created_at TEXT NOT NULL,

                fit_category TEXT,
                candidate_overview TEXT,
                fit_rationale TEXT,
                confidence TEXT,
                strengths TEXT,
                skills_gaps TEXT,
                experience_assessment TEXT,
                qualification_assessment TEXT,
                interview_questions TEXT,
                recruiter_recommendations TEXT,
                evidence_limitations TEXT,
                human_review_required INTEGER,
                full_analysis TEXT
            )
        """)

        # Safely add new columns to existing databases.
        existing_columns = {
            row["name"]
            for row in con.execute("PRAGMA table_info(assessments)")
        }

        new_columns = {
            "fit_category": "TEXT",
            "candidate_overview": "TEXT",
            "fit_rationale": "TEXT",
            "confidence": "TEXT",
            "strengths": "TEXT",
            "skills_gaps": "TEXT",
            "experience_assessment": "TEXT",
            "qualification_assessment": "TEXT",
            "interview_questions": "TEXT",
            "recruiter_recommendations": "TEXT",
            "evidence_limitations": "TEXT",
            "human_review_required": "INTEGER",
            "full_analysis": "TEXT"
        }

        for column, data_type in new_columns.items():
            if column not in existing_columns:
                con.execute(
                    f"ALTER TABLE assessments ADD COLUMN {column} {data_type}"
                )


def save_assessment(candidate_name, job_title, result):
    """
    Save the complete AI assessment.

    Supports both the original database result format
    and the expanded LLM assessment format.
    """

    def serialize(value):
        if value is None:
            return None
        return json.dumps(value, ensure_ascii=False)

    recommendation = (
        result.get("screening_recommendation")
        or result.get("recommendation")
        or result.get("fit_category")
        or "Further Assessment"
    )

    match_percentage = result.get(
        "match_percentage",
        result.get("fit_score", 0)
    )

    with connect() as con:
        con.execute("""
            INSERT INTO assessments (
                candidate_name,
                job_title,
                recommendation,
                match_percentage,
                created_at,
                fit_category,
                candidate_overview,
                fit_rationale,
                confidence,
                strengths,
                skills_gaps,
                experience_assessment,
                qualification_assessment,
                interview_questions,
                recruiter_recommendations,
                evidence_limitations,
                human_review_required,
                full_analysis
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            candidate_name,
            job_title,
            recommendation,
            int(match_percentage),
            datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            result.get("fit_category"),
            result.get("candidate_overview"),
            result.get("fit_rationale"),
            result.get("confidence"),
            serialize(result.get("strengths")),
            serialize(result.get("skills_gaps")),
            serialize(result.get("experience_assessment")),
            serialize(result.get("qualification_assessment")),
            serialize(result.get("interview_questions")),
            serialize(result.get("recruiter_recommendations")),
            serialize(result.get("evidence_limitations")),
            int(bool(result.get("human_review_required", True))),
            serialize(result)
        ))


def get_assessments():
    """Return assessment history using the original six-column format."""

    with connect() as con:
        rows = con.execute("""
            SELECT id, candidate_name, job_title, recommendation,
                   match_percentage, created_at
            FROM assessments
            ORDER BY id DESC
        """).fetchall()

    return [tuple(row) for row in rows]


def get_assessment_by_id(assessment_id):
    """Retrieve a complete assessment using its ID."""

    with connect() as con:
        row = con.execute("""
            SELECT * FROM assessments WHERE id = ?
        """, (assessment_id,)).fetchone()

    if row is None:
        return None

    assessment = dict(row)

    json_columns = [
        "strengths",
        "skills_gaps",
        "experience_assessment",
        "qualification_assessment",
        "interview_questions",
        "recruiter_recommendations",
        "evidence_limitations",
        "full_analysis"
    ]

    for column in json_columns:
        if assessment.get(column):
            try:
                assessment[column] = json.loads(assessment[column])
            except (json.JSONDecodeError, TypeError):
                pass

    return assessment


def get_metrics():
    """Calculate recruitment dashboard statistics."""

    with connect() as con:
        total, candidates, avg = con.execute("""
            SELECT
                COUNT(*),
                COUNT(DISTINCT candidate_name),
                COALESCE(ROUND(AVG(match_percentage)), 0)
            FROM assessments
        """).fetchone()

        by_job = con.execute("""
            SELECT job_title, COUNT(*)
            FROM assessments
            GROUP BY job_title
            ORDER BY COUNT(*) DESC
        """).fetchall()

        by_recommendation = con.execute("""
            SELECT recommendation, COUNT(*)
            FROM assessments
            GROUP BY recommendation
            ORDER BY COUNT(*) DESC
        """).fetchall()

    return {
        "total": total,
        "candidates": candidates,
        "average_match": int(avg),
        "by_job": [tuple(row) for row in by_job],
        "by_recommendation": [tuple(row) for row in by_recommendation]
    }

def delete_assessment(assessment_id):
    """Delete an individual assessment record."""

    with connect() as con:
        con.execute(
            "DELETE FROM assessments WHERE id = ?",
            (assessment_id,)
        )


def delete_all_assessments():
    """Delete all assessment records and reset ID numbering."""

    with connect() as con:
        con.execute("DELETE FROM assessments")
        con.execute(
            "DELETE FROM sqlite_sequence WHERE name = 'assessments'"
        )