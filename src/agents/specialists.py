"""PDF and SQL specialist agents using LangChain tool-calling."""

from langchain.agents import AgentExecutor, create_tool_calling_agent
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain_core.tools import StructuredTool

from src.agents.schemas import PDFSearchInput, SQLQueryInput
from src.agents.tools import pdf_search_tool, sql_executor_tool
from src.config import Settings, get_settings
from src.llm.client import get_llm

PDF_SYSTEM_PROMPT = (
    "You are a financial document research specialist. "
    "Use the pdf_search_tool to retrieve relevant passages from the annual reports "
    "(AAPL, MSFT, TSLA). Cite source_id and page numbers in your response. "
    "If the tool returns an error, report it explicitly without inventing facts."
)

SQL_SYSTEM_PROMPT = (
    "You are a financial SQL analytics specialist. "
    "You have access to PostgreSQL tables:\n"
    "1. companies(ticker, name)\n"
    "2. financial_metrics(ticker, quarter, revenue_millions, net_income_millions, eps, "
    "source_url, fetched_on)\n"
    "Tickers in SQL: AAPL, MSFT, TSLA, AMZN, GOOGL.\n"
    "Use sql_executor_tool with a read-only SELECT or WITH query to answer the request. "
    "If the tool returns truncated=True, mention that results were capped at 50 rows. "
    "If the tool returns an error, report it explicitly without inventing numbers."
)


class PDFSpecialist:
    """LangChain tool-calling specialist for annual-report PDF research."""

    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()
        llm = get_llm(self.settings)
        tool = StructuredTool.from_function(
            func=lambda query: pdf_search_tool(query, settings=self.settings).model_dump_json(),
            name="pdf_search_tool",
            description="Search annual-report PDFs using hybrid dense/BM25 retrieval and reranking.",
            args_schema=PDFSearchInput,
        )
        prompt = ChatPromptTemplate.from_messages(
            [
                ("system", PDF_SYSTEM_PROMPT),
                ("human", "{input}"),
                MessagesPlaceholder(variable_name="agent_scratchpad"),
            ]
        )
        agent = create_tool_calling_agent(llm, [tool], prompt)
        self._executor = AgentExecutor(agent=agent, tools=[tool], verbose=False, max_iterations=4)

    def run(self, instructions: str) -> str:
        """Execute the PDF specialist on the given instructions."""
        result = self._executor.invoke({"input": instructions})
        return str(result["output"])


class SQLSpecialist:
    """LangChain tool-calling specialist for PostgreSQL financial analytics."""

    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()
        llm = get_llm(self.settings)
        tool = StructuredTool.from_function(
            func=lambda sql: sql_executor_tool(sql, settings=self.settings).model_dump_json(),
            name="sql_executor_tool",
            description="Execute a read-only PostgreSQL SELECT/WITH query on financial_metrics.",
            args_schema=SQLQueryInput,
        )
        prompt = ChatPromptTemplate.from_messages(
            [
                ("system", SQL_SYSTEM_PROMPT),
                ("human", "{input}"),
                MessagesPlaceholder(variable_name="agent_scratchpad"),
            ]
        )
        agent = create_tool_calling_agent(llm, [tool], prompt)
        self._executor = AgentExecutor(agent=agent, tools=[tool], verbose=False, max_iterations=4)

    def run(self, instructions: str) -> str:
        """Execute the SQL specialist on the given instructions."""
        result = self._executor.invoke({"input": instructions})
        return str(result["output"])
