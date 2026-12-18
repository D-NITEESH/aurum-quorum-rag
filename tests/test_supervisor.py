"""Stub-LLM tests for the Master Supervisor loop."""

from src.agents.schemas import RouteDecision
from src.agents.supervisor import Supervisor
from src.config import Settings


class _StubRouterLLM:
    def __init__(self, decisions: list[RouteDecision]) -> None:
        self._decisions = list(decisions)
        self.calls = 0

    def invoke(self, _messages: list) -> RouteDecision:
        idx = min(self.calls, len(self._decisions) - 1)
        self.calls += 1
        return self._decisions[idx]


class _StubSpecialist:
    def __init__(self, output: str) -> None:
        self.output = output
        self.calls = 0

    def run(self, _instructions: str) -> str:
        self.calls += 1
        return self.output


def test_supervisor_pdf_only() -> None:
    """Supervisor routes to PDF agent once and finishes."""
    router = _StubRouterLLM(
        [
            RouteDecision(next_action="CALL_PDF_AGENT", instructions="Find AAPL risks."),
            RouteDecision(
                next_action="FINISH",
                instructions="Done",
                final_answer="Apple cites component supply risks.",
            ),
        ]
    )
    pdf = _StubSpecialist("Component supply risk on p.6.")
    sql = _StubSpecialist("unused")
    sup = Supervisor(Settings(_env_file=None), router_llm=router, pdf_agent=pdf, sql_agent=sql)

    resp = sup.run("What risks does Apple face?")
    assert resp.answer == "Apple cites component supply risks."
    assert pdf.calls == 1
    assert sql.calls == 0
    assert [t.action for t in resp.trace] == ["CALL_PDF_AGENT", "FINISH"]


def test_supervisor_sql_only() -> None:
    """Supervisor routes to SQL agent once and finishes."""
    router = _StubRouterLLM(
        [
            RouteDecision(next_action="CALL_SQL_AGENT", instructions="Get AAPL Q4 2026 revenue."),
            RouteDecision(
                next_action="FINISH",
                instructions="Done",
                final_answer="AAPL Q4 2026 revenue was 114,477 million.",
            ),
        ]
    )
    pdf = _StubSpecialist("unused")
    sql = _StubSpecialist("revenue_millions=114477")
    sup = Supervisor(Settings(_env_file=None), router_llm=router, pdf_agent=pdf, sql_agent=sql)

    resp = sup.run("What was AAPL revenue in Q4 2026?")
    assert "114,477" in resp.answer
    assert sql.calls == 1
    assert pdf.calls == 0


def test_supervisor_both() -> None:
    """Supervisor calls both SQL and PDF agents before finishing."""
    router = _StubRouterLLM(
        [
            RouteDecision(next_action="CALL_SQL_AGENT", instructions="Get AAPL revenue."),
            RouteDecision(next_action="CALL_PDF_AGENT", instructions="Get AAPL risks."),
            RouteDecision(
                next_action="FINISH",
                instructions="Done",
                final_answer="Revenue 114,477M; supply chain risk.",
            ),
        ]
    )
    pdf = _StubSpecialist("Supply chain risk.")
    sql = _StubSpecialist("114,477M")
    sup = Supervisor(Settings(_env_file=None), router_llm=router, pdf_agent=pdf, sql_agent=sql)

    resp = sup.run("Compare AAPL revenue and explain its risks.")
    assert sql.calls == 1
    assert pdf.calls == 1
    assert [t.action for t in resp.trace] == ["CALL_SQL_AGENT", "CALL_PDF_AGENT", "FINISH"]


def test_supervisor_max_5_iterations() -> None:
    """Supervisor stops after 5 iterations even if LLM never returns FINISH."""
    router = _StubRouterLLM(
        [RouteDecision(next_action="CALL_SQL_AGENT", instructions="Query again")] * 10
    )
    sql = _StubSpecialist("row")
    sup = Supervisor(
        Settings(_env_file=None),
        router_llm=router,
        pdf_agent=_StubSpecialist("unused"),
        sql_agent=sql,
    )

    resp = sup.run("Loop forever?")
    assert len(resp.trace) == 5
    assert "maximum supervisor iterations" in resp.answer.lower()


def test_o3_routing_rule_cases() -> None:
    """APPROVED ADDITION O3: prompt routes figures to SQL and risks/outlook/explanations to PDF."""
    from src.agents.supervisor import SUPERVISOR_SYSTEM_PROMPT

    prompt_lower = SUPERVISOR_SYSTEM_PROMPT.lower()
    assert "revenue" in prompt_lower
    assert "net income" in prompt_lower
    assert "eps" in prompt_lower
    assert "call_sql_agent" in prompt_lower
    assert "risks" in prompt_lower
    assert "outlook" in prompt_lower
    assert "call_pdf_agent" in prompt_lower

    sql_router = _StubRouterLLM(
        [
            RouteDecision(next_action="CALL_SQL_AGENT", instructions="Query revenue and EPS."),
            RouteDecision(next_action="FINISH", instructions="Done", final_answer="114,477M"),
        ]
    )
    sup_sql = Supervisor(
        Settings(_env_file=None),
        router_llm=sql_router,
        pdf_agent=_StubSpecialist("unused"),
        sql_agent=_StubSpecialist("114,477M"),
    )
    assert sup_sql.run("What was AAPL revenue and EPS in Q4 2026?").trace[0].action == "CALL_SQL_AGENT"

    pdf_router = _StubRouterLLM(
        [
            RouteDecision(next_action="CALL_PDF_AGENT", instructions="Search risks and outlook."),
            RouteDecision(next_action="FINISH", instructions="Done", final_answer="Supply risks."),
        ]
    )
    sup_pdf = Supervisor(
        Settings(_env_file=None),
        router_llm=pdf_router,
        pdf_agent=_StubSpecialist("Supply risks."),
        sql_agent=_StubSpecialist("unused"),
    )
    assert sup_pdf.run("Explain Apple's supply chain risks and outlook.").trace[0].action == "CALL_PDF_AGENT"
