import socket
import ssl

hosts = [
    "ac-mvlvvjb-shard-00-00.1adhm61.mongodb.net",
    "ac-mvlvvjb-shard-00-01.1adhm61.mongodb.net",
    "ac-mvlvvjb-shard-00-02.1adhm61.mongodb.net",
]

context = ssl.create_default_context()

for host in hosts:
    print("\nTesting:", host)

    try:
        with socket.create_connection((host, 27017), timeout=10) as sock:
            with context.wrap_socket(
                sock, server_hostname=host
            ) as tls:
                print("SUCCESS:", tls.version())

    except Exception as e:
        print("FAILED:", repr(e))