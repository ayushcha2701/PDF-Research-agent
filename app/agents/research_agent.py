##to communicate with the LLM --> main -> research agent -> LLMCLinet --> ollama 
from app.core.llm_client import LLMClient
from app.prompts.research_prompts import RESEARCH_SYSTEM_PROMPT
from app.rag.keyword import BM25
from app.rag.retriever import hybrid_search
from openai.types.chat import ChatCompletion
class ResearchAgent:

    def __init__(self, llm_client: LLMClient, index: list[dict], bm25:BM25):
        self.llm_client  =llm_client
        self.index = index
        self.bm25 = bm25

    def run(self, user_msg: str) -> tuple[ChatCompletion, list[dict]]:
        #Understand the message roles
        # Role	         Example
        # system	     You are a mathematics teacher. Explain concepts simply.
        # user	         What is 2 + 2?
        # assistant	     The answer is 4.

        result = hybrid_search(user_msg, self.index, self.llm_client, self.bm25)

        excerpts= ""

        for r in result:
             excerpts += f"[{r['source']}, p. {r['page']}]\n{r['text']}\n\n"

        user_content = (
                        f"<excerpts>\n{excerpts}</excerpts>\n\n"
                        f"Question: {user_msg}\n\n"
                        "Answer ONLY from the excerpts above. After each claim, cite it as "
                        "[source, p. page] using the labels shown on the excerpts. "
                        "If the excerpts do not contain the answer, reply exactly: "
                        "\"I couldn't find enough evidence in the available documents to answer that question.\""
                        )

        response = self.llm_client.chat([{"role" : "system", "content" : RESEARCH_SYSTEM_PROMPT},
                                         {"role" : "user", "content" : user_content}
                                ])

        ###this will extract the AI answer 
        ##response.choices[0].message.content
        return response, result 