import socket
import threading

def handle_client(conn,addr):
    with conn:
        data = conn.recv(4096)
        print(f"Receieved request from {addr[0]}")
        print(data.decode('utf-8', errors='replace'))

        body = "Hello From Backend Server"
        response = (
            "HTTP/1.1 200 OK\r\n"
            "Content-Type: text/plain\r\n"
            f"Content-Length: {len(body)}\r\n"
            "Connection: close\r\n"
            "\r\n"
            f"{body}"
        )
        conn.sendall(response.encode('utf-8'))
        print("Replied with a hello message\n")

def main():
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    s.bind(('127.0.0.1', 8080))
    s.listen(5)
    print("Backend server listening on port 8080")

    while True:
        conn, addr = s.accept()
        t = threading.Thread(target=handle_client, args=(conn,addr))
        t.daemon = True
        t.start()


if __name__ == '__main__':
    main()