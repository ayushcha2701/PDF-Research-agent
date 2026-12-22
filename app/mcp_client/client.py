import os
import asyncio
import sys
from contextlib import AsyncExitStack
from langfuse import observe
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


class MCPClient:
   
    def __init__(self):
        self.session = None
        self.stack = AsyncExitStack()

    async def connect(self):
    
        params = StdioServerParameters(
                command=sys.executable,
                args=["-m", "app.mcp_server.server"],
                env=dict(os.environ),
            )

        read, write = await self.stack.enter_async_context(stdio_client(params))
        self.session = await self.stack.enter_async_context(ClientSession(read, write))
        await self.session.initialize()

    async def disconnect(self):
            await self.stack.aclose()


    async def discover_tools(self) -> list:
            response = await self.session.list_tools()
            return response.tools

    @observe(name="mcp-tool")
    async def execute_tool(self, tool_name: str, arguments: dict) -> str:
            result = await self.session.call_tool(tool_name, arguments)
            if result.isError:
                raise  RuntimeError(result.content[0].text)
            else: 
                return result.content[0].text
    
