import threading

import requests


class HttpClient:
    def __init__(self, logger) -> None:
        self.logger = logger

    def send_request(self, base_url: str, request_data: dict) -> None:
        if not base_url:
            self.logger.log("HTTP Base URL is empty.")
            return

        method = str(request_data.get("method", "POST")).upper()
        path = str(request_data.get("path", "/"))
        headers = request_data.get("headers", {})
        body = request_data.get("body", None)
        timeout = request_data.get("timeout", 10)

        url = f"{base_url.rstrip('/')}" + (path if path.startswith('/') else '/' + path)
        self.logger.log(f"Sending HTTP request: {method} {url}")

        def do_request() -> None:
            try:
                response = requests.request(
                    method=method,
                    url=url,
                    headers=headers,
                    json=body,
                    timeout=timeout,
                )
                preview = response.text[:2000]
                self.logger.log(
                    f"HTTP response: status={response.status_code}, "
                    f"reason={response.reason}, body={preview}"
                )

                # If this looks like a device provisioning call, publish MCP event asynchronously
                try:
                    is_provision = False
                    if '/provision' in path or 'provision' in (body or {}).get('action', ''):
                        is_provision = True
                    if is_provision:
                        try:
                            from mcp_client import McpClient
                            mc = McpClient(self.logger)
                            device_id = None
                            if isinstance(body, dict):
                                device_id = body.get('deviceId') or body.get('id')
                            event_payload = {
                                'deviceId': device_id,
                                'lifecycle': 'provisioned',
                                'metadata': body or {},
                            }
                            mc.publish_event('device.provisioned', event_payload)
                        except Exception:
                            # avoid raising from MCP integration; log and continue
                            self.logger.log('MCP publish scheduling failed (non-fatal)')
                except Exception:
                    pass

            except Exception as exc:
                self.logger.log(f"HTTP request error: {exc}")

        threading.Thread(target=do_request, daemon=True).start()
