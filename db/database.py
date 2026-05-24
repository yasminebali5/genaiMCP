from motor.motor_asyncio import AsyncIOMotorClient
from beanie import init_beanie
from models.researchlab import ResearchLab
from models.conference import Conference  # IMPORTANT

MONGO_URL = "mongodb://localhost:27017"


async def init_db():
    client = AsyncIOMotorClient(MONGO_URL)

    await init_beanie(
        database=client.research_db,
        document_models=[
            ResearchLab,
            Conference
        ]
    )
    print(" MongoDB + Beanie OK")
    return client