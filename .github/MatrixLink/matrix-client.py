import socket
import threading
import sys
import os
import json
import time
import base64
import hashlib
from datetime import datetime
from typing import Tuple, Set, List

# --- CONFIGURATIONS ---
BUFFER_SIZE = 4096
ENCODING = 'utf-8'
DEFAULT_PORT = 5555

# --- ANSI COLORS ---
class Color:
    USER = '\033[92m'    # Green
    FRIEND = '\033[96m'  # Cyan
    SYS = '\033[93m'     # Yellow
    PANIC = '\033[97m'   # White
    DANGER = '\033[91m'  # Red
    RESET = '\033[0m'    # Reset

# --- NATIVE ENCRYPTION (No Pip Required) ---
class NativeCipher:
    """
    Implements a fast RC4 Stream Cipher wrapped in Base64.
    Disclaimer: For educational/discreet purposes. Not military-grade AES.
    """
    @staticmethod
    def _rc4(data: bytes, key: bytes) -> bytes:
        S = list(range(256))
        j = 0
        out = bytearray()
        
        # Key-Scheduling Algorithm (KSA)
        for i in range(256):
            j = (j + S[i] + key[i % len(key)]) % 256
            S[i], S[j] = S[j], S[i]
            
        # Pseudo-Random Generation Algorithm (PRGA)
        i = j = 0
        for char in data:
            i = (i + 1) % 256
            j = (j + S[i]) % 256
            S[i], S[j] = S[j], S[i]
            out.append(char ^ S[(S[i] + S[j]) % 256])
            
        return bytes(out)

    @classmethod
    def encrypt(cls, text: str, password: str) -> str:
        if not password: return text
        key = hashlib.sha256(password.encode(ENCODING)).digest()
        encrypted_bytes = cls._rc4(text.encode(ENCODING), key)
        return base64.b64encode(encrypted_bytes).decode(ENCODING)

    @classmethod
    def decrypt(cls, b64_text: str, password: str) -> str:
        if not password: return b64_text
        try:
            key = hashlib.sha256(password.encode(ENCODING)).digest()
            encrypted_bytes = base64.b64decode(b64_text)
            return cls._rc4(encrypted_bytes, key).decode(ENCODING)
        except Exception:
            return "🔐 [Encrypted Message - Unreadable/Wrong Key]"


# --- CLIENT KERNEL ---
class ChatClient:
    """Professional TCP Chat Client with E2EE, local tracking and stealth features."""

    def __init__(self, host: str, port: int, username: str, secret_key: str):
        self.server_address: Tuple[str, int] = (host, port)
        self.username: str = username
        self.secret_key: str = secret_key
        self.client_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        
        self.is_running: bool = False
        self.local_history: List[str] = []
        self.active_users: Set[str] = set()

    @staticmethod
    def clear_screen() -> None:
        """Clears the terminal output across OS."""
        os.system('cls' if os.name == 'nt' else 'clear')

    def trigger_panic_button(self) -> None:
        """Fakes a system update to disguise the terminal."""
        self.clear_screen()
        print(f"{Color.PANIC}Microsoft Windows [Version 10.0.19045]")
        print("(c) Microsoft Corporation. All rights reserved.\n")
        print("C:\\Windows\\system32> chkdsk /f /r")
        print("The type of the file system is NTFS.")
        print("Unmounting volume for bad cluster scan...")
        print("Stage 1: Examining basic file system structure... 27% complete.")

    def display_help(self) -> None:
        """Shows the secret command manual."""
        print(f"\n{Color.SYS}═══ HIDDEN TERMINAL COMMANDS ═══{Color.RESET}")
        print(f"{Color.USER}/clear{Color.RESET}   -> Clears the visual chat history.")
        print(f"{Color.USER}/panic{Color.RESET}   -> Instantly disguises as a Windows prompt.")
        print(f"{Color.USER}/history{Color.RESET} -> Rebuilds the last 50 messages.")
        print(f"{Color.USER}/info{Color.RESET}    -> Lists all active users detected in this session.")
        print(f"{Color.USER}/quit{Color.RESET}    -> Disconnects gracefully.")
        print(f"{Color.SYS}════════════════════════════════{Color.RESET}\n")

    def display_info(self) -> None:
        """Shows locally tracked users."""
        print(f"\n{Color.SYS}👥 --- Network Intelligence ---{Color.RESET}")
        print(f"Total Unique Nodes Detected: {len(self.active_users) + 1}")
        print(f"[{self.username}] (You)")
        for user in sorted(self.active_users):
            print(f"[{user}]")
        print(f"{Color.SYS}───────────────────────────────{Color.RESET}\n")

    def connect(self) -> None:
        """Establishes connection and boots daemon threads."""
        try:
            self.client_socket.connect(self.server_address)
            self.is_running = True
            self.clear_screen()
            
            print(f"{Color.SYS}🤖 [Uplink Established]: Connected to {self.server_address[0]}:{self.server_address[1]}{Color.RESET}")
            if self.secret_key:
                print(f"{Color.DANGER}🔒 [Security]: End-to-End Encryption Enabled.{Color.RESET}")
            print(f"{Color.SYS}💡 Type {Color.USER}/help{Color.SYS} for stealth commands.{Color.RESET}\n")

            receive_thread = threading.Thread(target=self._receive_messages, daemon=True)
            receive_thread.start()

            self._handle_user_input()

        except ConnectionRefusedError:
            print(f"\n{Color.DANGER}❌ [Network Error]: Server offline or blocked by firewall.{Color.RESET}")
        except Exception as e:
            print(f"\n{Color.DANGER}❌ [Critical Error]: {e}{Color.RESET}")
        finally:
            self.disconnect()

    def _receive_messages(self) -> None:
        """Listens for incoming payloads and decrypts them silently."""
        buffer = ""

        while self.is_running:
            try:
                raw_data = self.client_socket.recv(BUFFER_SIZE).decode(ENCODING)

                if not raw_data:
                    print(f"\n{Color.SYS}⚠️ [System]: Server terminated the connection.{Color.RESET}")
                    self.is_running = False
                    break

                buffer += raw_data

                while "\n" in buffer:
                    linha, buffer = buffer.split("\n", 1)
                    if not linha.strip():
                        continue

                    try:
                        packet = json.loads(linha)
                        friend_name = packet.get("user", "Unknown")
                        encrypted_msg = packet.get("msg", "")
                        
                        # Add to local tracker
                        if friend_name != self.username and friend_name != "Unknown":
                            self.active_users.add(friend_name)

                        # Filter self echo if server relays everything
                        if friend_name == self.username:
                            continue

                        # Decrypt
                        decrypted_msg = NativeCipher.decrypt(encrypted_msg, self.secret_key)
                        timestamp = datetime.now().strftime("%H:%M")

                        formatted_msg = f"{Color.FRIEND}[{timestamp}] {friend_name}:{Color.RESET} {decrypted_msg}"
                        self.local_history.append(formatted_msg)

                    except json.JSONDecodeError:
                        formatted_msg = f"{Color.SYS}>> {linha}{Color.RESET}"
                        self.local_history.append(formatted_msg)

                    # Keep history concise
                    if len(self.local_history) > 50:
                        self.local_history.pop(0)

                    # Dynamic prompt rendering (avoids input overlapping)
                    current_prompt = f"{Color.USER}[{self.username}]:{Color.RESET} "
                    sys.stdout.write(f"\r\033[K{formatted_msg}\n")
                    sys.stdout.write(current_prompt)
                    sys.stdout.flush()

            except (ConnectionResetError, ConnectionAbortedError):
                print(f"\n{Color.DANGER}❌ [System]: Link connection lost.{Color.RESET}")
                self.is_running = False
                break
            except OSError:
                break

    def _handle_user_input(self) -> None:
        """Captures input, checks local commands, and transmits encrypted payload."""
        while self.is_running:
            try:
                current_prompt = f"{Color.USER}[{self.username}]:{Color.RESET} "
                sys.stdout.write(current_prompt)
                sys.stdout.flush()
                
                message = input().strip()

                if not message:
                    continue
                
                cmd_check = message.lower()

                # --- LOCAL COMMAND ROUTER ---
                if cmd_check in ('/quit', '/exit'):
                    self.is_running = False
                    break
                elif cmd_check == '/clear':
                    self.clear_screen()
                    continue
                elif cmd_check == '/help':
                    self.display_help()
                    continue
                elif cmd_check == '/panic':
                    self.trigger_panic_button()
                    continue
                elif cmd_check == '/info':
                    self.display_info()
                    continue
                elif cmd_check == '/history':
                    self.clear_screen()
                    print(f"{Color.SYS}📜 --- Session History Recovered ---{Color.RESET}")
                    for msg in self.local_history:
                        print(msg)
                    print(f"{Color.SYS}────────────────────────────────────{Color.RESET}\n")
                    continue

                # --- MESSAGE TRANSMISSION ---
                timestamp = datetime.now().strftime("%H:%M")
                sys.stdout.write(f"\033[F\r\033[K{Color.USER}[{timestamp}] You:{Color.RESET} {message}\n")

                # Encrypt only the message body, not the JSON structure, so server can route it.
                encrypted_body = NativeCipher.encrypt(message, self.secret_key)
                payload = json.dumps({"user": self.username, "msg": encrypted_body}) + "\n"
                
                self.client_socket.send(payload.encode(ENCODING))

            except KeyboardInterrupt:
                print(f"\n{Color.DANGER}🛑 [System]: Manual physical override. Exiting...{Color.RESET}")
                self.is_running = False
                break
            except Exception as e:
                print(f"\n{Color.DANGER}❌ [Error]: Failed to process uplink command: {e}{Color.RESET}")
                break

    def disconnect(self) -> None:
        """Quietly shuts down socket channels."""
        self.is_running = False
        try:
            self.client_socket.close()
        except Exception:
            pass
        sys.exit(0)


# --- BOOTSTRAP ---
if __name__ == "__main__":
    ChatClient.clear_screen()
    print(f"{Color.USER}========================================")
    print(f"    🕶️  MATRIX-LINK CLIENT PRO  ")
    print(f"========================================{Color.RESET}\n")
    
    print(f"{Color.SYS}=== TUNNEL CONNECTION GUIDE (Ngrok) ===")
    print(f"1. Host runs Ngrok on port: {Color.PANIC}ngrok tcp 5555{Color.SYS}")
    print(f"2. Ngrok creates a tunnel link: {Color.PANIC}0.tcp.ngrok.io:12345{Color.SYS}")
    print(f"3. Paste the entire link below when asked.")
    print(f"======================================={Color.RESET}\n")

    user_alias = input("Terminal ID (Username): ").strip()
    if not user_alias:
        user_alias = "Anon_" + str(int(time.time()))[-4:]
        
    host_input = input("Host IP/Link (Press Enter for Localhost): ").strip()
    
    # Password prompt for E2EE
    print(f"\n{Color.SYS}Leave blank for unencrypted public chat.{Color.RESET}")
    encryption_key = input("Encryption Key (Room Password): ").strip()
    
    # Target Parsing
    if ":" in host_input:
        try:
            target_ip, port_str = host_input.split(":", 1)
            target_port = int(port_str)
        except ValueError:
            print(f"{Color.DANGER}⚠️ Malformed link, defaulting to Localhost.{Color.RESET}")
            target_ip = "127.0.0.1"
            target_port = DEFAULT_PORT
    else:
        target_ip = host_input if host_input else "127.0.0.1"
        port_input = input(f"Target Port (Press Enter for {DEFAULT_PORT}): ").strip()
        target_port = int(port_input) if port_input.isdigit() else DEFAULT_PORT
    
    client = ChatClient(
        host=target_ip, 
        port=target_port, 
        username=user_alias, 
        secret_key=encryption_key
    )
    client.connect()
