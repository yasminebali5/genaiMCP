# models/researchlab.py
from beanie import Document
from typing import List, Optional


class ResearchLab(Document):
    name: str
    type: str  # university_lab, company_lab, research_institute
    country: str
    focus_areas: List[str] = []
    website: Optional[str] = None
    researchers: List[dict] = []

    class Settings:
        name = "researchlabs"