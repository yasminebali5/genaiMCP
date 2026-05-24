from models.researchlab import ResearchLab


def register_tools(mcp):
    # =========================================================
    # READ ALL LABS
    # =========================================================
    @mcp.tool()
    async def get_research_labs():
        """
        Retourne tous les laboratoires de recherche
        """
        labs = await ResearchLab.find_all().to_list()
        return [l.model_dump() for l in labs]

    # =========================================================
    # GET LAB BY ID
    # =========================================================
    @mcp.tool()
    async def get_research_lab_by_id(lab_id: str):
        """
        Retourne un laboratoire par son ID
        """
        lab = await ResearchLab.get(lab_id)
        if not lab:
            return {
                "message": "Laboratoire introuvable",
                "id": lab_id
            }
        return lab.model_dump()

    # =========================================================
    # TOOL : LABS PAR DOMAINE
    # =========================================================
    @mcp.tool()
    async def get_labs_by_focus(focus: str):
        """
        Retourne les laboratoires selon un domaine (AI, NLP, etc.)
        """
        labs = await ResearchLab.find_all().to_list()
        candidates = [
            l for l in labs
            if any(focus.lower() in f.lower() for f in l.focus_areas)
        ]
        if not candidates:
            return {
                "message": "Aucun laboratoire trouvé pour ce domaine",
                "focus": focus
            }
        return [l.model_dump() for l in candidates]

    # =========================================================
    # TOOL : MEILLEUR LAB PAR DOMAINE (SCORING)
    # =========================================================
    @mcp.tool()
    async def get_best_lab_by_focus(focus: str):
        """
        Retourne le meilleur laboratoire selon un domaine
        basé sur un scoring simple
        """
        labs = await ResearchLab.find_all().to_list()
        candidates = [
            l for l in labs
            if any(focus.lower() in f.lower() for f in l.focus_areas)
        ]
        if not candidates:
            return {
                "message": "Aucun laboratoire trouvé",
                "focus": focus
            }

        def score(lab):
            # nombre de chercheurs = importance
            score_researchers = len(lab.researchers) * 10
            # bonus si match exact du domaine
            score_focus = sum(
                20 for f in lab.focus_areas if focus.lower() == f.lower()
            )
            return score_researchers + score_focus

        best = max(candidates, key=score)
        return {
            "focus": focus,
            "best_lab": best.model_dump()
        }

    # =========================================================
    # TOOL : RECHERCHE TEXTUELLE LABS
    # =========================================================
    @mcp.tool()
    async def search_research_labs(query: str):
        """
        Recherche textuelle dans les laboratoires
        """
        labs = await ResearchLab.find_all().to_list()
        query_lower = query.lower()
        results = [
            l for l in labs
            if (
                query_lower in l.name.lower()
                or any(query_lower in f.lower() for f in l.focus_areas)
                or any(query_lower in r.get("name", "").lower() for r in l.researchers)
            )
        ]
        if not results:
            return {
                "message": "Aucun résultat trouvé",
                "query": query
            }
        return [l.model_dump() for l in results]

    # =========================================================
    # INIT DATABASE + CREATE COLLECTION + SEED DATA
    # =========================================================
    @mcp.tool()
    async def init_research_database():
        """
        Initialise MongoDB + Beanie + crée automatiquement la collection
        researchlabs + insère des données de base.
        """
        # 2. vérifier si déjà seedé
        count = await ResearchLab.find_all().count()
        if count > 0:
            return {
                "message": "Database déjà initialisée",
                "existing_documents": count
            }

        # 3. seed data
        labs = [
            ResearchLab(
                name="MIT CSAIL",
                type="university_lab",
                country="USA",
                focus_areas=["AI", "Machine Learning", "Robotics"],
                website="https://www.csail.mit.edu",
                researchers=[
                    {"name": "Pieter Abbeel", "role": "Professor"}
                ]
            ),
            ResearchLab(
                name="DeepMind",
                type="company_lab",
                country="UK",
                focus_areas=["AI", "Reinforcement Learning"],
                website="https://deepmind.google",
                researchers=[
                    {"name": "Demis Hassabis", "role": "CEO"}
                ]
            ),
            ResearchLab(
                name="INRIA",
                type="research_institute",
                country="France",
                focus_areas=["AI", "Algorithms"],
                website="https://www.inria.fr",
                researchers=[
                    {"name": "Serge Abiteboul", "role": "Researcher"}
                ]
            )
        ]

        # 4. insertion MongoDB
        await ResearchLab.insert_many(labs)
        return {
            "message": "Database initialisée avec succès",
            "inserted": len(labs),
            "collection": "researchlabs"
        }

    # =========================================================
    # AFFICHAGE DES TOOLS
    # =========================================================
    tools = [
        "get_research_labs",
        "get_research_lab_by_id",
        "get_labs_by_focus",
        "get_best_lab_by_focus",
        "search_research_labs",
        "init_research_database"
    ]
    print("\n📌 Tools enregistrés de labo :")
    for tool_name in tools:
        print(f"  • {tool_name}")