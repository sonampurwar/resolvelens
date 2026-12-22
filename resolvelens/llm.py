"""LLM abstraction.

Two LLM tasks, plus an optional third:
  extract()        -> ComplaintData   (receives the document; ONE call)
  write_summary()  -> CaseSummary     (extracted data only; small call)
  write_email()    -> CustomerEmail   (only when EMAIL_MODE=llm; extracted data only)
"""
from __future__ import annotations

import logging
from abc import ABC, abstractmethod

from . import prompts
from .config import Settings
from .schemas import CaseSummary, ComplaintData, CustomerEmail

logger = logging.getLogger(__name__)


class BaseLLM(ABC):
    @abstractmethod
    def extract(self, document: str) -> ComplaintData: ...

    @abstractmethod
    def write_summary(self, data: ComplaintData) -> CaseSummary: ...

    @abstractmethod
    def write_email(self, data: ComplaintData) -> CustomerEmail: ...


class LangChainLLM(BaseLLM):
    def __init__(self, settings: Settings):
        from langchain_core.prompts import ChatPromptTemplate

        self._prompt = ChatPromptTemplate
        self.settings = settings
        self.model = self._build_model(settings)
        self.extract_chain = self._chain(prompts.EXTRACTION_SYSTEM, prompts.EXTRACTION_USER, ComplaintData)
        self.summary_chain = self._chain(prompts.SUMMARY_SYSTEM, prompts.SUMMARY_USER, CaseSummary)
        self.email_chain = self._chain(prompts.EMAIL_SYSTEM, prompts.EMAIL_USER, CustomerEmail)

    @staticmethod
    def _build_model(s: Settings):
        if s.provider == "openai":
            from langchain_openai import ChatOpenAI

            return ChatOpenAI(model=s.openai_model, temperature=0)
        if s.provider == "gemini":
            from langchain_google_genai import ChatGoogleGenerativeAI

            return ChatGoogleGenerativeAI(model=s.gemini_model, temperature=0)
        if s.provider == "ollama":
            from langchain_ollama import ChatOllama

            return ChatOllama(model=s.ollama_model, base_url=s.ollama_base_url, temperature=0)
        raise ValueError(f"Unknown provider: {s.provider}")

    def _chain(self, system: str, user: str, schema):
        prompt = self._prompt.from_messages([("system", system), ("human", user)])
        return prompt | self.model.with_structured_output(schema)

    def extract(self, document: str) -> ComplaintData:
        return self.extract_chain.invoke({"document": document})

    def write_summary(self, data: ComplaintData) -> CaseSummary:
        return self.summary_chain.invoke({"data": data.model_dump_json(indent=2)})

    def write_email(self, data: ComplaintData) -> CustomerEmail:
        return self.email_chain.invoke({
            "data": data.model_dump_json(indent=2),
            "company_name": self.settings.company_name,
            "team_name": self.settings.team_name,
        })


def get_llm(settings: Settings) -> BaseLLM:
    if settings.provider == "mock":
        from .mock_llm import MockLLM

        logger.warning("Using MOCK provider (rule-based, offline) - no real LLM is called.")
        return MockLLM()
    logger.info("Using provider=%s", settings.provider)
    return LangChainLLM(settings)
