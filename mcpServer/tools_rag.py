from fastmcp import FastMCP
from langchain_core.documents import Document
from langchain_core.tools import Tool
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_huggingface import HuggingFaceEmbeddings
from langchain_community.vectorstores import Chroma
import os
from langchain_community.tools.tavily_search import TavilySearchResults
from langchain_community.tools.arxiv.tool import ArxivQueryRun
from dotenv import load_dotenv


load_dotenv()

# ====================== CONFIGURATION ======================
CHROMA_PERSIST_DIR = "./chroma_db"
TAVILY_API_KEY = os.getenv("TAVILY_API_KEY")
TAVILY_OK = bool(TAVILY_API_KEY)


# ====================== CORPUS ======================
CORPUS = {
"transformers.md": """
# Architecture Transformer
## Self-Attention (Attention de soi)
L'architecture Transformer (Vaswani et al., 2017) a remplacé les RNN par le
mécanisme d'auto-attention.
Elle calcule les matrices Query (Q), Key (K) et Value (V), puis utilise la formule
:
softmax(QK^T / √d_k) × V.
L'attention multi-tête exécute plusieurs têtes d'attention en parallèle.
## Variantes
- Modèles Encoder-only : BERT
- Modèles Decoder-only : GPT
- Modèles Encoder-Decoder : T5, BART
Encodages positionnels modernes : RoPE (Rotary Position Embedding), ALiBi.""",
"rag_systems.md": """# Retrieval-Augmented Generation (RAG)
## Définition
Le RAG combine une couche de recherche d'information avec un LLM. Les réponses sont
générées à partir de documents récupérés plutôt que uniquement de la mémoire
paramétrique du modèle.
## Recherche Hybride
La recherche hybride combine les méthodes sparse (BM25) et dense (embeddings),
fusionnées grâce au Reciprocal Rank Fusion (RRF).
## Découpage des documents (Chunking)
Stratégies courantes : taille fixe, découpage récursif, découpage sémantique,
découpage structurel (basé sur les en-têtes Markdown).""",
"vector_databases.md": """# Bases de données vectorielles et Indexation
## HNSW (Hierarchical Navigable Small World)
HNSW construit un graphe multi-couches où chaque couche est un réseau "small-world".
La recherche commence par la couche supérieure (clairsemée) puis s'affine dans les
couches inférieures (denses).
Permet d'atteindre plus de 95% de rappel avec une latence de l'ordre de la
milliseconde.""",
"finetuning.md": """# Fine-tuning des LLM
## LoRA (Low-Rank Adaptation)
LoRA fige le modèle pré-entraîné et injecte des matrices de décomposition de rang
faible (trainables) dans chaque couche Transformer.
## QLoRA
QLoRA combine LoRA avec une quantification en 4-bit pour réduire considérablement
l'utilisation de la mémoire.""",
}
_retriever = None

# ====================== INDEXATION ======================
def index_corpus():
    """Phase d'indexation explicite du corpus."""
    print("Démarrage de l'indexation du corpus...")
    docs = [
        Document(
            page_content=text,
            metadata={"source": name}
        )
        for name, text in CORPUS.items()
    ]
    # =========================================================
    # 2. CHUNKING
    # =========================================================
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=500,
        chunk_overlap=100
    )
    chunks = splitter.split_documents(docs)
    print("Chunks :", len(chunks))
    # =========================================================
    # 3. EMBEDDINGS (MODERN WAY)
    # =========================================================
    embeddings = HuggingFaceEmbeddings(
        model_name="sentence-transformers/all-MiniLM-L6-v2"
    )
    vectorstore = Chroma.from_documents(
        documents=chunks,
        embedding=embeddings,
        persist_directory=CHROMA_PERSIST_DIR,
        collection_name="rag_docs"
    )
    print(
        f" Indexation terminée : "
        f"{len(chunks)} chunks créés et indexés dans ChromaDB."
    )

def _get_retriever(k: int = 4):
    """Charge ou initialise le retriever."""
    global _retriever
    if _retriever is not None:
        return _retriever
    if not os.path.exists(CHROMA_PERSIST_DIR):
        index_corpus()
    embeddings = HuggingFaceEmbeddings(
        model_name="sentence-transformers/all-MiniLM-L6-v2"
    )
    vectorstore = Chroma(
        persist_directory=CHROMA_PERSIST_DIR,
        embedding_function=embeddings,
        collection_name="rag_docs"
    )
    print(
        f" Retriever chargé "
        f"({vectorstore._collection.count()} documents)"
    )
    _retriever = vectorstore.as_retriever(
        search_kwargs={"k": k}
    )
    return _retriever

# ====================== MCP TOOLS ======================
def register_tools(mcp: FastMCP):
    # =========================================================
    # TOOL 1 : RAG LOCAL
    # =========================================================
    @mcp.tool
    def search_knowledge_base(query: str, k: int = 4) -> str:
        """
        Recherche dans la base de connaissances locale ChromaDB.
        Utiliser pour les questions sur :
        - Transformers
        - RAG
        - ChromaDB
        - Fine-tuning
        - Vector databases
        """
        try:
            retriever = _get_retriever(k=k)
            docs = retriever.invoke(query)
            if not docs:
                return "Aucun document pertinent trouvé."
            context = "\n\n".join([d.page_content for d in docs])
            return context
        except Exception as e:
            return f" Erreur RAG : {str(e)}"

    # =========================================================
    # TOOL 2 : TAVILY WEB SEARCH
    # =========================================================
    tavily_tool = None
    if TAVILY_OK:
        os.environ["TAVILY_API_KEY"] = TAVILY_API_KEY
        tavily_tool = TavilySearchResults(k=3)

    @mcp.tool
    def tavily_web_search(query: str) -> str:
        """Recherche web pour infos récentes ou hors corpus local."""
        if not TAVILY_OK or tavily_tool is None:
            return " Tavily désactivé : aucune clé API trouvée."
        try:
            return str(tavily_tool.invoke({"query": query}))
        except Exception as e:
            return f" Erreur Tavily : {str(e)}"

    # =========================================================
    # TOOL 3 : ARXIV SEARCH
    # =========================================================
    arxiv_instance = ArxivQueryRun()

    @mcp.tool
    def arxiv_search(query: str) -> str:
        """
        Recherche de papiers scientifiques sur arXiv.
        """
        try:
            return str(arxiv_instance.invoke(query))
        except Exception as e:
            return f" Erreur arXiv : {str(e)}"

    # =========================================================
    # TOOL 4 : REBUILD INDEX
    # =========================================================
    @mcp.tool
    def rebuild_index() -> str:
        """
        Force la réindexation complète du corpus.
        """
        try:
            index_corpus()
            global _retriever
            _retriever = None
            return " Réindexation terminée avec succès !"
        except Exception as e:
            return f" Erreur pendant la réindexation : {str(e)}"

    # =========================================================
    # TOOL 5 : LIST SOURCES
    # =========================================================
    @mcp.tool
    def list_knowledge_sources() -> str:
        """
        Liste les sources disponibles.
        """
        sources = list(CORPUS.keys())
        return (
            "Sources disponibles :\n" +
            "\n".join(f"- {src}" for src in sources)
        )

    # =========================================================
    # AFFICHAGE DES TOOLS
    # =========================================================
    tools = [
        "search_knowledge_base",
        "tavily_web_search",
        "arxiv_search",
        "rebuild_index",
        "list_knowledge_sources"
    ]
    print("\n📌 Tools enregistrés :")
    for tool_name in tools:
        print(f"  • {tool_name}")