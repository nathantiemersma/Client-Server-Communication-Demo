import socket
import threading
import os
from datetime import datetime


class TCPServer:    
    def __init__(self, host='localhost', port=8888, max_clients=3):
        self.host = host
        self.port = port
        self.max_clients = max_clients
        self.connected_clients = {}
        self.clients_lock = threading.Lock()
        self.server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        self.server_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        self.repository_path = 'server_files'

        # Ensure repository directory exists
        if not os.path.exists(self.repository_path):
            os.makedirs(self.repository_path)                
            sample_files = {
                'document1.txt': 'This is a sample text document.\nContent for testing file transfer.',
                'readme.md': '# Server File Repository\n\nThis is a markdown file in the server repository.',
                'data.csv': 'Name,Age,City\nAlice,25,New York\nBob,30,Los Angeles\nCharlie,35,Chicago',
                'config.json': '{"server": {"name": "TCP Server", "version": "1.0", "max_clients": 3}}'
            }
            for filename, content in sample_files.items():
                filepath = os.path.join(self.repository_path, filename)
                if not os.path.exists(filepath):
                    with open(filepath, 'w', encoding='utf-8') as f:
                        f.write(content)
    
    
    def start_server(self):
        try:
            self.server_socket.bind((self.host, self.port))
            self.server_socket.listen(self.max_clients + 1) 
            print(f"Max clients: {self.max_clients}")
            print(f"Server listening on {self.host}:{self.port}...")

            while True:
                try:
                    client_sock, client_addr = self.server_socket.accept()

                    with self.clients_lock:
                        if len(self.connected_clients) >= self.max_clients:
                            msg = f"SERVER_FULL: Max {self.max_clients} clients already connected"
                            print(f"Rejecting connection from {client_addr}: server full")
                            client_sock.send(msg.encode())
                            client_sock.close()
                            continue
                         
                        used_nums = sorted(int(name[6:]) for name in self.connected_clients.keys() if name.startswith("Client"))
                        client_num = 1
                        for num in used_nums:
                            if num == client_num:
                                client_num += 1
                            else:
                                break
                         
                        client_name = f"Client{client_num:02d}"
                        self.connected_clients[client_name] = {
                            'name': client_name,
                            'address': client_addr,
                            'socket': client_sock,
                            'connect_time': datetime.now(),
                            'disconnect_time': None
                        }

                    print(f"Client connected: {client_name} from {client_addr}")
                    client_thread = threading.Thread(target=self.handle_client, args=(client_sock, client_name), daemon=True)
                    client_thread.start()

                except Exception as e:
                    print(f"Accept error: {e}")
        finally:
            self.server_socket.close()


    def handle_client(self, client_socket, client_name):
        try:
            welcome = f"WELCOME: You are connected as {client_name}"
            client_socket.send(welcome.encode())

            while True:
                data = client_socket.recv(1024).decode('utf-8').strip()
                if not data:
                    break

                print(f"Received from {client_name}: {data}")
                lcdata = data.lower()
                if lcdata == 'exit':
                    client_socket.send(f"Goodbye {client_name}!".encode())
                    break
                elif lcdata == 'status':
                    client_socket.send(self.get_status_info().encode())
                elif lcdata == 'list':
                    client_socket.send(self.get_file_list().encode())
                elif data.startswith("get_file:"):
                    filename = data[9:].strip()
                    self.send_file_to_client(client_socket, filename, client_name)
                else:
                    client_socket.send(f"{data} ACK".encode())
        except socket.timeout:
            print(f"Timeout for {client_name}")
        except Exception as e:
            print(f"Error with {client_name}: {e}")
        finally:
            self.disconnect_client(client_name, client_socket)


    def get_status_info(self):
        with self.clients_lock:
            lines = [
                f"Connected clients: {len(self.connected_clients)}",
                "Clients connected:"
            ]
            if not self.connected_clients:
                lines.append("  No clients connected")
            else:
                for name, info in self.connected_clients.items():
                    ct = info['connect_time'].strftime("%Y-%m-%d %H:%M:%S")
                    lines.append(f"  {name}: {info['address']} (since {ct})")
            return "\n".join(lines)


    def get_file_list(self):
        try:
            files = os.listdir(self.repository_path)
            if not files:
                return "FILE_LIST: No files in repository"

            listing = ["FILE_LIST:"]
            for f in sorted(files):
                filepath = os.path.join(self.repository_path, f)
                if os.path.isfile(filepath):
                    size = os.path.getsize(filepath)
                    listing.append(f"  {f} ({size} bytes)")
            return "\n".join(listing)

        except Exception as e:
            return f"FILE_LIST_ERROR: {str(e)}"


    def send_file_to_client(self, client_socket, filename, client_name):
        filepath = os.path.join(self.repository_path, filename)
        try:
            if not os.path.exists(filepath):
                msg = f"FILE_ERROR: File '{filename}' not found"
                client_socket.send(msg.encode())
                print(f"{client_name} requested missing file: {filename}")
                return

            file_size = os.path.getsize(filepath)
            client_socket.send(f"FILE_SIZE:{file_size}".encode())

            ack = client_socket.recv(1024).decode()
            if ack != "SIZE_ACK":
                return

            print(f"Sending '{filename}' ({file_size} bytes) to {client_name}")

            with open(filepath, 'rb') as f:
                sent = 0
                while sent < file_size:
                    chunk = f.read(1024)
                    if not chunk:
                        break
                    client_socket.send(chunk)
                    sent += len(chunk)

            print(f"File '{filename}' sent to {client_name}")

        except Exception as e:
            msg = f"FILE_ERROR: Error sending file: {str(e)}"
            try:
                client_socket.send(msg.encode())
            except:
                pass
            print(f"Failed sending '{filename}' to {client_name}: {e}")


    def disconnect_client(self, client_name, client_socket):
        try:
            client_socket.close()
        except:
            pass

        with self.clients_lock:
            if client_name in self.connected_clients:
                self.connected_clients[client_name]['disconnect_time'] = datetime.now()
                print(f"{client_name} disconnected at {self.connected_clients[client_name]['disconnect_time'].strftime('%Y-%m-%d %H:%M:%S')}")
                del self.connected_clients[client_name]

        print(f"Cleaned up {client_name}. Active clients: {len(self.connected_clients)}")


if __name__ == "__main__":
    server = TCPServer()
    try:
        server.start_server()
    except KeyboardInterrupt:
        print("\nServer shutting down...")
    except Exception as e:
        print(f"Server error: {e}")