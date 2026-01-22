import socket
import os

class Client:
    def __init__(self, host='localhost', port=8888):
        self.host = host
        self.port = port
        self.sock = None
        self.name = None

    def connect(self):
        # Connect to the server and receive the welcome message
        self.sock = socket.create_connection((self.host, self.port), timeout=10)
        msg = self.sock.recv(1024).decode()
        if msg.startswith("SERVER_FULL"):
            print(msg)
            return False
        if "You are connected as " in msg:
            self.name = msg.split("You are connected as ")[1]
            print(f"Connected as {self.name}")
            return True
        print("Bad welcome message")
        return False

    def run(self):
        if not self.connect():
            return
        print("Type commands: status, list, get:<file>, exit")
        try:
            while True:
                cmd = input(f"{self.name}> ").strip()
                if not cmd:
                    continue
                if cmd.startswith("get:"):
                    self.get_file(cmd[4:].strip())
                    continue

                self.sock.send(cmd.encode())
                resp = self.sock.recv(4096).decode()
                print("Server:", resp)

                if cmd == 'exit':
                    break
        finally:
            if self.sock:
                self.sock.close()
            print("Connection closed.")

    def get_file(self, filename):
        if not filename:
            print("No filename given")
            return
        self.sock.send(f"get_file:{filename}".encode())
        resp = self.sock.recv(1024).decode()
        if resp.startswith("FILE_ERROR"):
            print(resp)
            return
        if resp.startswith("FILE_SIZE:"):
            size = int(resp.split(":")[1])
            self.sock.send(b"SIZE_ACK")
            # Save file in downloads folder
            os.makedirs("client_downloads", exist_ok=True)
            path = os.path.join("client_downloads", filename)
            with open(path, "wb") as f:
                received = 0
                while received < size:
                    chunk = self.sock.recv(min(1024, size - received))
                    if not chunk:
                        break
                    f.write(chunk)
                    received += len(chunk)
            if received == size:
                print(f"Downloaded {filename} ({size} bytes)")
            else:
                print(f"Incomplete download, got {received}/{size}")

if __name__ == "__main__":
    Client().run()
