##to communicate with the LLM --> main -> research agent -> LLMCLinet --> ollama 
from app.core.llm_client import LLMClient
from app.prompts.research_prompts import RESEARCH_SYSTEM_PROMPT
from openai.types.chat import ChatCompletion
class ResearchAgent:

    def __init__(self, llm_client: LLMClient):
        self.llm_client  =llm_client

    def run(self, user_msg: str) -> ChatCompletion:
        #Understand the message roles
        # Role	         Example
        # system	     You are a mathematics teacher. Explain concepts simply.
        # user	         What is 2 + 2?
        # assistant	     The answer is 4.
        response = self.llm_client.chat([{"role" : "system", "content" : RESEARCH_SYSTEM_PROMPT},
                                         {"role" : "user", "content" : user_msg}
                                ])

        ###this will extract the AI answer 
        ##response.choices[0].message.content
        return response