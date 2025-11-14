"""
test_protocol.py
Unit tests for the message protocol.

Tests verify that:
- Messages are correctly serialized to strings
- Strings are correctly deserialized to messages
- Request and response formats work correctly
- Error handling for malformed messages
"""

import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent.parent / "src"))

from core.protocol import Message, ResponseStatus, create_request, create_response


class TestMessageSerialization:
    """Test message serialization (object to string)."""
    
    def test_request_with_no_args(self):
        """Test serializing a request with no arguments."""
        msg = create_request("ECHO")
        assert msg.to_string() == "ECHO"
    
    def test_request_with_single_arg(self):
        """Test serializing a request with one argument."""
        msg = create_request("STUDENT_READ", "S001")
        assert msg.to_string() == "STUDENT_READ|S001"
    
    def test_request_with_multiple_args(self):
        """Test serializing a request with multiple arguments."""
        msg = create_request("STUDENT_WRITE", "S001", "Alice", "alice@example.com")
        assert msg.to_string() == "STUDENT_WRITE|S001|Alice|alice@example.com"
    
    def test_response_ok(self):
        """Test serializing an OK response."""
        msg = create_response("ECHO", ResponseStatus.OK.value, {"echo": "hello"})
        result = msg.to_string()
        assert result.startswith("OK|ECHO|")
        assert "hello" in result


class TestMessageDeserialization:
    """Test message deserialization (string to object)."""
    
    def test_parse_simple_request(self):
        """Test parsing a simple request."""
        msg = Message.from_string("STUDENT_LIST")
        assert msg.message_type == "STUDENT_LIST"
        assert msg.args == []
    
    def test_parse_request_with_args(self):
        """Test parsing a request with arguments."""
        msg = Message.from_string("STUDENT_READ|S001")
        assert msg.message_type == "STUDENT_READ"
        assert msg.args == ["S001"]
    
    def test_parse_request_with_multiple_args(self):
        """Test parsing a request with multiple arguments."""
        msg = Message.from_string("STUDENT_WRITE|S001|Alice|alice@example.com")
        assert msg.message_type == "STUDENT_WRITE"
        assert msg.args == ["S001", "Alice", "alice@example.com"]
    
    def test_parse_response(self):
        """Test parsing a response message."""
        msg = Message.from_string('OK|ECHO|{"echo": "hello"}')
        assert msg.status == "OK"
        assert msg.message_type == "ECHO"


class TestRoundTrip:
    """Test serialization followed by deserialization (round-trip)."""
    
    def test_echo_roundtrip(self):
        """Test that ECHO survives serialization round-trip."""
        original = create_request("ECHO", "Hello")
        serialized = original.to_string()
        deserialized = Message.from_string(serialized)
        assert deserialized.message_type == original.message_type
        assert deserialized.args == original.args
    
    def test_student_write_roundtrip(self):
        """Test that STUDENT_WRITE survives round-trip."""
        original = create_request("STUDENT_WRITE", "S001", "Alice", "alice@example.com", "3.8")
        serialized = original.to_string()
        deserialized = Message.from_string(serialized)
        assert deserialized.message_type == original.message_type
        assert len(deserialized.args) == len(original.args)


class TestErrorHandling:
    """Test error handling for invalid messages."""
    
    def test_empty_message_raises(self):
        """Test that empty message raises ValueError."""
        try:
            Message.from_string("")
            assert False, "Should have raised ValueError"
        except ValueError:
            pass  # Expected
    
    def test_whitespace_only_raises(self):
        """Test that whitespace-only message raises ValueError."""
        try:
            Message.from_string("   ")
            assert False, "Should have raised ValueError"
        except ValueError:
            pass  # Expected


# Run tests if executed directly
if __name__ == "__main__":
    pytest.main([__file__, "-v"])