import logging
import os

from github import Github

logger = logging.getLogger("auto_devobserver.github")


def _get_github_client() -> Github:
    token = os.getenv("GITHUB_TOKEN")
    if not token:
        raise RuntimeError("GITHUB_TOKEN environment variable is not set")
    return Github(token)


def get_pr_diff(repo_name: str, pr_number: int) -> str:
    logger.info("Fetching diff for PR #%d in %s", pr_number, repo_name)
    gh = _get_github_client()
    repo = gh.get_repo(repo_name)
    pr = repo.get_pull(pr_number)

    diff_parts = []
    for file in pr.get_files():
        if file.patch:
            diff_parts.append(f"--- a/{file.filename}\n+++ b/{file.filename}\n{file.patch}")

    diff_text = "\n\n".join(diff_parts)
    logger.info("Fetched diff: %d files, %d chars", len(diff_parts), len(diff_text))
    return diff_text


def post_issue_comment(repo_name: str, issue_number: int, body: str) -> None:
    logger.info("Posting comment on issue #%d in %s", issue_number, repo_name)
    gh = _get_github_client()
    repo = gh.get_repo(repo_name)
    issue = repo.get_issue(issue_number)
    issue.create_comment(body)
    logger.info("Comment posted successfully on issue #%d", issue_number)


def post_pr_review_comment(repo_name: str, pr_number: int, body: str) -> None:
    logger.info("Posting review comment on PR #%d in %s", pr_number, repo_name)
    gh = _get_github_client()
    repo = gh.get_repo(repo_name)
    pr = repo.get_pull(pr_number)
    pr.create_issue_comment(body)
    logger.info("Review comment posted successfully on PR #%d", pr_number)
