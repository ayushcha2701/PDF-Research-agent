SEARCH_DOCUMENTS_TOOL = {
    "type": "function",
    "function": {
        "name": "search_documents",
        "description": (
            "Search the user's uploaded PDF documents and return matching passages. "
            "Use this when the question is about the content of those documents."
        ),

        "parameters": {
            "type": "object",
            "properties": {
                "query": {
                    "type": "string",
                    "description": "Words or a question to search for in the documents",
                }
            },
            "required": ["query"],
        },
    },
}

def search_documents() -> str:
    """Return passages from the documents that match the query."""
    raise NotImplementedError("Search is built in Brick 13")
