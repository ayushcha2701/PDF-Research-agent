import asyncio
import json
import sys
import re

from app.agents.research_agent import ResearchAgent
from app.core.citations import extract_citations, find_unsupported_citations
from app.core.llm_client import LLMClient
from app.mcp_client.client import MCPClient
import time

JUDGE_PROMPT = """You grade an answer.
Return only JSON: {"correct": true or false, "faithful": true or false, "reason": "one short sentence"}
correct: the ANSWER states the fact in EXPECTED. Compare with EXPECTED only, not the EVIDENCE.
If the ANSWER says it does not know or cannot find it, correct is false.
faithful: every claim in the ANSWER is supported by the EVIDENCE."""

async def judge(client, item, answer, evidence):

    content =( f"Question: {item['question']}\n"
               f"Expected: {item['answer']}\n"
               f"Evidence: {evidence}\n"
               f"Answer: {answer}" )

    response = await client.chat([
        {"role" :"system", "content" : JUDGE_PROMPT},
        {"role" : "user", "content" : content}
    ])

    text = response.choices[0].message.content
    found = re.search(r"\{.*\}", text, re.DOTALL)

    if not found:
        raise RuntimeError(f"The judge did not return JSON: {text[:80]}")
    
    return json.loads(found.group())



async def main():
    questions_file = sys.argv[1] if len(sys.argv) > 1 else "app/eval/questions.json"
    with open(questions_file, encoding ="utf-8") as file:
        questions = json.load(file)

    client = LLMClient()
    mcp_client = MCPClient()
    await mcp_client.connect()
    correct, faithful, refused, failed = [], [], [], []
    cited, citations_ok = [], []
    try:
        for item in questions:
            # a new agent for every question, so no history leaks between questions
            agent = ResearchAgent(client, mcp_client)
            try:
                    response, tool_result = await agent.run(item["question"])
                    answer = response.choices[0].message.content
                    if item["pages"]:
                         verdict = await judge(client, item, answer, "\n".join(tool_result))
                         correct.append(verdict["correct"])
                         faithful.append(verdict["faithful"])
                         # code check, not the LLM judge: does the answer cite at all, and were the cited pages retrieved?
                         cited.append(bool(extract_citations(answer)))
                         citations_ok.append(not find_unsupported_citations(answer, agent.retrieved))
                    else:
                         verdict = "find enough evidence" in answer.lower()
                         refused.append(verdict)
            except (RuntimeError, json.JSONDecodeError) as error:
                    print("Failed:", item["question"], "->", error)
                    failed.append(item["question"])
                    time.sleep(60)
                    continue

            print("Ques :", item["question"])
            print("Ans :", answer)
            print("Expected Answer: ", item["answer"])
            print("Verdict :", verdict)            
            print()
            time.sleep(20)
        print(f"correct : {sum(correct)}/{len(correct)}")
        print(f"faithful: {sum(faithful)}/{len(faithful)}")
        print(f"refused : {sum(refused)}/{len(refused)}")
        print(f"cited   : {sum(cited)}/{len(cited)} answers contain a citation")
        print(f"cite ok : {sum(citations_ok)}/{len(citations_ok)} answers cite only pages the search returned")
        print(f"failed  : {len(failed)}/{len(questions)} questions did not finish")

    finally:
            await mcp_client.disconnect()

if __name__ == "__main__":
    asyncio.run(main())