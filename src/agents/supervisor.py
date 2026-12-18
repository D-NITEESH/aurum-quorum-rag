"""Master Supervisor loop (max 5 iterations) with Pydantic RouteDecision."""

import time
from typing import Any

from langchain_core.messages import HumanMessage, SystemMessage

from src.agents.schemas import RouteDecision, SupervisorResponse, TraceStep
from src.agents.specialists import PDFSpecialist, SQLSpecialist
from src.config import Settings, get_settings
from src.llm.client import get_llm

SUPERVISOR_SYSTEM_PROMPT = (
    "You are the Master Supervisor for a financial RAG system.\n"
    "You coordinate two specialists:\n"
    "- CALL_SQL_AGENT: queries PostgreSQL financial_metrics (AAPL, MSFT, TSLA, AMZN, GOOGL).\n"
    "- CALL_PDF_AGENT: searches annual-report PDFs (AAPL, MSFT, TSLA).\n"
    "Routing rule (O3): Route figures such as revenue, net income, and EPS to the SQL agent "
    "(CALL_SQL_AGENT); route risks, outlook, and qualitative explanations to the PDF agent "
    "(CALL_PDF_AGENT).\n"
    "Return a JSON RouteDecision with next_action in "
    "{CALL_PDF_AGENT, CALL_SQL_AGENT, FINISH}, instructions, and final_answer (when FINISH). "
    "Do not invent facts or numbers not present in specialist outputs."
)


class Supervisor:
    """Bounded 5-iteration supervisor coordinating PDF and SQL specialists."""

    def __init__(
        self,
        settings: Settings | None = None,
        router_llm: Any = None,
        pdf_agent: Any = None,
        sql_agent: Any = None,
    ) -> None:
        self.settings = settings or get_settings()
        self._router_llm = router_llm or get_llm(self.settings).with_structured_output(
            RouteDecision
        )
        self._pdf_agent = pdf_agent
        self._sql_agent = sql_agent

    def _get_pdf_agent(self) -> Any:
        if self._pdf_agent is None:
            self._pdf_agent = PDFSpecialist(self.settings)
        return self._pdf_agent

    def _get_sql_agent(self) -> Any:
        if self._sql_agent is None:
            self._sql_agent = SQLSpecialist(self.settings)
        return self._sql_agent

    def run(
        self, query: str, chat_history: list[dict] | None = None
    ) -> SupervisorResponse:
        """Run up to settings.supervisor_max_iterations routing steps."""
        t0 = time.perf_counter()
        trace: list[TraceStep] = []
        worker_notes: list[str] = []

        history_text = ""
        if chat_history:
            history_text = "\n".join(
                f"{m.get('role', 'user')}: {m.get('content', '')}" for m in chat_history
            )

        for iteration in range(1, self.settings.supervisor_max_iterations + 1):
            context_parts = [f"User query: {query}"]
            if history_text:
                context_parts.append(f"Prior chat history:\n{history_text}")
            if worker_notes:
                context_parts.append("Specialist outputs so far:\n" + "\n".join(worker_notes))

            decision: RouteDecision = self._router_llm.invoke(
                [
                    SystemMessage(content=SUPERVISOR_SYSTEM_PROMPT),
                    HumanMessage(content="\n\n".join(context_parts)),
                ]
            )

            if decision.next_action == "FINISH":
                answer = decision.final_answer or decision.instructions
                trace.append(
                    TraceStep(
                        iteration=iteration,
                        action="FINISH",
                        input=decision.instructions,
                        output=answer,
                    )
                )
                return SupervisorResponse(
                    answer=answer,
                    trace=trace,
                    cache_hit=False,
                    degraded=False,
                    latency_ms=round((time.perf_counter() - t0) * 1000, 2),
                )

            if decision.next_action == "CALL_PDF_AGENT":
                output = self._get_pdf_agent().run(decision.instructions)
            else:
                output = self._get_sql_agent().run(decision.instructions)

            worker_notes.append(f"[{decision.next_action}] {output}")
            trace.append(
                TraceStep(
                    iteration=iteration,
                    action=decision.next_action,
                    input=decision.instructions,
                    output=output,
                )
            )

        cap_answer = (
            "Reached maximum supervisor iterations (5). Latest findings:\n"
            + ("\n".join(worker_notes) if worker_notes else "No specialist output.")
        )
        return SupervisorResponse(
            answer=cap_answer,
            trace=trace,
            cache_hit=False,
            degraded=False,
            latency_ms=round((time.perf_counter() - t0) * 1000, 2),
        )
