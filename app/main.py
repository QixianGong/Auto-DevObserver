import hmac
import hashlib
import logging
import os

from dotenv import load_dotenv
from fastapi import FastAPI, Request, HTTPException, BackgroundTasks

from app.core.agent import process_issue_with_agent, process_pr_with_agent

load_dotenv()

logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO"),
    format="%(asctime)s | %(levelname)-7s | %(name)s | %(message)s",
)
logger = logging.getLogger("auto_devobserver.webhook")

app = FastAPI(
    title="Auto-DevObserver",
    description="Automated GitHub repository maintenance & code review powered by LLM Agent",
    version="0.1.0",
)


def verify_github_signature(payload_body: bytes, signature_header: str, secret: str) -> bool:
    if not signature_header:
        return False
    mac = hmac.new(secret.encode("utf-8"), msg=payload_body, digestmod=hashlib.sha256)
    expected = "sha256=" + mac.hexdigest()
    return hmac.compare_digest(expected, signature_header)


@app.get("/health")
async def health_check():
    return {"status": "ok", "service": "Auto-DevObserver"}


@app.post("/webhook")
async def github_webhook(request: Request, background_tasks: BackgroundTasks):
    webhook_secret = os.getenv("GITHUB_WEBHOOK_SECRET", "")

    payload_body = await request.body()
    signature = request.headers.get("X-Hub-Signature-256", "")

    if webhook_secret and not verify_github_signature(payload_body, signature, webhook_secret):
        logger.warning("Webhook signature verification failed")
        raise HTTPException(status_code=403, detail="Invalid webhook signature")

    try:
        payload = await request.json()
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid JSON payload")

    event_type = request.headers.get("X-GitHub-Event", "")
    delivery_id = request.headers.get("X-GitHub-Delivery", "unknown")

    logger.info(
        "Received GitHub event: type=%s, action=%s, delivery=%s",
        event_type,
        payload.get("action", "N/A"),
        delivery_id,
    )

    if event_type == "issues" and payload.get("action") == "opened":
        issue = payload["issue"]
        repo_name = payload["repository"]["full_name"]
        issue_number = issue["number"]
        issue_title = issue.get("title", "")
        issue_body = issue.get("body", "") or ""

        logger.info(
            "Dispatching Issue Agent: repo=%s, issue=#%d, title='%s'",
            repo_name, issue_number, issue_title[:60],
        )
        background_tasks.add_task(
            process_issue_with_agent,
            repo_name=repo_name,
            issue_number=issue_number,
            issue_title=issue_title,
            issue_body=issue_body,
        )
        return {"status": "accepted", "message": f"Issue #{issue_number} received, Agent is analyzing..."}

    elif event_type == "pull_request" and payload.get("action") in ("opened", "synchronize"):
        pr = payload["pull_request"]
        repo_name = payload["repository"]["full_name"]
        pr_number = pr["number"]
        pr_title = pr.get("title", "")

        logger.info(
            "Dispatching PR Security Agent: repo=%s, pr=#%d, title='%s', action=%s",
            repo_name, pr_number, pr_title[:60], payload["action"],
        )
        background_tasks.add_task(
            process_pr_with_agent,
            repo_name=repo_name,
            pr_number=pr_number,
            pr_title=pr_title,
        )
        return {"status": "accepted", "message": f"PR #{pr_number} received, code review initiated."}

    logger.debug("Ignoring event: type=%s, action=%s", event_type, payload.get("action", "N/A"))
    return {"status": "ignored", "message": f"Event '{event_type}' not handled."}
