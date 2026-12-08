#!/usr/bin/env python3
"""Pair a diag-router TCP client with a QCSuper TCP client.

diag-router only initiates TCP connections, while QCSuper's TcpConnector does
the same.  This small broker accepts one of each and relays their byte streams.
"""

import selectors
import socket
import sys


def accept_one(port: int, label: str) -> socket.socket:
    listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    listener.bind(("0.0.0.0", port))
    listener.listen(1)
    print(f"waiting for {label} on {port}", flush=True)
    conn, address = listener.accept()
    listener.close()
    print(f"{label} connected from {address[0]}:{address[1]}", flush=True)
    return conn


def main() -> None:
    if len(sys.argv) != 3:
        raise SystemExit(f"usage: {sys.argv[0]} ROUTER_PORT QCSUPER_PORT")

    router = accept_one(int(sys.argv[1]), "diag-router")
    qcsuper = accept_one(int(sys.argv[2]), "QCSuper")
    selector = selectors.DefaultSelector()
    selector.register(router, selectors.EVENT_READ, qcsuper)
    selector.register(qcsuper, selectors.EVENT_READ, router)

    while True:
        for key, _ in selector.select():
            data = key.fileobj.recv(1024 * 1024)
            if not data:
                return
            key.data.sendall(data)


if __name__ == "__main__":
    main()
