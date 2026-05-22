import time
from mcp_client import McpClient
from utilities import AppLogger
from tests.mcp_stub import start_server


def test_integration_local_stub():
    received = []
    # start stub that will accept one request on an ephemeral port
    t, port = start_server(0, received)
    logger = AppLogger(lambda m: None)

    client = McpClient(logger=logger)
    client.url = f'http://localhost:{port}'
    client.token = None

    client.publish_event('device.provisioned', {'deviceId': 'integration-1'})
    time.sleep(0.5)

    assert len(received) == 1
    data = received[0]
    assert isinstance(data, dict)
    assert data.get('eventType') == 'device.provisioned'
