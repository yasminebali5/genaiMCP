from fastmcp import FastMCP
from models.conference import Conference
from models.researchlab import ResearchLab
from datetime import date, datetime
from typing import List, Optional


# ====================== SEED DATA ======================
async def seed_conferences():
    """
    Peuple la base de données avec des conférences de test.
    """
    count = await Conference.count()
    if count > 0:
        return "La base de données contient déjà des conférences."

    # Récupération des laboratoires pour lier les conférences
    mit = await ResearchLab.find_one(ResearchLab.name == "MIT CSAIL")
    deepmind = await ResearchLab.find_one(ResearchLab.name == "DeepMind")
    inria = await ResearchLab.find_one(ResearchLab.name == "INRIA")

    conferences = [
        Conference(
            name="NeurIPS",
            year=2026,
            category=["AI", "ML"],
            location="Vancouver, Canada",
            start_date=date(2026, 12, 5),
            end_date=date(2026, 12, 12),
            submission_deadline=date(2026, 5, 20),
            website="https://neurips.cc",
            topics=["Neural Networks", "Deep Learning", "Ethical AI"],
            organizing_lab=str(mit.id) if mit else "MIT CSAIL"
        ),
        Conference(
            name="ICML",
            year=2026,
            category=["ML"],
            location="Vienna, Austria",
            start_date=date(2026, 7, 12),
            end_date=date(2026, 7, 18),
            submission_deadline=date(2026, 2, 1),
            website="https://icml.cc",
            topics=["Reinforcement Learning", "Optimization"],
            organizing_lab=str(deepmind.id) if deepmind else "DeepMind"
        ),
        Conference(
            name="CVPR",
            year=2026,
            category=["AI", "Computer Vision"],
            location="Seattle, USA",
            organizing_lab=str(inria.id) if inria else "INRIA",
            topics=["Image Recognition", "Object Detection"]
        )
    ]

    for conf in conferences:
        await conf.insert()

    return f"✅ {len(conferences)} conférences ajoutées avec succès."


# ====================== MCP TOOLS ======================
def register_tools(mcp: FastMCP):

    @mcp.tool
    async def get_conferences(category: Optional[str] = None) -> str:
        """
        Liste les conférences. Filtre optionnel par catégorie (AI, ML, etc.).
        """
        try:
            if category:
                # Utilise l'opérateur "in" pour chercher dans la liste category
                conferences = await Conference.find(
                    Conference.category == category
                ).to_list()
            else:
                conferences = await Conference.find_all().to_list()

            if not conferences:
                return "Aucune conférence trouvée."

            res = "📅 Liste des Conférences :\n"
            for c in conferences:
                res += f"- {c.name} ({c.year}) à {c.location} | Cat: {', '.join(c.category)}\n"
            return res
        except Exception as e:
            return f"❌ Erreur : {str(e)}"

    @mcp.tool
    async def get_conference_details(name: str) -> str:
        """
        Récupère les détails complets d'une conférence par son nom.
        """
        try:
            conf = await Conference.find_one(Conference.name == name)
            if not conf:
                return f"Conférence '{name}' non trouvée."

            details = (
                f"📌 {conf.name} {conf.year}\n"
                f"📍 Lieu : {conf.location}\n"
                f"🔗 Site : {conf.website or 'N/A'}\n"
                f"📝 Deadline : {conf.submission_deadline or 'Non spécifiée'}\n"
                f"🏢 Lab Organisateur : {conf.organizing_lab}\n"
                f"🏷️ Thèmes : {', '.join(conf.topics)}"
            )
            return details
        except Exception as e:
            return f"❌ Erreur : {str(e)}"

    @mcp.tool
    async def seed_conference_db() -> str:
        """
        Initialise la base de données avec des exemples de conférences.
        """
        return await seed_conferences()

    print(" • tools_conference enregistré")

    @mcp.tool
    async def get_upcoming_conferences() -> str:
        """
        Récupère toutes les conférences dont la date de début est future (après
        aujourd'hui).
        """
        try:
            # On récupère la date du jour (YYYY-MM-DD)
            today = datetime.now().date()

            # Requête Beanie avec l'opérateur "plus grand que"
            upcoming = await Conference.find(
                Conference.start_date > today
            ).sort(+Conference.start_date).to_list()

            if not upcoming:
                return f"Aucune conférence à venir après le {today}."

            res = f"🚀 Prochaines Conférences (après le {today}) :\n"
            for c in upcoming:
                days_left = (c.start_date - today).days
                res += f"- {c.name} : le {c.start_date} à {c.location} (dans {days_left} jours)\n"
            return res
        except Exception as e:
            return f"❌ Erreur lors de la récupération des dates : {str(e)}"

    # =========================================================
    # AFFICHAGE DES TOOLS
    # =========================================================
    tools = [
        "get_conferences",
        "get_conference_details",
        "get_upcoming_conferences",
        "seed_conference_db"
    ]
    print("\n📌 Tools enregistrés de conference :")
    for tool_name in tools:
        print(f"  • {tool_name}")