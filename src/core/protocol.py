"""
protocol.py
Defines the message protocol for communication between client and server.

This module implements a simple but robust text-based protocol where:
1. Client sends a command (e.g., "ECHO", "STUDENT_READ", "STUDENT_WRITE")
2. Server processes the command
3. Server sends back a response with a status and data

Protocol Format (Request):
    COMMAND|argument1|argument2|...
    
Protocol Format (Response):
    STATUS|message|data
    where STATUS is one of: OK, ERROR, NOT_FOUND, UNAUTHORIZED

Example messages:
    Request:  ECHO|Hello from client
    Response: OK|Echo received|Hello from client
    
    Request:  STUDENT_READ|12345
    Response: OK|Student found|{"id": "12345", "name": "Alice", "gpa": 3.8}
    
    Request:  STUDENT_WRITE|12345|Alice|3.8
    Response: OK|Student updated|{"id": "12345", "name": "Alice", "gpa": 3.8}
"""

import json
from typing import Dict, List, Optional, Tuple
from enum import Enum


class ResponseStatus(Enum):
    """Status codes for server responses."""
    OK = "OK"                      # Command succeeded
    ERROR = "ERROR"                # Generic error
    NOT_FOUND = "NOT_FOUND"        # Resource not found
    UNAUTHORIZED = "UNAUTHORIZED"  # User lacks permissions
    INVALID_COMMAND = "INVALID_COMMAND"  # Unknown command
    MALFORMED = "MALFORMED"        # Message format invalid


class MessageType(Enum):
    """Types of messages the protocol supports."""
    ECHO = "ECHO"                          # Simple echo (for testing)
    STUDENT_READ = "STUDENT_READ"          # Read student record
    STUDENT_WRITE = "STUDENT_WRITE"        # Write/update student record
    STUDENT_DELETE = "STUDENT_DELETE"      # Delete student record
    STUDENT_LIST = "STUDENT_LIST"          # List all students
    QUIT = "QUIT"                          # Client disconnect


class Message:
    """
    Represents a single message in the UMS protocol.
    
    This class handles serialization (object → string) and deserialization
    (string → object) so both client and server can easily work with messages.
    """
    
    def __init__(
        self,
        message_type: str,
        args: Optional[List[str]] = None,
        status: Optional[str] = None,
        data: Optional[str] = None
    ):
        """
        Initialize a Message.
        
        Args:
            message_type: Command name (e.g., "ECHO", "STUDENT_READ")
            args: List of arguments for the command
            status: Response status (for responses only)
            data: Response data as JSON string (for responses only)
        """
        self.message_type = message_type
        self.args = args or []
        self.status = status
        self.data = data
    
    def to_string(self) -> str:
        """
        Convert message to a network-transmissible string.
        
        Request format: TYPE|arg1|arg2|...
        Response format: STATUS|TYPE|data_json
        
        Returns:
            String representation ready to send over TCP socket
        """
        if self.status:
            # This is a response message
            return f"{self.status}|{self.message_type}|{self.data or ''}"
        else:
            # This is a request message
            args_str = "|".join(self.args)
            if args_str:
                return f"{self.message_type}|{args_str}"
            else:
                return self.message_type
    
    @staticmethod
    def from_string(raw_message: str) -> 'Message':
        """
        Parse a string received from the network into a Message object.
        
        Handles both request and response formats.
        
        Args:
            raw_message: String received from socket
            
        Returns:
            Message object parsed from the string
            
        Raises:
            ValueError: If message format is invalid
        """
        if not raw_message or not raw_message.strip():
            raise ValueError("Empty message")
        
        parts = raw_message.split("|")
        
        if len(parts) < 1:
            raise ValueError("Malformed message: no parts")
        
        first_part = parts[0]
        
        # Determine if this is a request or response
        # Responses have STATUS as first part (OK, ERROR, etc.)
        # Requests have COMMAND as first part (ECHO, STUDENT_READ, etc.)
        is_response = first_part in [status.value for status in ResponseStatus]
        
        if is_response:
            # Response format: STATUS|TYPE|data
            status = parts[0] if len(parts) > 0 else "OK"
            message_type = parts[1] if len(parts) > 1 else "UNKNOWN"
            data = parts[2] if len(parts) > 2 else ""
            return Message(message_type, status=status, data=data)
        else:
            # Request format: TYPE|arg1|arg2|...
            message_type = parts[0]
            args = parts[1:] if len(parts) > 1 else []
            return Message(message_type, args=args)
    
    def __repr__(self) -> str:
        """String representation for debugging."""
        if self.status:
            return f"Message(type={self.message_type}, status={self.status}, data={self.data})"
        else:
            return f"Message(type={self.message_type}, args={self.args})"


def create_request(message_type: str, *args: str) -> Message:
    """
    Helper function to create a request message.
    
    Usage:
        msg = create_request("ECHO", "Hello")
        msg = create_request("STUDENT_READ", "12345")
    """
    return Message(message_type, args=list(args))


def create_response(
    message_type: str,
    status: str = ResponseStatus.OK.value,
    data: Optional[Dict] = None
) -> Message:
    """
    Helper function to create a response message.
    
    Usage:
        msg = create_response("ECHO", "OK", {"echo": "Hello"})
        msg = create_response("STUDENT_READ", "ERROR", {"error": "Not found"})
    """
    data_str = json.dumps(data) if data else ""
    return Message(message_type, status=status, data=data_str)