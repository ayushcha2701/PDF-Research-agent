import asyncio
from types import SimpleNamespace

import pytest

from app.agents.research_agent import ResearchAgent, to_model_tool


def make_response(content=None, tool_calls=None):
    message = SimpleNamespace(content=content, tool_calls=tool_calls)
    return SimpleNamespace(choices=[SimpleNamespace(message=message)])


def make_call(arguments='{"query": "x"}'):
    function = SimpleNamespace(name="search_documents", arguments=arguments)
    return SimpleNamespace(id="call-1", function=function)


class FakeLLM:
    """Gives prepared replies in order; the last one repeats forever."""

    def __init__(self, responses):
        self.responses = list(responses)
        self.calls = 0
        self.last_messages = None

    async def chat(self, messages, tools=None):
        self.calls += 1
        self.last_messages = list(messages)
        if len(self.responses) > 1:
            return self.responses.pop(0)
        return self.responses[0]


class FakeMCP:
    def __init__(self, result="found it", error=None):
        self.result = result
        self.error = error
        self.used = []

    async def discover_tools(self):
        return []

    async def execute_tool(self, name, arguments):
        self.used.append((name, arguments))
        if self.error:
            raise self.error
        return self.result


def run_agent(llm, mcp):
    return asyncio.run(ResearchAgent(llm, mcp).run("hi"))


def test_answers_without_calling_a_tool():
    llm = FakeLLM([make_response(content="hello")])
    response, tool_results = run_agent(llm, FakeMCP())
    assert response.choices[0].message.content == "hello"
    assert tool_results == []
    assert llm.calls == 1


def test_calls_tool_then_answers():
    llm = FakeLLM([make_response(tool_calls=[make_call()]), make_response(content="done")])
    mcp = FakeMCP()
    response, tool_results = run_agent(llm, mcp)
    assert mcp.used == [("search_documents", {"query": "x"})]
    assert tool_results == ["found it"]
    assert response.choices[0].message.content == "done"
    assert llm.calls == 2


def test_tool_result_is_sent_back_with_the_call_id():
    llm = FakeLLM([make_response(tool_calls=[make_call()]), make_response(content="done")])
    run_agent(llm, FakeMCP())
    tool_message = llm.last_messages[-1]
    assert tool_message == {"role": "tool", "tool_call_id": "call-1", "content": "found it"}


def test_broken_json_arguments_do_not_crash():
    llm = FakeLLM([make_response(tool_calls=[make_call("not json")]), make_response(content="done")])
    mcp = FakeMCP()
    _, tool_results = run_agent(llm, mcp)
    assert mcp.used == []
    assert tool_results[0].startswith("Tool error")


def test_tool_failure_is_reported_to_the_model_not_raised():
    llm = FakeLLM([make_response(tool_calls=[make_call()]), make_response(content="done")])
    mcp = FakeMCP(error=RuntimeError("server down"))
    _, tool_results = run_agent(llm, mcp)
    assert tool_results == ["Tool error: server down"]


def test_stops_after_the_step_limit():
    llm = FakeLLM([make_response(tool_calls=[make_call()])])
    with pytest.raises(RuntimeError):
        run_agent(llm, FakeMCP())


def test_to_model_tool_builds_the_function_format():
    tool = SimpleNamespace(name="search_documents", description="Search", inputSchema={"type": "object"})
    assert to_model_tool(tool) == {
        "type": "function",
        "function": {"name": "search_documents", "description": "Search", "parameters": {"type": "object"}},
    }


def test_second_question_sees_the_first_question_and_answer():
    llm = FakeLLM([make_response(content="A1"), make_response(content="A2")])
    agent = ResearchAgent(llm, FakeMCP())
    asyncio.run(agent.run("Q1"))
    asyncio.run(agent.run("Q2"))
    roles_and_text = [(m["role"], m["content"]) for m in llm.last_messages[1:]]
    assert roles_and_text == [("user", "Q1"), ("assistant", "A1"), ("user", "Q2")]


def test_first_question_has_no_history():
    llm = FakeLLM([make_response(content="A1")])
    asyncio.run(ResearchAgent(llm, FakeMCP()).run("Q1"))
    assert [m["role"] for m in llm.last_messages] == ["system", "user"]


def test_tool_messages_are_not_kept_in_history():
    llm = FakeLLM([make_response(tool_calls=[make_call()]), make_response(content="done")])
    agent = ResearchAgent(llm, FakeMCP())
    asyncio.run(agent.run("Q1"))
    assert [m["role"] for m in agent.history] == ["user", "assistant"]


def test_history_keeps_only_the_last_20_messages():
    llm = FakeLLM([make_response(content="A")])
    agent = ResearchAgent(llm, FakeMCP())
    for i in range(15):
        asyncio.run(agent.run(f"Q{i}"))
    assert len(agent.history) == 20
    assert agent.history[-2]["content"] == "Q14"


def test_failed_question_is_not_remembered():
    llm = FakeLLM([make_response(tool_calls=[make_call()])])
    agent = ResearchAgent(llm, FakeMCP())
    with pytest.raises(RuntimeError):
        asyncio.run(agent.run("Q1"))
    assert agent.history == []


def test_empty_answer_is_saved_as_empty_text():
    llm = FakeLLM([make_response(content=None)])
    agent = ResearchAgent(llm, FakeMCP())
    asyncio.run(agent.run("Q1"))
    assert agent.history[-1] == {"role": "assistant", "content": ""}


def test_agent_remembers_which_pages_the_search_returned():
    llm = FakeLLM([make_response(tool_calls=[make_call()]), make_response(content="done")])
    mcp = FakeMCP(result="[a.pdf, p. 3]\nsome text\n\n[a.pdf, p. 5]\nmore\n\n")
    agent = ResearchAgent(llm, mcp)
    asyncio.run(agent.run("Q1"))
    assert agent.retrieved == {("a.pdf", 3), ("a.pdf", 5)}
