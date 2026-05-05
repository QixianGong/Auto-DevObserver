import logging
import os
import time

from langchain_openai import ChatOpenAI
from langchain_core.messages import SystemMessage, HumanMessage

from app.core.github_client import get_pr_diff, post_issue_comment, post_pr_review_comment
from app.core.rag_builder import retrieve_relevant_code
from app.tools.security_scan import apply_security_rules
from app.prompts.templates import (
    ISSUE_ANALYSIS_SYSTEM_PROMPT,
    ISSUE_ANALYSIS_HUMAN_PROMPT,
    PR_REVIEW_SYSTEM_PROMPT,
    PR_REVIEW_HUMAN_PROMPT,
)

logger = logging.getLogger("auto_devobserver.agent")


def _build_llm() -> ChatOpenAI:
    return ChatOpenAI(
        model=os.getenv("LLM_MODEL", "gpt-4o"),
        api_key=os.getenv("LLM_API_KEY"),
        base_url=os.getenv("LLM_BASE_URL", "https://api.openai.com/v1"),
        temperature=0.1,
        max_tokens=4096,
    )


def process_issue_with_agent(
    repo_name: str,
    issue_number: int,
    issue_title: str,
    issue_body: str,
) -> None:
    start_ts = time.time()
    logger.info(
        "[IssueAgent] START | repo=%s issue=#%d title='%s'",
        repo_name, issue_number, issue_title[:80],
    )

    try:
        search_query = f"{issue_title} {issue_body[:500]}"
        retrieved_chunks = retrieve_relevant_code(repo_name, search_query, top_k=5)
        logger.info(
            "[IssueAgent] RAG retrieval complete | chunks=%d, query='%s'",
            len(retrieved_chunks), search_query[:60],
        )

        code_context = "\n\n---\n\n".join(
            f"**{chunk['file_path']}** (lines {chunk['start_line']}-{chunk['end_line']}):\n```python\n{chunk['code']}\n```"
            for chunk in retrieved_chunks
        ) if retrieved_chunks else "No relevant code found in vector store."

        llm = _build_llm()
        messages = [
            SystemMessage(content=ISSUE_ANALYSIS_SYSTEM_PROMPT),
            HumanMessage(content=ISSUE_ANALYSIS_HUMAN_PROMPT.format(
                issue_title=issue_title,
                issue_body=issue_body,
                retrieved_code=code_context,
            )),
        ]

        logger.info("[IssueAgent] Invoking LLM for reasoning...")
        response = llm.invoke(messages)
        analysis_result = response.content

        token_usage = response.usage_metadata or {}
        elapsed = time.time() - start_ts
        logger.info(
            "[IssueAgent] LLM response received | tokens_in=%s tokens_out=%s elapsed=%.2fs",
            token_usage.get("input_tokens", "N/A"),
            token_usage.get("output_tokens", "N/A"),
            elapsed,
        )

        post_issue_comment(repo_name, issue_number, analysis_result)
        logger.info(
            "[IssueAgent] DONE | repo=%s issue=#%d comment posted, total_time=%.2fs",
            repo_name, issue_number, time.time() - start_ts,
        )

    except Exception:
        logger.exception("[IssueAgent] FAILED | repo=%s issue=#%d", repo_name, issue_number)


def process_pr_with_agent(
    repo_name: str,
    pr_number: int,
    pr_title: str,
) -> None:
    start_ts = time.time()
    logger.info(
        "[SecurityAgent] START | repo=%s pr=#%d title='%s'",
        repo_name, pr_number, pr_title[:80],
    )

    try:
        diff_content = get_pr_diff(repo_name, pr_number)
        logger.info(
            "[SecurityAgent] PR diff fetched | length=%d chars",
            len(diff_content),
        )

        diff_summary = diff_content[:3000]
        search_query = f"{pr_title} {diff_summary}"
        retrieved_chunks = retrieve_relevant_code(repo_name, search_query, top_k=8)
        logger.info(
            "[SecurityAgent] RAG retrieval complete | chunks=%d",
            len(retrieved_chunks),
        )

        code_context = "\n\n---\n\n".join(
            f"**{chunk['file_path']}** (lines {chunk['start_line']}-{chunk['end_line']}):\n```python\n{chunk['code']}\n```"
            for chunk in retrieved_chunks
        ) if retrieved_chunks else "No relevant AST context found."

        rule_based_findings = apply_security_rules(diff_content)
        if rule_based_findings:
            logger.warning(
                "[SecurityAgent] Rule-based scan found %d potential issues",
                len(rule_based_findings),
            )

        llm = _build_llm()
        messages = [
            SystemMessage(content=PR_REVIEW_SYSTEM_PROMPT),
            HumanMessage(content=PR_REVIEW_HUMAN_PROMPT.format(
                pr_title=pr_title,
                pr_diff=diff_content[:6000],
                retrieved_code=code_context,
                rule_findings="\n".join(f"- {f}" for f in rule_based_findings) if rule_based_findings else "None",
            )),
        ]

        logger.info("[SecurityAgent] Invoking LLM for security review...")
        response = llm.invoke(messages)
        review_result = response.content

        token_usage = response.usage_metadata or {}
        elapsed = time.time() - start_ts
        logger.info(
            "[SecurityAgent] LLM response received | tokens_in=%s tokens_out=%s elapsed=%.2fs",
            token_usage.get("input_tokens", "N/A"),
            token_usage.get("output_tokens", "N/A"),
            elapsed,
        )

        post_pr_review_comment(repo_name, pr_number, review_result)
        logger.info(
            "[SecurityAgent] DONE | repo=%s pr=#%d review posted, total_time=%.2fs",
            repo_name, pr_number, time.time() - start_ts,
        )

    except Exception:
        logger.exception("[SecurityAgent] FAILED | repo=%s pr=#%d", repo_name, pr_number)
