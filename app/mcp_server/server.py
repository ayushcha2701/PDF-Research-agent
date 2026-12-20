from mcp.server.fastmcp import FastMCP  
from app.core.llm_client import LLMClient
from app.rag.retriever import build_search_engine, hybrid_search

mcp = FastMCP("research-tool")
client  = LLMClient()
index, bm25 = build_search_engine(client)

@mcp.tool()
def search_documents(query: str) -> str:

    """Search the user's PDF documents and return the most relevant passages,
    each labelled with its source file and page number."""

    result = hybrid_search(query, index, client, bm25)

    if not result:
        return "No matching passages found."

    excerpts= ""
    
    for r in result:
           excerpts += f"[{r['source']}, p. {r['page']}]\n{r['text']}\n\n"


    return excerpts

import sys
if __name__ == "__main__":

    print("Starting MCP server..", file=sys.stderr) 
    mcp.run()

