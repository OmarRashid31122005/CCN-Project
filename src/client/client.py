"""
client.py

Verbose, beginner-friendly TCP client for the University Management System (UMS).

This file is intentionally long and heavily commented for learning. It now:
 - Shows role-based menu options (admin / faculty / student)
 - Adds Faculty management commands (list/read/write/delete)
 - Keeps previous Student management commands
 - Uses the same text protocol as the server (Message objects)
 - Adds Performance Measurement (latency + throughput) under Echo test
"""

# -------------------------------------------------------------------------
# Standard library imports
# -------------------------------------------------------------------------
import socket
import json
import sys
import time
import statistics
from pathlib import Path
from typing import Optional

# -------------------------------------------------------------------------
# Ensure project 'src' is importable when running from project root
# -------------------------------------------------------------------------
sys.path.insert(0, str(Path(__file__).parent.parent))

# -------------------------------------------------------------------------
# Import the messaging protocol helpers we defined in core/protocol.py
# -------------------------------------------------------------------------
from core.protocol import Message, ResponseStatus, create_request

# -------------------------------------------------------------------------
# Small helpers
# -------------------------------------------------------------------------
def pretty_print_json(json_str: str) -> None:
    """
    Pretty-print JSON string; if parsing fails, print raw text.
    """
    try:
        if not json_str:
            print("{}")
            return
        parsed = json.loads(json_str)
        print(json.dumps(parsed, indent=2, ensure_ascii=False))
    except Exception:
        print(json_str)


def short_pause():
    """
    Tiny pause for nicer interactive output during learning.
    """
    time.sleep(0.06)


# -------------------------------------------------------------------------
# UniversityClient class
# -------------------------------------------------------------------------
class UniversityClient:
    """
    UniversityClient manages a single TCP connection and provides a role-aware
    interactive menu. It stores a session dict after login that contains at
    least 'username' and 'role' (server must provide these).
    """

    def __init__(self, host: str = "127.0.0.1", port: int = 5000):
        self.host = host
        self.port = port
        self.socket: Optional[socket.socket] = None
        self.connected: bool = False
        self.session: Optional[dict] = None
        self._has_printed_disconnect = False

        print("\n[CLIENT] University Management System (UMS) Client")
        print("[CLIENT] Starting up...")

    # -------------------------
    # Connection lifecycle
    # -------------------------
    def connect(self) -> bool:
        """
        Create TCP socket and connect to server.
        """
        try:
            self.socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            self.socket.connect((self.host, self.port))
            self.connected = True
            self._has_printed_disconnect = False
            print(f"✓ Connected to server at {self.host}:{self.port}")
            print("Tip: if connection fails, ensure server is running (python src/server/server.py).")
            return True
        except ConnectionRefusedError:
            print(f"✗ Connection refused — is the server running on {self.host}:{self.port}?")
            return False
        except OSError as e:
            print(f"✗ OS error while connecting: {e}")
            return False
        except Exception as e:
            print(f"✗ Unexpected error while connecting: {e}")
            return False

    def disconnect(self) -> None:
        """
        Close socket and mark disconnected. Idempotent: prints "Connection closed."
        at most once.
        """
        # If already disconnected, print once (only if never printed)
        if not self.connected:
            if not self._has_printed_disconnect:
                print("Connection closed.")
                self._has_printed_disconnect = True
            return

        try:
            if self.socket:
                self.socket.close()
        except Exception:
            pass
        finally:
            self.socket = None
            self.connected = False
            self.session = None

        print("Connection closed.")
        self._has_printed_disconnect = True

    # -------------------------
    # Low-level send/receive
    # -------------------------
    def send_message(self, msg: Message) -> Optional[Message]:
        """
        Send a Message to server and wait for a Message response.
        """
        if not self.connected or not self.socket:
            print("✗ Not connected to server.")
            return None

        try:
            out_str = msg.to_string()
            out_bytes = out_str.encode("utf-8")
            self.socket.send(out_bytes)
            print(f"→ Sent: {out_str}")

            in_bytes = self.socket.recv(8192)
            if not in_bytes:
                print("✗ Server closed the connection.")
                self.connected = False
                return None

            in_str = in_bytes.decode("utf-8")
            print(f"← Received: {in_str}")
            response_msg = Message.from_string(in_str)
            return response_msg

        except Exception as e:
            print(f"✗ Network/parsing error: {e}")
            self.connected = False
            return None

    # -------------------------
    # Login flow
    # -------------------------
    def do_login(self) -> bool:
        """
        Prompt for username/password and attempt to login.
        Expects server to reply OK|LOGIN|{json user data} on success.
        """
        while True:
            print("\nPlease log in (or type 'quit' at any prompt to exit):")
            username = input("  Username: ").strip()
            if username.lower() == "quit":
                print("Login cancelled by user.")
                return False
            password = input("  Password: ").strip()
            if password.lower() == "quit":
                print("Login cancelled by user.")
                return False

            login_msg = create_request("LOGIN", username, password)
            resp = self.send_message(login_msg)
            if resp is None:
                print("✗ No response from server. Login failed.")
                return False

            if resp.status == ResponseStatus.OK.value and resp.message_type == "LOGIN":
                try:
                    session_obj = json.loads(resp.data) if resp.data else {}
                except Exception:
                    session_obj = {}
                self.session = session_obj
                print(f"✓ Login successful. Welcome, {self.session.get('username','user')}! Role: {self.session.get('role')}")
                return True
            else:
                print("✗ Login failed:", end=" ")
                try:
                    err = json.loads(resp.data) if resp.data else {}
                    print(err.get("error", resp.data))
                except Exception:
                    print(resp.data)
                # loop to retry

    # -------------------------
    # Menu presentation (role-aware)
    # -------------------------
    def show_menu(self) -> str:
        """
        Display menu options depending on user role.
        Admin: full student + faculty management
        Faculty: list & read students
        Student: read own record only
        """
        print("\n" + "=" * 80)
        print("UNIVERSITY MANAGEMENT SYSTEM - CLIENT")
        print("=" * 80)

        role = self.session.get("role") if self.session else None

        if role == "admin":
            # Admin: show everything
            print("1. Echo test (send message to server)")
            print("2. List all students")
            print("3. Read student record (by ID)")
            print("4. Create / Update student record")
            print("5. Delete student record")
            print("6. List all faculty")
            print("7. Read faculty record (by ID)")
            print("8. Create / Update faculty record")
            print("9. Delete faculty record")
            print("0. Disconnect and quit")
            print("=" * 80)
            print(f"[Session] Logged in as: {self.session.get('username')} (role: admin)")
            choice = input("Choose option (0-9): ").strip()
            return choice

        elif role == "faculty":
            # Faculty: can view student lists/records
            print("1. Echo test (send message to server)")
            print("2. List all students")
            print("3. Read student record (by ID)")
            print("0. Disconnect and quit")
            print("=" * 80)
            print(f"[Session] Logged in as: {self.session.get('username')} (role: faculty)")
            choice = input("Choose option (0-3): ").strip()
            return choice

        elif role == "student":
            # Student: only read their own record (or optionally provide ID)
            print("1. Echo test (send message to server)")
            print("2. Read my student record")
            print("0. Disconnect and quit")
            print("=" * 80)
            print(f"[Session] Logged in as: {self.session.get('username')} (role: student)")
            choice = input("Choose option (0-2): ").strip()
            return choice

        else:
            # Fallback: not logged in (shouldn't happen because we require login)
            print("1. Echo test")
            print("0. Quit")
            choice = input("Choose option (0-1): ").strip()
            return choice

    # -------------------------
    # Main loop
    # -------------------------
    def run(self):
        """
        Full lifecycle: connect -> login -> interactive menu -> disconnect.
        """
        if not self.connect():
            return

        if not self.do_login():
            self.disconnect()
            return

        try:
            while self.connected:
                choice = self.show_menu()
                role = self.session.get("role") if self.session else None

                # Admin menu handling
                if role == "admin":
                    if choice == "1":
                        self.handle_echo()
                    elif choice == "2":
                        self.handle_list_students()
                    elif choice == "3":
                        self.handle_read_student()
                    elif choice == "4":
                        self.handle_write_student()
                    elif choice == "5":
                        self.handle_delete_student()
                    elif choice == "6":
                        self.handle_list_faculty()
                    elif choice == "7":
                        self.handle_read_faculty()
                    elif choice == "8":
                        self.handle_write_faculty()
                    elif choice == "9":
                        self.handle_delete_faculty()
                    elif choice == "0":
                        self.handle_quit()
                        break
                    else:
                        print("Invalid choice. Please try again.")

                # Faculty menu handling
                elif role == "faculty":
                    if choice == "1":
                        self.handle_echo()
                    elif choice == "2":
                        self.handle_list_students()
                    elif choice == "3":
                        self.handle_read_student()
                    elif choice == "0":
                        self.handle_quit()
                        break
                    else:
                        print("Invalid choice. Please try again.")

                # Student menu handling
                elif role == "student":
                    if choice == "1":
                        self.handle_echo()
                    elif choice == "2":
                        # Read my record (prefer associated_id from session if present)
                        associated = self.session.get("associated_id") if self.session else None
                        if associated:
                            self._read_student_with_id(associated)
                        else:
                            # fallback: prompt user for ID
                            self.handle_read_student()
                    elif choice == "0":
                        self.handle_quit()
                        break
                    else:
                        print("Invalid choice. Please try again.")

                # Fallback
                else:
                    if choice == "1":
                        self.handle_echo()
                    elif choice == "0":
                        self.handle_quit()
                        break
                    else:
                        print("Invalid choice. Please try again.")
        except KeyboardInterrupt:
            print("\nInterrupted by user (Ctrl+C).")
        finally:
            self.disconnect()

    # -------------------------
    # Command handlers (students)
    # -------------------------
    def handle_echo(self):
        """
        ECHO test with two sub-options:
         1) Simple Echo (send one message)
         2) Performance Measurement (latency + throughput)
        """
        print("\nEcho Test:")
        print("1. Simple Echo")
        print("2. Performance Measurement (Latency + Throughput)")
        choice = input("Choose option (1-2, or blank to cancel): ").strip()

        if choice == "1" or choice == "":
            msg = input("Enter message to echo: ").strip()
            if not msg:
                print("No message entered; cancelled.")
                return
            req = create_request("ECHO", msg)
            resp = self.send_message(req)
            if resp:
                print("\n--- ECHO RESPONSE ---")
                print(f"Status: {resp.status}")
                if resp.data:
                    pretty_print_json(resp.data)
                else:
                    print("<no data>")
                print("---------------------")
            return

        if choice == "2":
            # Ask for number of requests (with a sensible default)
            try:
                default_n = 20
                n_raw = input(f"Number of requests to send [default {default_n}]: ").strip() or str(default_n)
                n = int(n_raw)
                if n <= 0:
                    print("Number of requests must be positive.")
                    return
            except ValueError:
                print("Invalid number; cancelled.")
                return

            # Optionally ask for message size / payload
            payload = input("Echo payload prefix [default 'PING']: ").strip() or "PING"
            # Optionally save to log file
            save_log = input("Save summary to performance_log.txt? (yes/no) [no]: ").strip().lower() in ("yes", "y")

            self.measure_performance(n, payload, save_log)
            return

        print("Invalid choice; cancelled.")
        return

    def measure_performance(self, num_requests: int = 20, prefix: str = "PING", save_log: bool = False):
        """
        Measure latency and throughput by sending repeated ECHO requests.

        Args:
            num_requests: how many ECHO messages to send
            prefix: base text for each echo message
            save_log: whether to append a summary line to 'performance_log.txt'
        """
        if not self.connected:
            print("✗ Not connected to server.")
            return

        latencies_ms = []
        successes = 0
        print(f"\n📊 Performance Test — sending {num_requests} echo requests...")
        start_all = time.perf_counter()

        for i in range(num_requests):
            msg_text = f"{prefix}-{i}"
            req = create_request("ECHO", msg_text)

            t0 = time.perf_counter()
            resp = self.send_message(req)
            t1 = time.perf_counter()

            # If server disconnected mid-test, abort
            if resp is None:
                print("✗ No response from server; aborting measurement.")
                break

            latency_ms = (t1 - t0) * 1000.0
            latencies_ms.append(latency_ms)

            # Simple success check: OK status and 'echo' present in data
            if resp.status == ResponseStatus.OK.value:
                # We won't parse every response deeply, but count OKs
                successes += 1

            # Small progress indicator (keeps output readable)
            if (i + 1) % max(1, num_requests // 10) == 0 or (i + 1) == num_requests:
                print(f"  Sent {i+1}/{num_requests} — last latency: {latency_ms:.2f} ms")

        end_all = time.perf_counter()
        total_time_sec = max(1e-9, end_all - start_all)
        sent = len(latencies_ms)

        if sent == 0:
            print("No successful requests were recorded.")
            return

        avg_ms = statistics.mean(latencies_ms)
        p50 = statistics.median(latencies_ms)
        min_ms = min(latencies_ms)
        max_ms = max(latencies_ms)
        stdev_ms = statistics.stdev(latencies_ms) if len(latencies_ms) > 1 else 0.0
        throughput = sent / total_time_sec

        print("\n" + "━" * 60)
        print("📈 PERFORMANCE SUMMARY")
        print(f"• Total requests attempted : {num_requests}")
        print(f"• Successful responses     : {successes}/{num_requests}")
        print(f"• Requests recorded        : {sent}")
        print(f"• Total elapsed time       : {total_time_sec:.4f} s")
        print(f"• Average latency (ms)     : {avg_ms:.2f} ms")
        print(f"• Median latency (ms)      : {p50:.2f} ms")
        print(f"• Min latency (ms)         : {min_ms:.2f} ms")
        print(f"• Max latency (ms)         : {max_ms:.2f} ms")
        print(f"• Latency std dev (ms)     : {stdev_ms:.2f} ms")
        print(f"• Throughput               : {throughput:.2f} messages/sec")
        print("━" * 60 + "\n")

        if save_log:
            try:
                summary = (
                    f"{time.ctime()} | host={self.host}:{self.port} | "
                    f"n={num_requests} | success={successes} | avg_ms={avg_ms:.2f} | "
                    f"p50_ms={p50:.2f} | min_ms={min_ms:.2f} | max_ms={max_ms:.2f} | "
                    f"throughput={throughput:.2f}\n"
                )
                with open("performance_log.txt", "a", encoding="utf-8") as fh:
                    fh.write(summary)
                print("Summary appended to performance_log.txt")
            except Exception as e:
                print(f"Unable to write performance log: {e}")

    def handle_list_students(self):
        """
        STUDENT_LIST: server will enforce if login required; client simply requests.
        """
        req = create_request("STUDENT_LIST")
        resp = self.send_message(req)
        if not resp:
            print("No response for STUDENT_LIST.")
            return

        if resp.status != ResponseStatus.OK.value:
            self.display_response(resp)
            return

        try:
            payload = json.loads(resp.data) if resp.data else {}
        except Exception:
            print("Malformed response data.")
            self.display_response(resp)
            return

        students = payload.get("students", [])
        count = payload.get("count", len(students))
        print(f"\nTotal students: {count}")
        print("-" * 100)
        for s in students:
            sid = s.get("student_id", "<unknown>")
            name = s.get("name", "<no name>")
            email = s.get("email", "<no email>")
            gpa = s.get("gpa", 0.0)
            major = s.get("major", "Undeclared")
            year = s.get("enrollment_year", "")
            print(f"  ID: {sid:<8} | Name: {name:<25} | GPA: {gpa:4.2f} | Major: {major:<15} | Year: {year}")
        print("-" * 100)

    def _read_student_with_id(self, sid: str):
        """
        Helper to send STUDENT_READ for a given sid (used for 'read my record').
        """
        req = create_request("STUDENT_READ", sid)
        resp = self.send_message(req)
        self.display_response(resp)

    def handle_read_student(self):
        """
        Prompt for student id and read it.
        """
        sid = input("Enter student ID: ").strip()
        if not sid:
            print("No ID entered; cancelled.")
            return
        self._read_student_with_id(sid)

    def handle_write_student(self):
        """
        Create or update student. Client-level UX prevents non-admin usage;
        server still enforces RBAC.
        """
        role = self.session.get("role") if self.session else None
        if role != "admin":
            print("✗ Only administrators may create or update students.")
            return

        print("\nEnter student details (required fields must be filled):")
        sid = input("  Student ID (required): ").strip()
        if not sid:
            print("Student ID required. Cancelled.")
            return
        name = input("  Name (required): ").strip()
        if not name:
            print("Name required. Cancelled.")
            return
        email = input("  Email (required): ").strip()
        if not email:
            print("Email required. Cancelled.")
            return
        gpa_raw = input("  GPA [default 0.0]: ").strip()
        gpa = gpa_raw if gpa_raw else "0.0"
        major = input("  Major [default 'Undeclared']: ").strip() or "Undeclared"
        year = input("  Enrollment Year [default 2024]: ").strip() or "2024"

        req = create_request("STUDENT_WRITE", sid, name, email, str(gpa), major, str(year))
        resp = self.send_message(req)
        self.display_response(resp)

    def handle_delete_student(self):
        """
        Delete student (admin only).
        """
        role = self.session.get("role") if self.session else None
        if role != "admin":
            print("✗ Only administrators may delete students.")
            return
        sid = input("Enter student ID to delete: ").strip()
        if not sid:
            print("No ID entered; cancelled.")
            return
        confirm = input(f"Are you sure you want to delete student '{sid}'? (yes/no): ").strip().lower()
        if confirm != "yes":
            print("Deletion cancelled.")
            return
        req = create_request("STUDENT_DELETE", sid)
        resp = self.send_message(req)
        self.display_response(resp)

    # -------------------------
    # Command handlers (faculty)
    # -------------------------
    def handle_list_faculty(self):
        """
        Request FACULTY_LIST and pretty-print result.
        """
        req = create_request("FACULTY_LIST")
        resp = self.send_message(req)
        if not resp:
            print("No response for FACULTY_LIST.")
            return

        if resp.status != ResponseStatus.OK.value:
            self.display_response(resp)
            return

        try:
            payload = json.loads(resp.data) if resp.data else {}
        except Exception:
            print("Malformed response data.")
            self.display_response(resp)
            return

        faculty = payload.get("faculty", []) or payload.get("faculty_list", []) or payload.get("faculty_members", [])
        count = payload.get("count", len(faculty))
        print(f"\nTotal faculty: {count}")
        print("-" * 100)
        for f in faculty:
            fid = f.get("faculty_id", "<unknown>")
            name = f.get("name", "<no name>")
            email = f.get("email", "<no email>")
            dept = f.get("department", "<no dept>")
            title = f.get("title", "<no title>")
            print(f"  ID: {fid:<8} | Name: {name:<25} | Dept: {dept:<20} | Title: {title} | Email: {email}")
        print("-" * 100)

    def handle_read_faculty(self):
        """
        Prompt for faculty id and request FACULTY_READ.
        """
        fid = input("Enter faculty ID: ").strip()
        if not fid:
            print("No ID entered; cancelled.")
            return
        req = create_request("FACULTY_READ", fid)
        resp = self.send_message(req)
        self.display_response(resp)

    def handle_write_faculty(self):
        """
        Create or update faculty. Admin-only UX; server also enforces RBAC.
        Format expected by server:
            FACULTY_WRITE|faculty_id|name|email|department|title|hire_year
        """
        role = self.session.get("role") if self.session else None
        if role != "admin":
            print("✗ Only administrators may create or update faculty records.")
            return

        print("\nEnter faculty details (required fields must be filled):")

        fid = input("  Faculty ID (required): ").strip()
        if not fid:
           print("Faculty ID required. Cancelled.")
           return

        name = input("  Name (required): ").strip()
        if not name:
            print("Name required. Cancelled.")
            return

        email = input("  Email (required): ").strip()
        if not email:
            print("Email required. Cancelled.")
            return

        department = input("  Department [default 'Unknown']: ").strip() or "Unknown"
        title = input("  Title [default 'Lecturer']: ").strip() or "Lecturer"
        hire_year = input("  Hire year [optional]: ").strip() or ""

        # Updated message — includes title before hire_year
        req = create_request("FACULTY_WRITE", fid, name, email, department, title, hire_year)
        resp = self.send_message(req)
        self.display_response(resp)


    def handle_delete_faculty(self):
        """
        Delete faculty (admin only).
        """
        role = self.session.get("role") if self.session else None
        if role != "admin":
            print("✗ Only administrators may delete faculty records.")
            return
        fid = input("Enter faculty ID to delete: ").strip()
        if not fid:
            print("No ID entered; cancelled.")
            return
        confirm = input(f"Are you sure you want to delete faculty '{fid}'? (yes/no): ").strip().lower()
        if confirm != "yes":
            print("Deletion cancelled.")
            return
        req = create_request("FACULTY_DELETE", fid)
        resp = self.send_message(req)
        self.display_response(resp)

    # -------------------------
    # Quit handler
    # -------------------------
    def handle_quit(self):
        """
        Send QUIT and disconnect.
        """
        req = create_request("QUIT")
        resp = self.send_message(req)
        if resp:
            if resp.status == ResponseStatus.OK.value and resp.message_type == "QUIT":
                try:
                    payload = json.loads(resp.data) if resp.data else {}
                    print(payload.get("message", "Goodbye!"))
                except Exception:
                    print(resp.data or "Goodbye!")
            else:
                print("Server response while quitting:")
                self.display_response(resp)

        self.disconnect()

    # -------------------------
    # Generic response printer
    # -------------------------
    def display_response(self, resp: Optional[Message]) -> None:
        if resp is None:
            print("No response received (server may have disconnected).")
            return

        print("\n" + "=" * 60)
        print(f"Status: {resp.status}")
        if resp.data:
            pretty_print_json(resp.data)
        else:
            print("<no data>")
        print("=" * 60 + "\n")


# -------------------------------------------------------------------------
# Module entry point
# -------------------------------------------------------------------------
def main():
    client = UniversityClient(host="127.0.0.1", port=5000)
    try:
        client.run()
    except KeyboardInterrupt:
        print("\nInterrupted by user (Ctrl+C).")
    finally:
        client.disconnect()


if __name__ == "__main__":
    main()
