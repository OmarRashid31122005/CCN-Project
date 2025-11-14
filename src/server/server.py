"""
src/server/server.py

TCP server for the University Management System (with SQLite persistence).

This server listens for client connections, receives commands, processes them,
and sends back responses. It uses SQLite for persistent data and a simple
text protocol for client-server communication.

Enhancements included:
 - Faculty CRUD integrated
 - Proper serialization of sqlite3.Row -> dict for JSON
 - Role-based access control (RBAC) enforced for writes/deletes
 - Performance tracker: latency + throughput measurement (prints & logs)
"""

import socket
import sys
import json
import sqlite3
import time
from statistics import mean
from typing import Tuple, Optional
from pathlib import Path

# Ensure project src root is on import path (so `db` and `core` import work)
sys.path.insert(0, str(Path(__file__).parent.parent))

# Protocol helpers
from core.protocol import Message, ResponseStatus, create_response

# Database initialization and DAOs
from db.database import initialize_database
from db import student_dao
from db import user_dao  # user_dao.authenticate_user(...) will be used
from db import faculty_dao  # added faculty DAO support


# ---------------------------------------------------------------------------
# Helper: convert sqlite3.Row (and nested rows/lists/dicts) into plain JSONable objects
# ---------------------------------------------------------------------------
def _make_serializable(value):
    """
    Convert sqlite3.Row -> dict, lists containing Row -> list of dicts,
    or dicts containing Row/list nested structures into plain serializable types.
    Recurses into nested lists/dicts.
    """
    # None
    if value is None:
        return None

    # Single sqlite3.Row -> dict
    if isinstance(value, sqlite3.Row):
        return dict(value)

    # List/Tuple -> convert each element
    if isinstance(value, (list, tuple)):
        out = []
        for v in value:
            out.append(_make_serializable(v))
        return out

    # Dict -> walk and convert nested values
    if isinstance(value, dict):
        new = {}
        for k, v in value.items():
            new[k] = _make_serializable(v)
        return new

    # primitive type (str/int/float/bool) -> return as-is
    return value


# ---------------------------------------------------------------------------
# Performance tracking helper
# ---------------------------------------------------------------------------
class PerformanceTracker:
    """
    Simple performance tracker that records per-request durations (seconds)
    and computes average latency (ms) and throughput (requests per second).
    Keeps an in-memory sliding window to avoid unbounded memory usage.
    """
    def __init__(self, max_samples: int = 1000):
        self.start_time = time.time()
        self.total_requests = 0
        self.samples = []
        self.max_samples = max_samples

    def record(self, duration_seconds: float):
        self.total_requests += 1
        self.samples.append(duration_seconds)
        if len(self.samples) > self.max_samples:
            # drop oldest
            self.samples.pop(0)

    def summary(self):
        if not self.samples:
            return {
                "avg_latency_ms": 0.0,
                "throughput_rps": 0.0,
                "total_requests": self.total_requests
            }
        avg_latency_ms = mean(self.samples) * 1000.0
        elapsed = max(time.time() - self.start_time, 1e-6)
        throughput = self.total_requests / elapsed
        return {
            "avg_latency_ms": round(avg_latency_ms, 3),
            "throughput_rps": round(throughput, 3),
            "total_requests": self.total_requests
        }

    def print_summary(self):
        s = self.summary()
        print(f"[PERF] Avg latency: {s['avg_latency_ms']} ms | Throughput: {s['throughput_rps']} req/s | Total: {s['total_requests']}")

    def log_to_file(self, filename: str = "server_performance.log"):
        s = self.summary()
        try:
            with open(filename, "a") as fh:
                fh.write(f"{time.ctime()} | avg_latency_ms={s['avg_latency_ms']} | throughput_rps={s['throughput_rps']} | total_requests={s['total_requests']}\n")
        except Exception:
            # non-fatal; we won't crash the server if logging fails
            pass


# ---------------------------------------------------------------------------
# Server class
# ---------------------------------------------------------------------------
class UniversityServer:
    """
    Main TCP server for the University Management System.

    Synchronous handling (one connection at a time) suitable for small demos.
    """

    def __init__(self, host: str = "127.0.0.1", port: int = 5000):
        self.host = host
        self.port = port
        self.server_socket: Optional[socket.socket] = None
        self.running: bool = False
        self.tracker = PerformanceTracker(max_samples=500)

        # Initialize DB (create tables / demo users)
        initialize_database()
        print("[SERVER] Database initialized and ready.")

    # ------------------------------------------------------------------
    # Server lifecycle: start / accept / stop
    # ------------------------------------------------------------------
    def start(self) -> None:
        """Start listening for incoming TCP connections."""
        try:
            # Create TCP socket (IPv4)
            self.server_socket = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            # Allow quick restart on same port during development
            self.server_socket.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            # Bind to address and port
            self.server_socket.bind((self.host, self.port))
            # Start listening (backlog 5)
            self.server_socket.listen(5)

            self.running = True
            print(f"[SERVER] ✓ Listening on {self.host}:{self.port}")
            print("[SERVER] Ready to accept connections. Press Ctrl+C to quit.")

            # Enter accept loop
            self._accept_connections()

        except KeyboardInterrupt:
            print("\n[SERVER] Keyboard interrupt received — shutting down...")
            self.stop()
        except OSError as e:
            print(f"[SERVER ERROR] Failed to start: {e}")
            sys.exit(1)
        except Exception as e:
            print(f"[SERVER FATAL] Unexpected error: {e}")
            self.stop()
            sys.exit(1)

    def _accept_connections(self) -> None:
        """Accept connections in a loop and handle them synchronously (one per connection)."""
        while self.running:
            try:
                client_socket, client_address = self.server_socket.accept()
                print(f"\n[SERVER] ✓ Client connected: {client_address}")

                # Handle client in its own method (synchronous for milestone 3/4)
                # Later milestones can introduce concurrency/async.
                self._handle_client(client_socket, client_address)

            except KeyboardInterrupt:
                print("\n[SERVER] Stopping accept loop...")
                break
            except Exception as e:
                print(f"[SERVER ERROR] Error accepting connection: {e}")
                continue

    def stop(self) -> None:
        """Stop the server and close listening socket."""
        self.running = False
        if self.server_socket:
            try:
                self.server_socket.close()
                print("[SERVER] Socket closed")
            except Exception:
                pass
        # Log final performance summary
        self.tracker.print_summary()
        self.tracker.log_to_file()

    # ------------------------------------------------------------------
    # Client handling
    # ------------------------------------------------------------------
    def _handle_client(self, client_socket: socket.socket, client_address: Tuple[str, int]) -> None:
        """
        Handle a connected client until they disconnect or send QUIT.

        We maintain a local `user_session` dict for that connection after successful LOGIN.
        """
        user_session: Optional[dict] = None  # will hold {'username':..., 'role':..., 'created_at':...}

        try:
            while self.running:
                # Receive up to 8192 bytes (adjust as needed)
                try:
                    raw_bytes = client_socket.recv(8192)
                except ConnectionResetError:
                    print(f"[SERVER] Connection reset by peer: {client_address}")
                    break
                except OSError as e:
                    print(f"[SERVER] Socket error receiving from {client_address}: {e}")
                    break

                if not raw_bytes:
                    # empty bytes mean client closed connection
                    print(f"[SERVER] Client {client_address} disconnected (no data)")
                    break

                # Decode bytes -> str, and normalize whitespace/newlines
                try:
                    raw_message = raw_bytes.decode("utf-8").strip()
                except UnicodeDecodeError:
                    # If client sends non-UTF8 data, respond with MALFORMED
                    resp = create_response("ERROR", ResponseStatus.MALFORMED.value, {"error": "Non-UTF8 payload"})
                    self._safe_send(client_socket, resp.to_string().encode("utf-8"))
                    continue

                if not raw_message:
                    # nothing useful after stripping
                    continue

                print(f"[SERVER] Received from {client_address}: {raw_message!r}")

                # Parse into Message object
                try:
                    msg = Message.from_string(raw_message)
                except ValueError as e:
                    resp = create_response(
                        "ERROR",
                        ResponseStatus.MALFORMED.value,
                        {"error": f"Malformed message: {e}"}
                    )
                    self._safe_send(client_socket, resp.to_string().encode("utf-8"))
                    continue

                # Measure handling time
                start_time = time.time()
                response = self._process_command(msg, user_session)
                elapsed = time.time() - start_time
                # Record performance metrics
                try:
                    self.tracker.record(elapsed)
                except Exception:
                    # safe-guard: don't let metrics break server functionality
                    pass

                # If the command was LOGIN and succeeded, update user_session
                if msg.message_type == "LOGIN" and response.status == ResponseStatus.OK.value:
                    try:
                        session_dict = json.loads(response.data) if response.data else {}
                    except Exception:
                        session_dict = None
                    user_session = session_dict

                # Serialize & Send the response back
                response_str = response.to_string()
                if not self._safe_send(client_socket, response_str.encode("utf-8")):
                    # If send failed, break the connection loop
                    break

                print(f"[SERVER] Sent to {client_address}: {response_str!r}")

                # If client asked to quit, break loop and close socket
                if msg.message_type == "QUIT":
                    print(f"[SERVER] Client {client_address} requested quit")
                    break

                # Optionally: print summary every N requests
                if self.tracker.total_requests and self.tracker.total_requests % 50 == 0:
                    self.tracker.print_summary()

        except Exception as e:
            print(f"[SERVER ERROR] Error handling client {client_address}: {e}")
        finally:
            try:
                client_socket.close()
            except Exception:
                pass
            print(f"[SERVER] Closed connection to {client_address}")

    # ------------------------------------------------------------------
    # Command processing with RBAC (now includes faculty handlers)
    # ------------------------------------------------------------------
    def _process_command(self, message: Message, user_session: Optional[dict]) -> Message:
        """
        Interpret incoming Message and return an appropriate response Message.

        `user_session` is a dict when the client is authenticated, otherwise None.
        """
        cmd = message.message_type
        args = message.args

        # -------------------- LOGIN --------------------
        if cmd == "LOGIN":
            # Expect: LOGIN|username|password
            if len(args) < 2:
                return create_response("LOGIN", ResponseStatus.ERROR.value, {"error": "Usage: LOGIN|username|password"})

            username, password = args[0], args[1]
            # Authenticate using user_dao
            try:
                user = user_dao.authenticate_user(username, password)
            except Exception as e:
                return create_response("LOGIN", ResponseStatus.ERROR.value, {"error": f"Authentication error: {str(e)}"})

            if user:
                print(f"[AUTH] ✓ {username} logged in as {user.get('role')}")
                # Return user info as JSON data (client stores session)
                return create_response("LOGIN", ResponseStatus.OK.value, user)
            else:
                print(f"[AUTH] ✗ Failed login attempt for {username}")
                return create_response("LOGIN", ResponseStatus.UNAUTHORIZED.value, {"error": "Invalid username or password"})

        # -------------------- ECHO --------------------
        elif cmd == "ECHO":
            text = " ".join(args) if args else ""
            return create_response("ECHO", ResponseStatus.OK.value, {"echo": text})

        # -------------------- STUDENT_LIST --------------------
        elif cmd == "STUDENT_LIST":
            # Require login to list students
            if user_session is None:
                return create_response("STUDENT_LIST", ResponseStatus.UNAUTHORIZED.value, {"error": "Please login first"})
            try:
                students = student_dao.get_all_students()
                payload = {"students": students, "count": len(students)}
                return create_response("STUDENT_LIST", ResponseStatus.OK.value, _make_serializable(payload))
            except Exception as e:
                return create_response("STUDENT_LIST", ResponseStatus.ERROR.value, {"error": str(e)})

        # -------------------- STUDENT_READ --------------------
        elif cmd == "STUDENT_READ":
            if user_session is None:
                return create_response("STUDENT_READ", ResponseStatus.UNAUTHORIZED.value, {"error": "Please login first"})
            if not args:
                return create_response("STUDENT_READ", ResponseStatus.ERROR.value, {"error": "Missing student_id"})
            sid = args[0]
            try:
                student = student_dao.get_student(sid)
                if student:
                    return create_response("STUDENT_READ", ResponseStatus.OK.value, _make_serializable(student))
                else:
                    return create_response("STUDENT_READ", ResponseStatus.NOT_FOUND.value, {"error": f"Student {sid} not found"})
            except Exception as e:
                return create_response("STUDENT_READ", ResponseStatus.ERROR.value, {"error": str(e)})

        # -------------------- STUDENT_WRITE --------------------
        elif cmd == "STUDENT_WRITE":
            # Only admin can create/update students
            if user_session is None or user_session.get("role") != "admin":
                return create_response("STUDENT_WRITE", ResponseStatus.UNAUTHORIZED.value, {"error": "Administrator privileges required"})
            if len(args) < 6:
                return create_response("STUDENT_WRITE", ResponseStatus.ERROR.value, {"error": "Expected format: STUDENT_WRITE|id|name|email|gpa|major|year"})
            sid, name, email, gpa, major, year = args[:6]
            try:
                student_dao.add_or_update_student(sid, name, email, float(gpa), major, int(year))
                student = student_dao.get_student(sid)
                return create_response("STUDENT_WRITE", ResponseStatus.OK.value, _make_serializable(student))
            except Exception as e:
                # Return server-side error message
                return create_response("STUDENT_WRITE", ResponseStatus.ERROR.value, {"error": str(e)})

        # -------------------- STUDENT_DELETE --------------------
        elif cmd == "STUDENT_DELETE":
            # Only admin can delete students
            if user_session is None or user_session.get("role") != "admin":
                return create_response("STUDENT_DELETE", ResponseStatus.UNAUTHORIZED.value, {"error": "Administrator privileges required"})
            if not args:
                return create_response("STUDENT_DELETE", ResponseStatus.ERROR.value, {"error": "Missing student_id"})
            sid = args[0]
            try:
                deleted = student_dao.delete_student(sid)
                if deleted:
                    return create_response("STUDENT_DELETE", ResponseStatus.OK.value, {"deleted": sid})
                else:
                    return create_response("STUDENT_DELETE", ResponseStatus.NOT_FOUND.value, {"error": f"Student {sid} not found"})
            except Exception as e:
                return create_response("STUDENT_DELETE", ResponseStatus.ERROR.value, {"error": str(e)})

        # -------------------- FACULTY_LIST --------------------
        elif cmd == "FACULTY_LIST":
            # Require login (any authenticated user can view faculty)
            if user_session is None:
                return create_response("FACULTY_LIST", ResponseStatus.UNAUTHORIZED.value, {"error": "Please login first"})
            try:
                faculty = faculty_dao.get_all_faculty()
                payload = {"faculty": faculty, "count": len(faculty)}
                return create_response("FACULTY_LIST", ResponseStatus.OK.value, _make_serializable(payload))
            except Exception as e:
                return create_response("FACULTY_LIST", ResponseStatus.ERROR.value, {"error": str(e)})

        # -------------------- FACULTY_READ --------------------
        elif cmd == "FACULTY_READ":
            if user_session is None:
                return create_response("FACULTY_READ", ResponseStatus.UNAUTHORIZED.value, {"error": "Please login first"})
            if not args:
                return create_response("FACULTY_READ", ResponseStatus.ERROR.value, {"error": "Missing faculty_id"})
            fid = args[0]
            try:
                record = faculty_dao.get_faculty(fid)
                if record:
                    return create_response("FACULTY_READ", ResponseStatus.OK.value, _make_serializable(record))
                else:
                    return create_response("FACULTY_READ", ResponseStatus.NOT_FOUND.value, {"error": f"Faculty {fid} not found"})
            except Exception as e:
                return create_response("FACULTY_READ", ResponseStatus.ERROR.value, {"error": str(e)})

        # -------------------- FACULTY_WRITE --------------------
        elif cmd == "FACULTY_WRITE":
            # Only admin can create/update faculty
            if user_session is None or user_session.get("role") != "admin":
                return create_response("FACULTY_WRITE", ResponseStatus.UNAUTHORIZED.value, {"error": "Administrator privileges required"})
            # Expect: FACULTY_WRITE|faculty_id|name|email|department|title|hire_year
            if len(args) < 6:
                return create_response("FACULTY_WRITE", ResponseStatus.ERROR.value, {"error": "Expected format: FACULTY_WRITE|id|name|email|department|title|hire_year"})
            fid, name, email, department, title, hire_year = args[:6]

            # hire_year may be empty or non-int -> handle gracefully
            try:
                hy = int(hire_year) if hire_year not in (None, "", "None") else None
            except ValueError:
                return create_response("FACULTY_WRITE", ResponseStatus.ERROR.value, {"error": "hire_year must be an integer or empty"})

            try:
                # Use DAO upsert
                faculty_dao.add_or_update_faculty(
                    faculty_id=fid.strip(),
                    name=name.strip(),
                    email=email.strip(),
                    department=(department or "Unknown").strip(),
                    title=(title or "Lecturer").strip(),
                    hire_year=hy
                )
                # Fetch canonical record
                record = faculty_dao.get_faculty(fid)
                if not record:
                    return create_response("FACULTY_WRITE", ResponseStatus.ERROR.value, {"error": f"Faculty record for ID '{fid}' could not be retrieved after write"})
                return create_response("FACULTY_WRITE", ResponseStatus.OK.value, _make_serializable(record))
            except Exception as e:
                return create_response("FACULTY_WRITE", ResponseStatus.ERROR.value, {"error": f"Failed to write faculty record: {str(e)}"})

        # -------------------- FACULTY_DELETE --------------------
        elif cmd == "FACULTY_DELETE":
            # Only admin can delete faculty
            if user_session is None or user_session.get("role") != "admin":
                return create_response("FACULTY_DELETE", ResponseStatus.UNAUTHORIZED.value, {"error": "Administrator privileges required"})
            if not args:
                return create_response("FACULTY_DELETE", ResponseStatus.ERROR.value, {"error": "Missing faculty_id"})
            fid = args[0]
            try:
                result = faculty_dao.delete_faculty(fid)
                # Result may be boolean or dict
                deleted = False
                if isinstance(result, dict):
                    deleted = result.get("success", False)
                else:
                    deleted = bool(result)
                if deleted:
                    return create_response("FACULTY_DELETE", ResponseStatus.OK.value, {"deleted": fid})
                else:
                    return create_response("FACULTY_DELETE", ResponseStatus.NOT_FOUND.value, {"error": f"Faculty {fid} not found"})
            except Exception as e:
                return create_response("FACULTY_DELETE", ResponseStatus.ERROR.value, {"error": str(e)})

        # -------------------- QUIT --------------------
        elif cmd == "QUIT":
            return create_response("QUIT", ResponseStatus.OK.value, {"message": "Goodbye!"})

        # -------------------- UNKNOWN COMMAND --------------------
        else:
            return create_response(cmd, ResponseStatus.INVALID_COMMAND.value, {"error": f"Unknown command: {cmd}"})

    # ------------------------------------------------------------------
    # Safe send helper
    # ------------------------------------------------------------------
    def _safe_send(self, sock: socket.socket, data: bytes) -> bool:
        """
        Send bytes to socket and catch common socket errors.
        Returns True if send succeeded, False otherwise.
        """
        try:
            sock.send(data)
            return True
        except BrokenPipeError:
            # Peer closed connection
            return False
        except OSError as e:
            print(f"[SERVER] Socket send error: {e}")
            return False
        except Exception as e:
            print(f"[SERVER] Unexpected send error: {e}")
            return False


# ----------------------------------------------------------------------
# Entry point
# ----------------------------------------------------------------------
def main() -> None:
    server = UniversityServer(host="127.0.0.1", port=5000)
    server.start()


if __name__ == "__main__":
    main()
