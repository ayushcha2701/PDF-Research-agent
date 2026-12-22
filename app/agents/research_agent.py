from app.core.llm_client import LLMClient
from app.prompts.research_prompts import RESEARCH_SYSTEM_PROMPT
from app.rag.keyword import BM25
from app.rag.retriever import hybrid_search
from openai.types.chat import ChatCompletion
from app.mcp_client.client import MCPClient
from app.core.config import settings
import json
from langfuse import observe
from app.core.citations import retrieved_sources


def to_model_tool(tool) -> dict:
        return {
            "type" : "function",
            "function" :{
                "name": tool.name,
                "description" : tool.description,
                "parameters" : tool.inputSchema
            },
        }

class ResearchAgent:

    def __init__(self, llm_client: LLMClient, mcp_client: MCPClient):
        self.llm_client  =llm_client
        self.mcp_client = mcp_client
        self.history = []
        # (file, page) pairs the search tool has returned in this conversation
        self.retrieved = set()


    @observe(name="agent-run")
    async def run(self, user_msg: str) -> tuple[ChatCompletion, list[str]]:

        mcp_tool = await self.mcp_client.discover_tools()
        tools = []

        for tool in mcp_tool:
            tools.append(to_model_tool(tool))

        messages =[
            {"role" : "system",  "content" : RESEARCH_SYSTEM_PROMPT}
        ]
        messages.extend(self.history)
        messages.append({"role" : "user",  "content" : user_msg})

        tool_results =[]

        for steps in range(settings.max_agent_steps):
            response = await self.llm_client.chat(messages, tools)
            message = response.choices[0].message
            content = response.choices[0].message.content 

            if not message.tool_calls:
                self.history.append({"role" : "user",  "content" : user_msg})
                self.history.append({"role" : "assistant",  "content" : content or ""})
                self.history = self.history[-20:]
                self.retrieved |= retrieved_sources(tool_results)

                return response, tool_results

            messages.append(message)

            for call in message.tool_calls:
                try:
                    arguments = json.loads(call.function.arguments)
                    result = await self.mcp_client.execute_tool(call.function.name, arguments)
                except(RuntimeError, json.JSONDecodeError) as error:
                    result = f"Tool error: {error}"

                tool_results.append(result)

                messages.append({"role" : "tool", "tool_call_id": call.id, "content": result})

        raise RuntimeError("The agent could not answer within the step limit")
