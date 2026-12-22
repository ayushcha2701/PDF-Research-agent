##We are going to create a reusable LLM client that handles communication 
# between our application and the language model
##Instead of writing the connection logic separately in every component, 
# we create a centralized LLM client.


from langfuse.openai import OpenAI, AsyncOpenAI
from app.core.config import settings
from openai.types.chat import ChatCompletion
from openai import APIConnectionError
from openai import APITimeoutError
from openai import AuthenticationError
from openai import NotFoundError
from openai import RateLimitError
from openai import OpenAIError


def to_runtime_error(error: OpenAIError) -> RuntimeError:
    """Turn an OpenAI SDK error into a RuntimeError with a short message for the user."""
    # APITimeoutError is a kind of APIConnectionError, so it must be checked first
    if isinstance(error, APITimeoutError):
        return RuntimeError("LLM request timed out")
    if isinstance(error, APIConnectionError):
        return RuntimeError("Unable to connect to the LLM server")
    if isinstance(error, NotFoundError):
        return RuntimeError("Requested model or resource not found")
    if isinstance(error, RateLimitError):
        return RuntimeError("API rate limit exceeded")
    if isinstance(error, AuthenticationError):
        return RuntimeError("Invalid API credentials")
    return RuntimeError("Service Unavailable")


class LLMClient:

    def __init__(self):
      
      self.client = OpenAI(
            base_url  = settings.llm_base_url,
            timeout =settings.llm_timeout,
            api_key= settings.api_key
        )
      
      # chat is async so one slow model call does not block the whole web server
      self.async_client = AsyncOpenAI(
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
        except OpenAIError as error:
            raise to_runtime_error(error) from error

    async def _safe_call_async(self, func, **kwargs):
        try:
            return await func(**kwargs)
        except OpenAIError as error:
            raise to_runtime_error(error) from error


    async def chat(self, messages: list, tools: list | None = None) -> ChatCompletion:
         return await self._safe_call_async(
                  self.async_client.chat.completions.create,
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


    
    




