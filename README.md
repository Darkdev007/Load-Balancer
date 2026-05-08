# Load Balancer

A HTTP load balancer built from scratch in Python, implementing round robin scheduling, periodic health checks, and async request handling using asyncio.

---

## Problem It Solves

When a single server handles all incoming traffic it becomes a bottleneck — too many requests slow it down, and if it goes offline, everything breaks. A load balancer sits in front of multiple servers and distributes requests across them, ensuring no single server is overwhelmed and that traffic is automatically rerouted if a server goes down.

---

## How It Works

Client requests hit the load balancer on port 80. The load balancer picks the next healthy backend server using round robin and forwards the request. The response is passed back to the client. If a backend goes offline it is automatically removed from rotation and added back when it recovers.

```
curl → load balancer (port 80) → backend 8080
                               → backend 8081
                               → backend 8082
```

**Round Robin:**
```
request 1 → backend 8080
request 2 → backend 8081
request 3 → backend 8082
request 4 → backend 8080  ← wraps back
```

**Health Checks:**
```
every 10 seconds → GET / to each backend
200 OK           → keep in rotation
no response      → remove from rotation
comes back up    → add back to rotation
```

---

## Features

- Round robin load balancing across multiple backend servers
- Periodic health checks — removes offline servers automatically
- Re-adds recovered servers when they pass health checks again
- Returns `503 Service Unavailable` when all backends are down
- Returns `502 Bad Gateway` when a backend fails mid request
- Async request handling with asyncio — single thread handles multiple concurrent connections
- Structured logging with timestamps and log levels

---

## Tech Stack

| Component | Technology | Why |
|---|---|---|
| Server | `asyncio.start_server` | Non blocking, handles thousands of concurrent connections on one thread |
| Backend connection | `asyncio.open_connection` | Non blocking reader/writer replaces raw sockets |
| Health checks | Raw HTTP GET via asyncio | No dependencies, consistent with rest of codebase |
| Backend servers | `python -m http.server` | Simple built in HTTP server, no setup required |
| Logging | Python `logging` module | Timestamps, log levels, structured output |

---

## Project Structure

```
Load Balancer/
├── lb.py            — load balancer, round robin, health checks, async handling
├── test.py       — automated tests
├── server8080/
│   └── index.html   — backend server 1 content
├── server8081/
│   └── index.html   — backend server 2 content
├── server8082/
│   └── index.html   — backend server 3 content
└── README.md
```

---

## Running It

**Step 1 — Start the backend servers (three separate terminals):**

```bash
python -m http.server 8080 --directory server8080
python -m http.server 8081 --directory server8081
python -m http.server 8082 --directory server8082
```

**Step 2 — Start the load balancer:**

```bash
python lb.py
```

**Step 3 — Send a request:**

```bash
curl http://localhost/
```

Run it multiple times and you will see responses alternating between the three backends.

**Step 4 — Test concurrent requests:**

Create a `urls.txt` file:

```
url = "http://localhost"
url = "http://localhost"
url = "http://localhost"
url = "http://localhost"
url = "http://localhost"
url = "http://localhost"
```

Then run:

```bash
curl --parallel --parallel-immediate --parallel-max 3 --config urls.txt
```

**Step 5 — Test health checks:**

1. Kill one of the backend terminals with `Ctrl+C`
2. Wait 10 seconds and watch the load balancer remove it from rotation
3. Start it back up and watch it get added back after 10 seconds

---

## Key Design Decisions

**Asyncio over threading**

Each thread consumes memory and sits frozen waiting for a network response. Asyncio handles all connections on a single thread — when one connection is waiting for a backend response, the event loop switches to handle another connection instead of blocking. This means thousands of concurrent connections can be handled without thousands of threads sitting idle in memory.

**Two server lists**

`BACKENDS` holds all known servers and never changes. `healthy_backends` is a dynamic copy that servers are added to and removed from based on health check results. Round robin only routes to servers in `healthy_backends`. This separation means we always know the full list of servers to health check, even if they are all currently offline.

**asyncio.Lock for round robin**

The round robin counter is shared across all concurrent connections. An asyncio Lock ensures only one coroutine reads and increments the counter at a time, preventing two requests from being routed to the same backend simultaneously.

**Raw asyncio for health checks**

Rather than using a third party library, health checks are implemented using raw asyncio connections sending a manual HTTP GET request. This keeps the codebase dependency free and consistent with the rest of the implementation. If the connection fails or times out the backend is marked unhealthy.

**503 and 502 error handling**

If all backends are down the load balancer returns a proper `503 Service Unavailable` response instead of crashing. If a specific backend fails mid request a `502 Bad Gateway` is returned. This means the client always gets a meaningful HTTP response rather than a silent connection drop.

---

## Running the Tests

Make sure all three backends and the load balancer are running first, then:

```bash
pytest test.py -v
```

Tests cover:

- All backends are reachable
- Basic forwarding returns 200 OK
- Round robin alternates between backends correctly
- 503 is returned when all backends are down
- Concurrent clients all receive valid responses

---

## What I Learned

- How load balancers work at the TCP and HTTP level
- The difference between threading and async concurrency
- How raw HTTP requests and responses are structured using sockets
- How health checks keep traffic away from failing servers
- How round robin distributes load evenly across servers
- How asyncio reader/writer avoids blocking unlike raw socket recv()

---

## Author

Ayodele Oluwatobiloba Joshua  
GitHub: [@darkdev007](https://github.com/Darkdev007)  
LinkedIn: [Tobiloba Ayodele](https://linkedin.com/in/tobiloba-ayodele)
