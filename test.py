import requests

BACKENDS = [
    ('127.0.0.1', 8080),
    ('127.0.0.1', 8081),
    ('127.0.0.1', 8082),
]

# test the load balancer
def test_basic_forwarding():
    """A request to the load balancer should come back with a 200 OK. """
    response = requests.get("http://localhost/")
    assert response.status_code == 200

# test the backends
def test_backends():
    for host, port in BACKENDS:
        response = requests.get(f'http://{host}:{port}')
        assert response.status_code == 200

# test round robin
def test_round_robin():
    responses = []
    for _ in range(3):
        response = requests.get('http://localhost')
        responses.append(response.text)

    assert responses[0] != responses[1]
    assert responses[1] != responses[2]
    assert responses[0] != responses[2]