import os
import json
import threading
import time
import uuid
from typing import Any, Dict, Optional

import requests
from datetime import datetime

from utilities import AppLogger

DEFAULT_RETRY_COUNT = 3
DEFAULT_BACKOFF_FACTOR = 0.5


class McpClient:
    def __init__(self, logger: Optional[AppLogger] = None):
        self.logger = logger or AppLogger(lambda m: None)
        self.enabled = os.getenv("MCP_ENABLED", "true").lower() != "false"
        self.url = os.getenv("MCP_URL")
        self.token = os.getenv("MCP_TOKEN") or os.getenv("JIRA_API_TOKEN")
        # Try reading .vscode/mcp.json for defaults if not set
        try:
            if (not self.url or not self.token) and os.path.exists('.vscode/mcp.json'):
                with open('.vscode/mcp.json', 'r', encoding='utf-8') as fh:
                    cfg = json.load(fh)
                # gentle parsing for known shape
                servers = cfg.get('servers', {})
                if not self.url and servers:
                    first = next(iter(servers.values()))
                    self.url = first.get('url')
                if not self.token:
                    inputs = cfg.get('inputs', [])
                    if inputs:
                        # look for env or value field
                        for inp in inputs:
                            if inp.get('env') in ("MCP_TOKEN", "JIRA_API_TOKEN"):
                                self.token = inp.get('value')
                                break
                        if not self.token:
                            # fallback to first input value
                            self.token = inputs[0].get('value')
        except Exception:
            # fail quietly — don't expose secrets
            pass

        self.retry_count = int(os.getenv('MCP_RETRY_COUNT', DEFAULT_RETRY_COUNT))
        self.backoff_factor = float(os.getenv('MCP_BACKOFF_FACTOR', DEFAULT_BACKOFF_FACTOR))

    def _log(self, message: str) -> None:
        # never log secrets
        if 'token' in message.lower() or 'authorization' in message.lower():
            self.logger.log('[MCP] (redacted)')
        else:
            self.logger.log(f"[MCP] {message}")

    def publish_event(self, event_type: str, payload: Dict[str, Any]) -> None:
        if not self.enabled:
            self._log('MCP disabled via MCP_ENABLED')
            return
        if not self.url:
            self._log('MCP_URL not configured; skipping publish')
            return

        # copy payload and ensure timestamp
        event = dict(payload)
        event.setdefault('lifecycle', 'provisioned')
        event.setdefault('timestamp', datetime.utcnow().isoformat() + 'Z')

        thread = threading.Thread(target=self._send_with_retries, args=(event_type, event), daemon=True)
        thread.start()

    def _send_with_retries(self, event_type: str, event: Dict[str, Any]) -> None:
        url = self.url.rstrip('/') + '/events'
        headers = {'Content-Type': 'application/json'}
        if self.token:
            headers['Authorization'] = f"Bearer {self.token}"
        # idempotency
        idempotency_key = event.get('id') or str(uuid.uuid4())
        headers['X-Idempotency-Key'] = idempotency_key

        payload = {
            'eventType': event_type,
            'data': event,
        }

        attempt = 0
        while attempt <= self.retry_count:
            try:
                self._log(f"attempting publish event (attempt {attempt+1}) {event_type}")
                resp = requests.post(url, headers=headers, json=payload, timeout=5)
                if 200 <= resp.status_code < 300:
                    self._log(f"publish succeeded status={resp.status_code}")
                    return
                # treat 4xx as permanent
                if 400 <= resp.status_code < 500:
                    self._log(f"publish permanent failure status={resp.status_code}")
                    return
                self._log(f"publish transient failure status={resp.status_code}")
            except Exception as exc:
                self._log(f"publish error: {exc}")
            attempt += 1
            sleep_time = self.backoff_factor * (2 ** (attempt - 1))
            time.sleep(sleep_time)
        self._log('publish exhausted retries, queued for later (not implemented)')
