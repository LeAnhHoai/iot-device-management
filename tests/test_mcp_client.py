import json
import responses
import time
from mcp_client import McpClient
from utilities import AppLogger


class DummyLogger(AppLogger):
    def __init__(self):
        super().__init__(lambda m: None)


@responses.activate
def test_publish_event_success():
    logger = DummyLogger()
    responses.add(responses.POST, 'http://localhost:9000/events', json={'ok': True}, status=201)

    client = McpClient(logger=logger)
    client.url = 'http://localhost:9000'
    client.token = 'fake-token'
    client.retry_count = 1

    client.publish_event('device.provisioned', {'deviceId': 'dev123'})

    # allow background thread to run
    time.sleep(0.2)

    assert len(responses.calls) >= 1
