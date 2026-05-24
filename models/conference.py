# models/conference.py
from beanie import Document
from typing import List, Optional
from datetime import date


class Conference(Document):
    name: str
    year: int
    category: List[str]  # AI, ML, NLP, etc.
    location: str
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    submission_deadline: Optional[date] = None
    website: Optional[str] = None
    topics: List[str] = []
    organizing_lab: str
    # exemple:
    # {"lab_id": "...", "role": "main organizer"}

    class Settings:
        name = "conferences"