import argparse
import asyncio
import logging
import aiohttp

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
lock = asyncio.Lock()

async def get_next_backend():
    global current_backend
    async with lock:
        if not healthy_backends:
            return None
        backend = healthy_backends[current_backend % len(healthy_backends)]
        current_backend = (current_backend + 1) % len(healthy_backends)
        return backend


async def check_health(host, port, path):
    try:
        reader, writer = await asyncio.open_connection(host, port)
        request = f"GET {path} HTTP/1.1\r\nHost: {host}:{port}\r\nConnection: close\r\n\r\n"
        writer.write(request.encode())
        await writer.drain()

        response = await reader.read(4096)
        writer.close()
        await writer.wait_closed()

        first_line = response.split(b'\r\n')[0].decode('utf-8')
        status_code = int(first_line.split(' ')[1])
        return status_code == 200

    except Exception:
        return False
    
async def health_check_loop(period, path):
    global healthy_backends
    while True:
        for backend in BACKENDS:
            host, port = backend
            is_healthy = await check_health(host, port, path)

            async with lock:
                if is_healthy and backend not in healthy_backends:
                    healthy_backends.append(backend)
                    logger.info(f"Backend {port} is back online - added back")
                elif not is_healthy and backend in healthy_backends:
                    healthy_backends.remove(backend)
                    logger.info(f"Backend {port} is offline - removed")
        logger.info(f"Healthy backends : {[b[1] for b in healthy_backends]}")
        await asyncio.sleep(period)



async def forward_to_backend(data, backend):
    host, port = backend
    
    # Parse the request to get the path
    request_line = data.decode('utf-8', errors='replace').split('\r\n')[0]
    method, path, _ = request_line.split(' ')
    
    url = f'http://{host}:{port}{path}'
    
    async with session.get(url) as response:
        body = await response.read()
        
        # Build HTTP response to send back to curl
        status_line = f'HTTP/1.1 {response.status} {response.reason}\r\n'
        headers = ''.join(f'{k}: {v}\r\n' for k, v in response.headers.items())
        return status_line.encode() + headers.encode() + b'\r\n' + body



async def handle_client(client_reader, client_writer):
    addr = client_writer.get_extra_info('peername')
    try:
        data = await client_reader.read(4096)
        logger.info(f"Received request from {addr[0]}")
        logger.info(data.decode('utf-8', errors='replace'))

        
        backend = await get_next_backend()
        
        if backend is None:
            error = (
                "HTTP/1.1 503 Service Unavailable\r\n"
                "Content-Type: text/plain\r\n"
                "Content-Length: 19\r\n"
                "\r\n"
                "No backends online."
            )
            client_writer.write(error.encode())
            await client_writer.drain()
            return
        
        logger.info(f"Forwarding to backend {backend[1]}")

        try:
            response = await forward_to_backend(data, backend)
        except Exception as e:
            print(f"Failed to connect to backend {backend[1]} : {e}")
            error = (
                "HTTP/1.1 502 Bad Gateway\r\n"
                "Content-Type: text/plain\r\n"
                "Content-Length: 11\r\n"
                "\r\n"
                "Bad Gateway"
            )
            client_writer.write(error.encode())
            await client_writer.drain()
            return 


        first_line = response.split(b'\r\n')[0].decode('utf-8')
        # log and forward the response back to curl
        logger.info(f"Response from server: {first_line}\n")
        client_writer.write(response)
        await client_writer.drain()
    finally:
        client_writer.close()
        await client_writer.wait_closed()

async def main():
    global session
    session = aiohttp.ClientSession()
    parser = argparse.ArgumentParser(description='Load Balancer')
    parser.add_argument('--health-check-period', type=int, default=10,
                        help = 'How often to health check backends in seconds')
    parser.add_argument('--health-check-path', type=str, default='/',
                        help='URL path to use for health checks')
    args = parser.parse_args()

    # Background thread to continously perform health check
    asyncio.create_task(health_check_loop(args.health_check_period, args.health_check_path))

    # Start the server
    server = await asyncio.start_server(handle_client, '0.0.0.0', 80)
    logger.info("Load balancer listening on port 80....")

    try:
        async with server:
            await server.serve_forever()
    finally:
        await session.close()

    

if __name__ == '__main__':
    asyncio.run(main())