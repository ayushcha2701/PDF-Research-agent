from fastapi import FastAPI,  HTTPException
from pydantic import BaseModel
from contextlib import asynccontextmanager
from app.core.llm_client import LLMClient
from app.mcp_client.client import MCPClient
from app.agents.research_agent import ResearchAgent
from langfuse import get_client,propagate_attributes

class ChatRequest(BaseModel):
    message: str

class ChatResponse(BaseModel):
    answer:str

@asynccontextmanager
async def lifespan(app):
    app.state.llm = LLMClient()
    app.state.mcp = MCPClient()
    await app.state.mcp.connect()
    app.state.agents ={}
    yield
    await app.state.mcp.disconnect()
    get_client().flush()



app = FastAPI(title="PDF Research Copilot", lifespan=lifespan)
@app.get("/health")
def health():
    return {"status" : "ok"}


@app.post("/chat", response_model=ChatResponse)
async def chat(request: ChatRequest) -> ChatResponse: 
    user_id = "demo"
    agents = app.state.agents
    if user_id not in agents:
        agents[user_id] = ResearchAgent(app.state.llm, app.state.mcp)
    try:
         with propagate_attributes(user_id=user_id, session_id=user_id):
            response, _ = await agents[user_id].run(request.message)
    except RuntimeError as error: 
        raise HTTPException(status_code=503, detail=str(error))
    answer = (response.choices[0].message.content or "").strip()
    return ChatResponse(answer= answer)