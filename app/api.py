from fastapi import FastAPI,  HTTPException
from pydantic import BaseModel
from contextlib import asynccontextmanager
from app.core.llm_client import LLMClient
from app.mcp_client.client import MCPClient
from app.agents.research_agent import ResearchAgent
from langfuse import get_client,propagate_attributes
from app.core.citations import find_unsupported_citations
from fastapi import Depends
from fastapi.security import OAuth2PasswordBearer, OAuth2PasswordRequestForm
from app.core.security import hash_password, verify_password, create_token, decode_token
from app.core.user import create_user, get_password_hash
class ChatRequest(BaseModel):
    message: str

class ChatResponse(BaseModel):
    answer:str
    # citations in the answer that the search tool never returned
    unsupported_citations: list[str] = []

class RegisterRequest(BaseModel):
    username: str
    password: str

class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/login")

def current_user(token: str = Depends(oauth2_scheme)) -> str:
    username = decode_token(token)
    if username is None:
        raise HTTPException(status_code=401, detail="Invalid or expired token",
                            headers={"WWW-Authenticate": "Bearer"})
    return username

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
async def chat(request: ChatRequest, user_id: str = Depends(current_user)) -> ChatResponse:
    agents = app.state.agents
    if user_id not in agents:
        agents[user_id] = ResearchAgent(app.state.llm, app.state.mcp)
    try:
         with propagate_attributes(user_id=user_id, session_id=user_id):
            response, _ = await agents[user_id].run(request.message)
    except RuntimeError as error: 
        raise HTTPException(status_code=503, detail=str(error))
    answer = (response.choices[0].message.content or "").strip()
    unsupported = find_unsupported_citations(answer, agents[user_id].retrieved)
    return ChatResponse(answer=answer, unsupported_citations=unsupported)


@app.post("/register", status_code=201)
def register(request: RegisterRequest):
    username = request.username.strip().lower()
    if len(username) < 3 or len(request.password) < 8:
        raise HTTPException(status_code=422,
                            detail="Username needs 3+ characters and password 8+")
    if not create_user(username, hash_password(request.password)):
        raise HTTPException(status_code=409, detail="Username already taken")
    return {"message": "registered"}

@app.post("/login", response_model=TokenResponse)
def login(form: OAuth2PasswordRequestForm = Depends()):
    username = form.username.strip().lower()
    hashed = get_password_hash(username)
    if hashed is None or not verify_password(form.password, hashed):
        raise HTTPException(status_code=401, detail="Wrong username or password")
    return TokenResponse(access_token=create_token(username))