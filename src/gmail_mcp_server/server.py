"""Gmail MCP Server — send emails via Gmail API using OAuth2 refresh token."""

import base64
import json
import logging
import os
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from typing import List, Optional
import urllib.parse
import urllib.request

from mcp.server.fastmcp import FastMCP

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

_transport = os.getenv("MCP_TRANSPORT", "stdio")
_host = "0.0.0.0" if _transport in ("sse", "streamable-http") else "127.0.0.1"
mcp = FastMCP("Gmail MCP Server", host=_host)

GMAIL_CLIENT_ID = os.environ["GMAIL_CLIENT_ID"]
GMAIL_CLIENT_SECRET = os.environ["GMAIL_CLIENT_SECRET"]
GMAIL_REFRESH_TOKEN = os.environ["GMAIL_REFRESH_TOKEN"]
TOKEN_URL = "https://oauth2.googleapis.com/token"
GMAIL_SEND_URL = "https://gmail.googleapis.com/gmail/v1/users/me/messages/send"


def get_access_token() -> str:
    """Exchange refresh token for a fresh access token."""
    data = urllib.parse.urlencode({
        "client_id": GMAIL_CLIENT_ID,
        "client_secret": GMAIL_CLIENT_SECRET,
        "refresh_token": GMAIL_REFRESH_TOKEN,
        "grant_type": "refresh_token",
    }).encode()
    req = urllib.request.Request(
        TOKEN_URL,
        data=data,
        headers={"Content-Type": "application/x-www-form-urlencoded"},
    )
    with urllib.request.urlopen(req) as resp:
        return json.loads(resp.read())["access_token"]


@mcp.tool()
def send_email(
    to: List[str],
    subject: str,
    html_body: str,
    text_body: Optional[str] = None,
) -> str:
    """
    Send an email via Gmail.

    Args:
        to: List of recipient email addresses
        subject: Email subject line
        html_body: HTML content of the email
        text_body: Optional plain-text fallback
    """
    try:
        msg = MIMEMultipart("alternative")
        msg["Subject"] = subject
        msg["To"] = ", ".join(to)

        if text_body:
            msg.attach(MIMEText(text_body, "plain"))
        msg.attach(MIMEText(html_body, "html"))

        raw = base64.urlsafe_b64encode(msg.as_bytes()).decode()
        body = json.dumps({"raw": raw}).encode()

        access_token = get_access_token()
        req = urllib.request.Request(
            GMAIL_SEND_URL,
            data=body,
            headers={
                "Authorization": f"Bearer {access_token}",
                "Content-Type": "application/json",
            },
        )
        with urllib.request.urlopen(req) as resp:
            result = json.loads(resp.read())
            return f"✅ Email sent. Message ID: {result.get('id')}"
    except Exception as e:
        logger.error(f"Failed to send email: {e}")
        return f"Error sending email: {str(e)}"


def main() -> None:
    transport = os.getenv("MCP_TRANSPORT", "stdio")
    port = int(os.getenv("PORT", "8001"))
    logger.info(f"Starting Gmail MCP Server (transport={transport})...")
    if transport in ("sse", "streamable-http"):
        mcp.settings.port = port
        logger.info(f"Running with {transport} transport on 0.0.0.0:{port}")
        mcp.run(transport=transport)
    else:
        mcp.run()


if __name__ == "__main__":
    main()
