"""Curated static CDC/NIDDK/ADA/WHO health education corpus and deterministic RAG retriever."""

from __future__ import annotations

import math
import re
from dataclasses import dataclass

from app.schemas.auth import PathwayLiteral
from app.schemas.coach import CitationOut

_TOKEN_RE = re.compile(r"[a-z0-9]+")


@dataclass(frozen=True)
class KnowledgeDocument:
    """Verified static educational snippet from public-health guidance."""

    source_id: str
    title: str
    url: str
    topics: tuple[str, ...]
    pathways: tuple[PathwayLiteral, ...]
    snippet: str


STATIC_KNOWLEDGE_CORPUS: tuple[KnowledgeDocument, ...] = (
    KnowledgeDocument(
        source_id="cdc_prediabetes_testing",
        title="CDC Diabetes Testing & Diagnosis Overview",
        url="https://www.cdc.gov/diabetes/diabetes-testing/index.html",
        topics=(
            "hba1c",
            "glucose",
            "testing",
            "screening",
            "prediabetes",
            "diagnosis",
            "lab",
            "unsure",
            "result",
        ),
        pathways=(
            "adult_assessment",
            "status_clarification_educational",
            "prediabetes_support",
        ),
        snippet=(
            "Survey questionnaires or screening indicators cannot diagnose prediabetes or diabetes. "
            "Healthcare clinicians confirm glycemic status using standardized laboratory blood tests: "
            "HbA1c (average blood sugar over 2-3 months), fasting plasma glucose (FPG), or an oral "
            "glucose tolerance test (OGTT). Discussing appropriate lab testing with a clinician is "
            "the definitive way to clarify diabetes status."
        ),
    ),
    KnowledgeDocument(
        source_id="cdc_prevent_type2",
        title="CDC Preventing Type 2 Diabetes & Lifestyle Change",
        url="https://www.cdc.gov/diabetes/prevention-type-2/index.html",
        topics=(
            "prevention",
            "lifestyle",
            "weight",
            "bmi",
            "exercise",
            "walking",
            "diet",
            "habits",
            "prediabetes",
        ),
        pathways=("adult_assessment", "prediabetes_support", "status_clarification_educational"),
        snippet=(
            "Evidence-based lifestyle programs focus on gradual, sustainable changes: accumulating at "
            "least 150 minutes of moderate physical activity per week (such as brisk walking), building "
            "balanced meals rich in non-starchy vegetables, fiber, and whole foods, and working with a "
            "clinician on realistic weight and blood-sugar goals."
        ),
    ),
    KnowledgeDocument(
        source_id="niddk_prediabetes_overview",
        title="NIDDK Insulin Resistance & Prediabetes Information",
        url="https://www.niddk.nih.gov/health-information/diabetes/overview/what-is-diabetes/prediabetes-insulin-resistance",
        topics=("prediabetes", "insulin", "resistance", "risk", "lifestyle", "sleep", "stress", "genhlth"),
        pathways=("adult_assessment", "prediabetes_support", "status_clarification_educational"),
        snippet=(
            "Prediabetes means blood glucose levels are higher than typical but below the clinical "
            "threshold for Type 2 diabetes. Many people with prediabetes feel no symptoms. Regular "
            "physical activity helps muscles use glucose more effectively, and follow-up monitoring "
            "with a primary care clinician helps track changes over time."
        ),
    ),
    KnowledgeDocument(
        source_id="ada_nutrition_activity",
        title="ADA Nutrition & Physical Activity Standards for Metabolic Health",
        url="https://diabetes.org/health-wellness/fitness",
        topics=(
            "food",
            "fruits",
            "veggies",
            "vegetables",
            "nutrition",
            "meal",
            "sugar",
            "fiber",
            "activity",
            "exercise",
            "sitting",
        ),
        pathways=(
            "adult_assessment",
            "status_clarification_educational",
            "prediabetes_support",
            "diagnosed_support",
        ),
        snippet=(
            "Balanced nutrition emphasizes non-starchy vegetables, whole fruits, lean proteins, legumes, "
            "and whole grains while limiting sugar-sweetened beverages and ultra-processed foods. "
            "Combining regular aerobic movement with resistance exercise and breaking up prolonged sitting "
            "supports cardiovascular and metabolic health."
        ),
    ),
    KnowledgeDocument(
        source_id="cdc_blood_pressure_lipids",
        title="CDC Heart Health, Blood Pressure, Cholesterol & Tobacco Guidance",
        url="https://www.cdc.gov/heart-disease/about/index.html",
        topics=(
            "highbp",
            "blood",
            "pressure",
            "cholesterol",
            "highchol",
            "heart",
            "stroke",
            "smoker",
            "smoking",
            "alcohol",
        ),
        pathways=("adult_assessment", "prediabetes_support", "diagnosed_support"),
        snippet=(
            "High blood pressure, elevated blood cholesterol, and cigarette smoking frequently co-occur "
            "with elevated cardiometabolic burden and strongly influence health risk profiles. Routine "
            "checkups, tobacco cessation support, reduced sodium intake, and clinician-guided "
            "cardiovascular care support overall wellness."
        ),
    ),
    KnowledgeDocument(
        source_id="cdc_living_with_diabetes",
        title="CDC Living With Diabetes & Routine Care Standards",
        url="https://www.cdc.gov/diabetes/living-with/index.html",
        topics=(
            "diagnosed",
            "type2",
            "type1",
            "gestational",
            "management",
            "dsmes",
            "care",
            "checkup",
            "medication",
            "a1c",
        ),
        pathways=("diagnosed_support",),
        snippet=(
            "People already diagnosed with diabetes benefit from ongoing partnership with their care "
            "team, Diabetes Self-Management Education and Support (DSMES), scheduled HbA1c, eye, foot, "
            "and kidney screenings, and balanced everyday nutrition and activity tailored to personal "
            "medical guidance. Never change prescribed medications without consulting your clinician."
        ),
    ),
    KnowledgeDocument(
        source_id="cdc_youth_guardian_support",
        title="CDC Healthy Habits for Youth & Families",
        url="https://www.cdc.gov/healthy-weight-growth/about/index.html",
        topics=(
            "child",
            "teen",
            "youth",
            "adolescent",
            "pediatric",
            "guardian",
            "parent",
            "family",
            "school",
            "under18",
        ),
        pathways=("pediatric_blocked",),
        snippet=(
            "Children and adolescents require pediatric care standards distinct from adult survey models. "
            "Family-centered healthy eating, at least 60 minutes of daily age-appropriate physical play "
            "or sports, supportive sleep schedules, and regular checkups with a pediatrician or guardian "
            "are recommended. Adult statistical models must not be applied to youth under 18."
        ),
    ),
    KnowledgeDocument(
        source_id="cdc_sleep_and_stress",
        title="CDC Sleep Health & Metabolic Wellness Overview",
        url="https://www.cdc.gov/sleep/about/index.html",
        topics=("sleep", "insomnia", "rest", "fatigue", "stress", "circadian", "routine", "habits"),
        pathways=(
            "adult_assessment",
            "status_clarification_educational",
            "prediabetes_support",
            "diagnosed_support",
        ),
        snippet=(
            "Consistent, sufficient sleep (typically 7 or more hours per night for most adults) supports "
            "healthy hormone regulation, insulin sensitivity, and daily energy for physical activity. "
            "Establishing regular bedtimes, limiting screens late at night, and discussing persistent "
            "sleep disruption or daytime fatigue with a clinician complements nutrition and exercise habits."
        ),
    ),
    KnowledgeDocument(
        source_id="who_diabetes_fact_sheet",
        title="WHO Diabetes Key Facts & Public Health Prevention",
        url="https://www.who.int/news-room/fact-sheets/detail/diabetes",
        topics=(
            "who",
            "diabetes",
            "overview",
            "prevention",
            "tobacco",
            "diet",
            "physical",
            "activity",
            "emergency",
            "symptoms",
        ),
        pathways=(
            "adult_assessment",
            "status_clarification_educational",
            "prediabetes_support",
            "diagnosed_support",
            "pediatric_blocked",
        ),
        snippet=(
            "Healthy eating, regular physical activity, avoiding tobacco use, and timely primary care "
            "evaluation are foundational public-health strategies. Urgent symptoms such as chest pain, "
            "severe shortness of breath, confusion, or severe hyperglycemia require immediate emergency "
            "medical attention rather than digital self-help."
        ),
    ),
)


def _tokenize(text: str) -> list[str]:
    return _TOKEN_RE.findall(text.lower())


def retrieve_relevant_documents(
    *,
    query: str,
    pathway_mode: PathwayLiteral,
    top_shap_features: list[str] | None = None,
    top_k: int = 3,
) -> list[KnowledgeDocument]:
    """Deterministically rank static CDC/NIDDK/ADA/WHO documents by lexical + pathway relevance."""
    query_terms = set(_tokenize(query))
    if top_shap_features:
        query_terms.update(feat.lower() for feat in top_shap_features)

    scored: list[tuple[float, int, KnowledgeDocument]] = []
    for idx, doc in enumerate(STATIC_KNOWLEDGE_CORPUS):
        doc_tokens = set(_tokenize(f"{doc.title} {doc.snippet}"))
        topic_tokens = set(doc.topics)

        # Pathway alignment ensures youth/diagnosed/unsure users always receive cohort-matched docs
        pathway_boost = 4.0 if pathway_mode in doc.pathways else 0.0
        topic_overlap = sum(2.5 for t in query_terms if t in topic_tokens)
        body_overlap = sum(1.0 for t in query_terms if t in doc_tokens)
        norm = math.sqrt(max(1, len(doc_tokens)))
        score = pathway_boost + (topic_overlap + body_overlap) / norm
        scored.append((score, -idx, doc))

    scored.sort(key=lambda item: (item[0], item[1]), reverse=True)
    return [doc for _, _, doc in scored[: max(1, top_k)]]


def docs_to_citations(docs: list[KnowledgeDocument]) -> list[CitationOut]:
    """Serialize retrieved KnowledgeDocuments into outward API CitationOut models."""
    return [CitationOut(source_id=doc.source_id, title=doc.title, url=doc.url) for doc in docs]
