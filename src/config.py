from pathlib import Path

# Paths
project_root = Path(__file__).resolve().parent.parent 
data_raw = project_root / "data" / "raw"
data_processed = project_root / "data" / "processed"
chroma = project_root / "chroma_db"
raw_excel = data_raw / "AbbVie AI Data Collection (1).xlsx"
sheet_twitter = "Twitter"
sheet_press = "Press releases"

# Models
    # Smart model
model_choice_a = "claude-sonnet-5-5" 

    # Cheap model
model_choice_b = "claude-haiku-5-5"

# Key decisions
embedding = "BAAI/bge-small-en-v1.5"
chunk_size = 1000
chunk_overlap = 200
collection_name = "abbvie_posts"

#Label definitions (used by Claude re-tagging, the answer key, and the agent)
topic_definitions = {
    "company announcement": "Concrete corporate news announced for the first time: acquisitions, "
                            "major investments, rankings or awards, new programmes or facilities. "
                            "Only for real news not for features, stories or campaigns. "
                            "Use alongside a more specific topic.",
    "conferences & outreach": "AbbVie presenting at, attending or hosting a medical, scientific, industry "
                              "or community event (congresses, conferences, career fairs).",
    "research & publications": "Scientific research and discovery: scientists' work, pipeline science, "
                               "R&D investment, journal publications, literature reviews.",
    "clinical trials & treatment news": "Results or progress of clinical studies (Phase 1-3, endpoints, "
                                        "topline or long-term data) and new treatment data.",
    "regulatory & approvals": "Regulatory decisions and filings: FDA/EMA approvals, submissions, "
                              "CHMP opinions, label expansions.",
    "general disease info / awareness": "Educates about a disease or condition: symptoms, prevalence, "
                                        "impact, awareness days or months.",
    "motivation & support": "Patient or caregiver stories, encouragement, support resources, "
                            "charity and community support, inspirational messages.",
    "partnership": "A collaboration with a named external organisation (company, advocacy group, "
                   "university, non-profit) is central to the post.",
    "new hire / employee update": "About AbbVie people: new hires and leaders, employee stories, careers "
                                  "and recruiting, culture, inclusion, volunteering.",
    "financial results": "Earnings, quarterly or annual results, sales guidance, dividends, "
                         "earnings calls and investor presentations.",
    "other": "Nothing above fits (e.g. customer-service replies, condolences, generic brand lines). "
             "Use on its own, never with another topic.",
}

audience_definitions = {
    "all": "The general public. The default when no narrower audience is clearly targeted.",
    "investors": "Shareholders and financial analysts: results, guidance, dividends, investor events.",
    "HCP / Clinical / R&D": "Doctors, clinicians and scientists: detailed clinical data, medical congress "
                            "content, scientific or biotech programmes.",
    "patients / caregivers": "Speaks directly to people living with a condition or caring for someone: "
                             "disease management, patient support, personal stories aimed at patients.",
}

tagging_rules = [
    "Choose 1 to 3 topics, most specific first.",
    "Use 'company announcement' only for real news, and always with a more specific topic.",
    "Use 'other' only on its own.",
    "Choose exactly one audience.",
    "Tag replies by what they say: customer-service replies are 'other' with audience 'all'.",
]
