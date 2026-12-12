from app.core.llm_client import LLMClient
from app.agents.research_agent import ResearchAgent
def main():
    client = LLMClient()
    agent  = ResearchAgent(client)
    user_input = input("\n You: ")
    try: 
        response = agent.run(user_input)
    except RuntimeError as error:
        print(f"Application error: {error}")
        return
    choice = response.choices[0] if response.choices else None
    content = choice.message.content if choice is not None else None
    answer = (content or "").strip()
    usage = response.usage

    if answer:
        print("AI: ", answer)
    else:
        print("No response from AI")
    print("-------- Response Metadata --------")
    if response.model is not None:
        print("Model             :", response.model)
    else:
        print("Model             : Unavailable")
    if usage is not None and usage.prompt_tokens is not None:
        print("Input Tokens      :", usage.prompt_tokens)
    else:
        print("Input Tokens      : Unavailable")
    if usage is not None and usage.completion_tokens is not None:
        print("Output Tokens     :", usage.completion_tokens)
    else:
        print("Output Tokens     : Unavailable")
    if usage is not None and usage.total_tokens is not None:
        print("Total Tokens      :", usage.total_tokens)
    else:
        print("Total Tokens      : Unavailable")
    if choice is not None and choice.finish_reason is not None:
        print("Finish Reason     :", choice.finish_reason)
    else:
        print("Finish Reason     : Unavailable")
    if choice is not None and choice.message.tool_calls is not None:
        print("Tool Calls       :", choice.message.tool_calls)
    else:
        print("Tool Calls       : Unavailable")
    print("-----------------------------------")


if __name__ == "__main__":
    main()
