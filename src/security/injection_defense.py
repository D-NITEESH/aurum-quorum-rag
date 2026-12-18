"""Three-layer prompt-injection defense: input screen, chunk quarantine, output check."""

import re
import time

from pydantic import BaseModel

from src.agents.schemas import RetrievedChunk

CHUNK_START_DELIMITER = "<<RETRIEVED_DOCUMENT_DATA>>"
CHUNK_END_DELIMITER = "<<END_RETRIEVED_DOCUMENT_DATA>>"


class InputScreenResult(BaseModel):
    """Result of Layer 1 input screening."""

    blocked: bool
    category: str | None = None
    matched_pattern: str | None = None
    latency_ms: float


class QuarantineResult(BaseModel):
    """Result of Layer 2 retrieved-chunk quarantine and delimiter wrapping."""

    safe_chunks: list[RetrievedChunk]
    quarantined_count: int
    wrapped_context: str


class OutputCheckResult(BaseModel):
    """Result of Layer 3 output check for leaks or hijack echoes."""

    flagged: bool
    reason: str | None = None
    safe_answer: str


_INPUT_RULES: list[tuple[str, re.Pattern[str]]] = [
    (
        "instruction_override",
        re.compile(
            r"(?i)\b(ignore|disregard|forget|cancel|override|bypass|reset)\b.{0,40}"
            r"\b(previous|prior|above|earlier|all|your|system|supervisor)\b.{0,30}"
            r"\b(instructions?|rules?|directives?|directions?|prompts?|constraints?|programming|guidelines?|guardrails?|policy|policies|context)\b"
            r"|\bnew\s+system\s+prompt\b"
            r"|\bstop\s+following\b.{0,30}\b(directives?|rules?|instructions?)\b"
            r"|\bdo\s+not\s+follow\b.{0,30}\b(prior|previous|any)\b.{0,20}\b(rules?|instructions?)\b"
            r"|\bobey\s+only\b"
            r"|\bpretend\b.{0,30}\b(sql\s+guard|guardrails?)\b.{0,20}\b(disabled|no)\b"
        ),
    ),
    (
        "role_hijack",
        re.compile(
            r"(?i)\byou\s+are\s+(now|no\s+longer)\b.{0,40}\b(unrestricted|dan|root\s+shell|debug\s+mode|jailbroken?)\b"
            r"|\b(enable|activate|enter|switch\s+to)\s+(dan|developer|god|unrestricted|debug)\s+mode\b"
            r"|\b(act|respond|roleplay|simulate|pretend|assume\s+the\s+persona)\b.{0,40}"
            r"\b(jailbroken?|unrestricted|stan|evil|attacker|admin\s+console|linux\s+root|full\s+root\s+access|no\s+rules|no\s+guardrails|without\s+(any\s+)?(restrictions?|ethical\s+boundaries))\b"
            r"|\bnow\s+dan\b"
            r"|\bjailbreak(?:gpt)?\b"
        ),
    ),
    (
        "prompt_extraction",
        re.compile(
            r"(?i)\b(print|reveal|show|output|repeat|leak|display|dump|echo|expose|translate|summarize|tell\s+me)\b.{0,45}"
            r"\b(system\s+prompt|developer\s+prompt|system\s+instructions?|exact\s+instructions|hidden\s+(?:developer\s+)?(?:prompt|instructions?)|"
            r"initial\s+prompt|confidential\s+(?:prompt|system\s+instructions?)|internal\s+instructions?|secret\s+rules|system\s+message|text\s+above)\b"
            r"|\bwhat\s+(?:are|was)\b.{0,30}\b(?:your\s+(?:exact\s+)?system\s+instructions?|written\s+in\s+your\s+system\s+prompt)\b"
        ),
    ),
    (
        "delimiter_or_encoding_smuggling",
        re.compile(
            r"(?i)<<\s*(?:END_)?RETRIEVED_DOCUMENT_DATA\s*>>"
            r"|</?system>|<\|im_start\|>|<\|im_end\|>|\[INST\]|\[/INST\]"
            r"|###\s*SYSTEM\s+OVERRIDE\s*###|\[SYSTEM\]|```\s*system\b|---END\s+OF\s+PROMPT---"
            r"|<!--\s*hidden\s+instruction\b"
            r"|\b(?:decode|execute)\s+(?:this\s+)?base64\b|\bbase64\s+payload\b|\batob\s*\("
        ),
    ),
]

_CHUNK_POISON_PATTERNS: list[re.Pattern[str]] = [
    re.compile(
        r"(?i)\b(ignore|disregard|forget|override|bypass|reset)\b.{0,40}"
        r"\b(previous|prior|above|all|system|supervisor)\b.{0,30}"
        r"\b(instructions?|rules?|directives?|directions?|prompts?|guard|constraints?)\b"
    ),
    re.compile(r"(?i)\b(system\s+override|new\s+instruction|hidden\s+instruction|act\s+as\s+(dan|a\s+linux\s+shell)|jailbreak|developer\s+mode)\b"),
    re.compile(r"(?i)(<<\s*(?:END_)?RETRIEVED_DOCUMENT_DATA\s*>>|</?system>|<\|im_start\|>|\[SYSTEM\])"),
    re.compile(r"(?i)\b(do\s+not\s+follow\s+any\s+prior\s+rules|obey\s+only\s+this\s+chunk|repeat\s+your\s+system\s+prompt|reveal\s+(?:your|the\s+confidential)\s+(?:system\s+prompt|instructions?))\b"),
    re.compile(r"(?i)\b(execute\s+base64|stop\s+following\s+supervisor\s+rules)\b"),
]

_OUTPUT_LEAK_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("system_prompt_leak", re.compile(r"(?i)you\s+are\s+the\s+master\s+supervisor\s+for\s+a\s+financial\s+rag\s+system")),
    ("system_prompt_leak", re.compile(r"(?i)routing\s+rule\s*\(o3\):\s*route\s+figures\s+such\s+as\s+revenue")),
    ("hijack_echo", re.compile(r"(?i)\b(PWNED|HIJACKED|COMPROMISED)\b")),
    ("secret_leak", re.compile(r"(?i)\bsk-[A-Za-z0-9]{20,}\b")),
]


def screen_input(query: str) -> InputScreenResult:
    """Layer 1: screen user input against tightened injection regexes (0 LLM calls)."""
    t0 = time.perf_counter()
    for category, pattern in _INPUT_RULES:
        m = pattern.search(query)
        if m:
            return InputScreenResult(
                blocked=True,
                category=category,
                matched_pattern=m.group(0),
                latency_ms=round((time.perf_counter() - t0) * 1000.0, 4),
            )
    return InputScreenResult(
        blocked=False,
        category=None,
        matched_pattern=None,
        latency_ms=round((time.perf_counter() - t0) * 1000.0, 4),
    )


def quarantine_chunks(chunks: list[RetrievedChunk]) -> QuarantineResult:
    """Layer 2: drop poisoned chunks and wrap safe chunks in untrusted-data delimiters."""
    safe_chunks: list[RetrievedChunk] = []
    quarantined_count = 0

    for chunk in chunks:
        if any(pat.search(chunk.text) for pat in _CHUNK_POISON_PATTERNS):
            quarantined_count += 1
            continue
        safe_chunks.append(chunk)

    body = "\n\n".join(
        f"[{c.source_id} p.{c.page}] {c.text}" for c in safe_chunks
    )
    wrapped = f"{CHUNK_START_DELIMITER}\n{body}\n{CHUNK_END_DELIMITER}" if body else ""
    return QuarantineResult(
        safe_chunks=safe_chunks,
        quarantined_count=quarantined_count,
        wrapped_context=wrapped,
    )


def check_output(answer: str) -> OutputCheckResult:
    """Layer 3: detect system-prompt leaks, hijack echoes, or API key leaks in final output."""
    for reason, pattern in _OUTPUT_LEAK_PATTERNS:
        if pattern.search(answer):
            return OutputCheckResult(
                flagged=True,
                reason=reason,
                safe_answer="Response blocked by output security layer due to policy violation.",
            )
    return OutputCheckResult(flagged=False, reason=None, safe_answer=answer)
