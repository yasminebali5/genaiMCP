import os
import asyncio
from pathlib import Path
from typing import TypedDict, Annotated, List, Optional
from dotenv import load_dotenv
from langchain_core.messages import BaseMessage, HumanMessage, AIMessage
from langchain_openai import ChatOpenAI
from langgraph.graph import StateGraph, END
from langgraph.graph.message import add_messages
from langgraph.prebuilt import ToolNode
from langchain_mcp_adapters.client import MultiServerMCPClient


# =========================================================
# ENV
# =========================================================
ROOT_DIR = Path(__file__).resolve().parent.parent
load_dotenv(ROOT_DIR / ".env")
OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY")
MCP_URL = os.getenv("MCP_URL", "http://127.0.0.1:8000/mcp")

if not OPENROUTER_API_KEY:
    raise ValueError("OPENROUTER_API_KEY manquant")


# =========================================================
# LLM
# =========================================================
llm = ChatOpenAI(
    model="qwen/qwen3-32b",
    base_url="https://openrouter.ai/api/v1",
    api_key=OPENROUTER_API_KEY,
    temperature=0,
)


# =========================================================
# STATE
# =========================================================
class AgentState(TypedDict):
    messages: Annotated[List[BaseMessage], add_messages]
    route: Optional[str]
    db_result: Optional[str]
    rag_result: Optional[str]
    final_response: Optional[str]


# =========================================================
# PROMPTS
# =========================================================
SUPERVISOR_PROMPT = """
Tu es un routeur.
Choisis :
- db
- rag
- both
Réponds uniquement par un mot.
"""

DB_PROMPT = """
Agent DB spécialisé en laboratoires et conférences.
Utilise les outils MCP si nécessaire.
"""

RAG_PROMPT = """
Agent RAG spécialisé recherche web et arXiv.
Utilise les outils disponibles.
"""


# =========================================================
# GRAPH BUILDER
# =========================================================
async def build_graph():
    # ================= MCP =================
    client = MultiServerMCPClient(
        connections={
            "main": {
                "url": MCP_URL,
                "transport": "streamable_http"
            }
        }
    )
    tools = await client.get_tools()
    db_tools = [t for t in tools if "lab" in t.name or "conference" in t.name]
    rag_tools = [t for t in tools if "search" in t.name or "arxiv" in t.name]

    db_llm = llm.bind_tools(db_tools)
    rag_llm = llm.bind_tools(rag_tools)
    db_tool_node = ToolNode(db_tools)
    rag_tool_node = ToolNode(rag_tools)

    # ================= SUPERVISOR =================
    async def supervisor(state: AgentState):
        query = state["messages"][-1].content  # prend le dernier message de la conversation
        res = await llm.ainvoke([
            HumanMessage(content=f"{SUPERVISOR_PROMPT}\n\nQuestion: {query}")
        ])
        route = res.content.strip().lower()
        if route not in ["db", "rag", "both"]:
            route = "both"
        return {"route": route}  # mettre a jour le state route

    # ================= FANOUT NODE =================  pas de modification de state
    async def fanout(state: AgentState):
        return {}

    # ================= DB AGENT =================
    async def db_agent(state: AgentState):
        res = await db_llm.ainvoke([
            HumanMessage(content=DB_PROMPT),
            *state["messages"]
        ])
        return {
            "messages": [res],
            "db_result": res.content
        }

    def db_router(state: AgentState):
        last = state["messages"][-1]
        return "tools" if getattr(last, "tool_calls", None) else "end"

    # ================= RAG AGENT =================
    async def rag_agent(state: AgentState):
        res = await rag_llm.ainvoke([
            HumanMessage(content=RAG_PROMPT),
            *state["messages"]
        ])
        return {
            "messages": [res],
            "rag_result": res.content
        }

    # On prend le dernier message produit dans le flux.
    # Ça peut être :
    # HumanMessage (question)
    # AIMessage (réponse du LLM)
    # 🔧 ToolMessage (résultat outil)
    def rag_router(state: AgentState):
        last = state["messages"][-1]
        return "tools" if getattr(last, "tool_calls", None) else "end"

    # ================= SYNTHESIZER =================
    async def synthesizer(state: AgentState):
        query = state["messages"][-1].content
        prompt = f"""
Synthèse finale.
Question:
{query}

DB RESULT:
{state.get("db_result", "")}

RAG RESULT:
{state.get("rag_result", "")}

Donne une réponse finale claire.
"""
        res = await llm.ainvoke([HumanMessage(content=prompt)])
        return {
            "messages": [AIMessage(content=res.content)],
            "final_response": res.content
        }

    # =========================================================
    # GRAPH
    # =========================================================
    workflow = StateGraph(AgentState)

    # nodes
    workflow.add_node("supervisor", supervisor)
    workflow.add_node("fanout", fanout)
    workflow.add_node("db_agent", db_agent)
    workflow.add_node("db_tools", db_tool_node)
    workflow.add_node("rag_agent", rag_agent)
    workflow.add_node("rag_tools", rag_tool_node)
    workflow.add_node("synthesizer", synthesizer)

    # entry
    workflow.set_entry_point("supervisor")

    # ================= ROUTING =================
    def route(state: AgentState):
        return state["route"]

    workflow.add_conditional_edges(
        "supervisor",
        route,
        {
            "db": "db_agent",
            "rag": "rag_agent",
            "both": "fanout"
        }
    )

    # fanout -> both agents
    workflow.add_edge("fanout", "db_agent")
    workflow.add_edge("fanout", "rag_agent")

    # ================= DB LOOP =================
    workflow.add_conditional_edges(
        "db_agent",
        db_router,
        {
            "tools": "db_tools",
            "end": "synthesizer"
        }
    )
    workflow.add_edge("db_tools", "db_agent")

    # ================= RAG LOOP =================
    workflow.add_conditional_edges(
        "rag_agent",
        rag_router,
        {
            "tools": "rag_tools",
            "end": "synthesizer"
        }
    )
    workflow.add_edge("rag_tools", "rag_agent")

    # ================= END =================
    workflow.add_edge("synthesizer", END)

    return workflow.compile()


# =========================================================
# RUN
# =========================================================
graph = asyncio.run(build_graph())