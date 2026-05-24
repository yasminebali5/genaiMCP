from fastmcp import FastMCP
from mcpServer import tools_rag,tools_labo,tools_conference
import asyncio
from fastapi import FastAPI
from contextlib import asynccontextmanager

mcp_server = FastMCP("Research MCP Server")
tools_rag.register_tools(mcp_server)
tools_labo.register_tools(mcp_server)
tools_conference.register_tools(mcp_server)

# Import pour la connexion à la DB
from db.database import init_db

app = FastAPI()

@app.get("/")
def home():
    return {"message": "Welcome to FastAPI!"}

async def main():
    
    # Connexion DB
    await init_db()
    print("Connexion MongoDB établie")

    # Lancer le serveur (bloquant)
    await mcp_server.run_async(
        transport="streamable-http",
        host="127.0.0.1",
        port=8000,
        path="/mcp",
    )

if __name__ == "__main__":
    asyncio.run(main())