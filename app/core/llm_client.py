##We are going to create a reusable LLM client that handles communication 
# between our application and the language model
##Instead of writing the connection logic separately in every component, 
# we create a centralized LLM client.


from langfuse.openai import OpenAI
from app.core.config import settings
from openai.types.chat import ChatCompletion
from openai import APIConnectionError
from openai import APITimeoutError
from openai import AuthenticationError
from openai import NotFoundError
from openai import RateLimitError
from openai import OpenAIError

class LLMClient:

    def __init__(self):
      
      self.client = OpenAI(
            base_url  = settings.llm_base_url,
            timeout =settings.llm_timeout,
            api_key= settings.api_key
        )
      
      self.embedding_client = OpenAI(
        base_url=settings.embedding_base_url,
        api_key="ollama",
        timeout=settings.llm_timeout,
      )
      

    def _safe_call(self, func, **kwargs):
        try:
            return func(**kwargs)
        except APITimeoutError as error:
            raise RuntimeError("LLM request timed out") from error
        except APIConnectionError as error:
            raise RuntimeError("Unable to connect to the LLM server") from error
        except NotFoundError as error:
            raise RuntimeError("Requested model or resource not found") from error
        except RateLimitError as error:
            raise RuntimeError("API rate limit exceeded") from error
        except AuthenticationError as error:
            raise RuntimeError("Invalid API credentials") from error
        except OpenAIError as error:
            raise RuntimeError("Service Unavailable") from error
         

    def chat(self, messages: list, tools: list | None = None) -> ChatCompletion:
         return self._safe_call(
                  self.client.chat.completions.create,
                  model = settings.llm_model,
                  messages = messages,
                  temperature = settings.llm_temperature,
                  tools=tools,
              )

          


    def create_embedding(self, content) -> list[float]:

      embedd = self._safe_call(
                                   self.embedding_client.embeddings.create,
                                   model = settings.embedding_model,
                                   input = content,
                              )
      return embedd.data[0].embedding


    
    




