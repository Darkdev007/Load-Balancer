import socket
import threading
import argparse
import time
import logging

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

#List of backend servers
BACKENDS = [
    ('127.0.0.1', 8080),
    ('127.0.0.1', 8081),
    ('127.0.0.1', 8082),
]

session = None

healthy_backends = list(BACKENDS)
# Round robin counter
current_backend = 0
lock = threading.Lock()

def get_next_backend():
    global current_backend
    with lock:
        if not healthy_backends:
            return None
        backend = healthy_backends[current_backend % len(healthy_backends)]
        current_backend = (current_backend + 1) % len(healthy_backends)
        return backend


def check_health(host, port, path):
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.settimeout(5)
        s.connect((host, port))

        request = f"GET {path} HTTP/1.1\r\nHost: {host}:{port}\r\nConnection: close\r\n\r\n"
        s.sendall(request.encode('utf-8'))

        response = b""
        while True:
            chunk = s.recv(4096)
            if not chunk:
                break
            response += chunk
        s.close()

        first_line = response.split(b'\r\n')[0].decode('utf-8')
        status_code = int(first_line.split(' ')[1])
        return status_code == 200

    except Exception:
        return False
    
def health_check_loop(period, path):
    while True:
        for backend in BACKENDS:
            host, port = backend
            is_healthy = check_health(host, port, path)

            with lock:
                if is_healthy and backend not in healthy_backends:
                    healthy_backends.append(backend)
                    logger.info(f"Backend {port} is back online - added back")
                elif not is_healthy and backend in healthy_backends:
                    healthy_backends.remove(backend)
                    logger.info(f"Backend {port} is offline - removed")
        logger.info(f"Healthy backends : {[b[1] for b in healthy_backends]}")
        time.sleep(period)



def forward_to_backend(data, backend):
    backend_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    backend_socket.connect(backend)
    backend_socket.sendall(data)

    response = b""
    while True:
        chunk = backend_socket.recv(4096)
        if not chunk:
            break
        response += chunk
    backend_socket.close()
    return response 

def handle_client(conn, addr):
    """
    A function that runs once per client where conn is the conection object for the specific client
    and addr is their IP and port ('127.0.0.1', 5432)
    with conn ensure the connection is automatically closed when the function finishes
    data = conn.recv(4096) recieves the connected data from the client, up to 4096 bytes
    """
    with conn:
        # 1. Receive request from curl
        data = conn.recv(4096)
        logger.info(f"Received request from {addr[0]}")
        logger.info(data.decode('utf-8', errors='replace'))

        # 2. Open a connection to the backend and forward the request
        backend = get_next_backend()
        
        if backend is None:
            error = (
                "HTTP/1.1 503 Service Unavailable\r\n"
                "Content-Type: text/plain\r\n"
                "Content-Length: 19\r\n"
                "\r\n"
                "No backends online."
            )
            conn.sendall(error.encode('utf-8'))
            return
        
        logger.info(f"Forwarding to backend {backend[1]}")

        response = forward_to_backend(data, backend)

        first_line = response.split(b'\r\n')[0].decode('utf-8')
        # log and forward the response back to curl
        logger.info(f"Response from server: {first_line}\n")
        conn.sendall(response)

def main():
    global session
    session = aiohttp.ClientSession()
    parser = argparse.ArgumentParser(description='Load Balancer')
    parser.add_argument('--health-check-period', type=int, default=10,
                        help = 'How often to health check backends in seconds')
    parser.add_argument('--health-check-path', type=str, default='/',
                        help='URL path to use for health checks')
    args = parser.parse_args()

    # Background thread to continously perform health check
    hc_thread = threading.Thread(target=health_check_loop, args=(args.health_check_period, args.health_check_path))
    hc_thread.daemon = True
    hc_thread.start()

    # Creating a TCP socket. like creating a phone
    s= socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    # Used to bypass the port still being in use when we stop and restart the program
    s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    # claims port 80, and the zeros mean accept connection from anywhere
    s.bind(('0.0.0.0', 80))
    # Start queuing incoming connections. 5 connections can sit in the queue
    s.listen(5)
    logger.info("Load balancer listening on port 80....")

    while True:
        conn, addr = s.accept()
        t = threading.Thread(target=handle_client, args=(conn,addr))
        t.daemon = True
        t.start()

if __name__ == '__main__':
    main()