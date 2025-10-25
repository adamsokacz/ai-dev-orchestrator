#!/usr/bin/env python3
"""
Unit tests for logging_metrics module.
"""

import json
import shutil
import tempfile
import time
from pathlib import Path
from unittest import TestCase, mock

from project.logging_metrics import (
    LogLevel,
    LogMetrics,
    LogRotator,
    StructuredLogger,
    cleanup_old_logs,
    export_log_metrics,
    get_log_metrics,
    get_logger,
    reset_global_logger,
)


class TestLoggingMetrics(TestCase):
    """Test logging metrics functionality."""

    def setUp(self):
        """Set up test fixtures."""
        self.tmp_dir = Path(tempfile.mkdtemp())
        self.addCleanup(lambda: shutil.rmtree(self.tmp_dir))
        reset_global_logger()  # Reset global logger for each test

    def test_log_level_enum(self):
        """Test LogLevel enum values."""
        self.assertEqual(LogLevel.DEBUG.value, "DEBUG")
        self.assertEqual(LogLevel.INFO.value, "INFO")
        self.assertEqual(LogLevel.WARNING.value, "WARNING")
        self.assertEqual(LogLevel.ERROR.value, "ERROR")
        self.assertEqual(LogLevel.CRITICAL.value, "CRITICAL")

    def test_log_metrics_creation(self):
        """Test LogMetrics dataclass creation."""
        metrics = LogMetrics(
            total_entries=100,
            entries_by_level={"INFO": 80, "ERROR": 20},
            entries_by_event={"test_event": 50},
            error_count=20,
            warning_count=5,
            last_entry_time="2023-01-01T00:00:00Z",
            first_entry_time="2023-01-01T00:00:00Z",
            log_file_size_bytes=1024,
            rotation_count=1
        )
        
        self.assertEqual(metrics.total_entries, 100)
        self.assertEqual(metrics.entries_by_level["INFO"], 80)
        self.assertEqual(metrics.entries_by_event["test_event"], 50)
        self.assertEqual(metrics.error_count, 20)
        self.assertEqual(metrics.warning_count, 5)
        self.assertEqual(metrics.log_file_size_bytes, 1024)
        self.assertEqual(metrics.rotation_count, 1)

    def test_log_rotator_should_rotate(self):
        """Test log rotation detection."""
        rotator = LogRotator(max_size_mb=0.001)  # 1KB limit
        
        # Create a small log file
        log_file = self.tmp_dir / "test.log"
        log_file.write_text("small content")
        
        self.assertFalse(rotator.should_rotate(log_file))
        
        # Create a large log file
        large_content = "x" * 2000  # 2KB
        log_file.write_text(large_content)
        
        self.assertTrue(rotator.should_rotate(log_file))

    def test_log_rotator_rotate_log(self):
        """Test log rotation functionality."""
        rotator = LogRotator(max_size_mb=0.001, max_files=2)
        
        # Create a log file
        log_file = self.tmp_dir / "run.jsonl"
        log_file.write_text("test content")
        
        # Rotate the log
        new_log_file = rotator.rotate_log(log_file)
        
        self.assertEqual(new_log_file, log_file)
        self.assertFalse(log_file.exists())
        
        # Check that rotated file exists
        rotated_files = list(self.tmp_dir.glob("run_*.jsonl"))
        self.assertEqual(len(rotated_files), 1)

    def test_structured_logger_creation(self):
        """Test StructuredLogger creation."""
        logger = StructuredLogger(
            log_file=self.tmp_dir / "test.jsonl",
            max_size_mb=1.0,
            max_files=3,
            session_id="test_session",
            user_id="test_user"
        )
        
        self.assertEqual(logger.session_id, "test_session")
        self.assertEqual(logger.user_id, "test_user")
        self.assertEqual(logger.rotator.max_size_bytes, 1024 * 1024)

    def test_structured_logger_log_methods(self):
        """Test structured logger log methods."""
        logger = StructuredLogger(log_file=self.tmp_dir / "test.jsonl")
        
        # Test different log levels
        logger.debug("test_debug", "Debug message", {"key": "value"})
        logger.info("test_info", "Info message", {"key": "value"})
        logger.warning("test_warning", "Warning message", {"key": "value"})
        logger.error("test_error", "Error message", {"key": "value"})
        logger.critical("test_critical", "Critical message", {"key": "value"})
        
        # Check that log file was created
        self.assertTrue(logger.log_file.exists())
        
        # Read and verify log entries
        entries = logger._read_log_entries()
        self.assertEqual(len(entries), 5)
        
        # Check log levels
        levels = [entry["level"] for entry in entries]
        self.assertIn("DEBUG", levels)
        self.assertIn("INFO", levels)
        self.assertIn("WARNING", levels)
        self.assertIn("ERROR", levels)
        self.assertIn("CRITICAL", levels)

    def test_structured_logger_metrics(self):
        """Test logging metrics calculation."""
        logger = StructuredLogger(log_file=self.tmp_dir / "test.jsonl")
        
        # Add some log entries
        logger.info("test_event", "Test message 1")
        logger.error("error_event", "Error message")
        logger.warning("warning_event", "Warning message")
        logger.info("test_event", "Test message 2")
        
        # Get metrics
        metrics = logger.get_metrics()
        
        self.assertEqual(metrics.total_entries, 4)
        self.assertEqual(metrics.entries_by_level["INFO"], 2)
        self.assertEqual(metrics.entries_by_level["ERROR"], 1)
        self.assertEqual(metrics.entries_by_level["WARNING"], 1)
        self.assertEqual(metrics.entries_by_event["test_event"], 2)
        self.assertEqual(metrics.entries_by_event["error_event"], 1)
        self.assertEqual(metrics.error_count, 1)
        self.assertEqual(metrics.warning_count, 1)

    def test_structured_logger_filter_entries(self):
        """Test log entry filtering."""
        logger = StructuredLogger(log_file=self.tmp_dir / "test.jsonl")
        
        # Add log entries with different levels and events
        logger.info("event1", "Message 1")
        logger.error("event2", "Message 2")
        logger.info("event1", "Message 3")
        logger.warning("event3", "Message 4")
        
        # Test filtering by level
        info_entries = logger.get_log_entries(level=LogLevel.INFO)
        self.assertEqual(len(info_entries), 2)
        
        # Test filtering by event
        event1_entries = logger.get_log_entries(event="event1")
        self.assertEqual(len(event1_entries), 2)
        
        # Test filtering by both level and event
        info_event1_entries = logger.get_log_entries(level=LogLevel.INFO, event="event1")
        self.assertEqual(len(info_event1_entries), 2)
        
        # Test limit
        limited_entries = logger.get_log_entries(limit=2)
        self.assertEqual(len(limited_entries), 2)

    def test_structured_logger_export_metrics(self):
        """Test metrics export functionality."""
        logger = StructuredLogger(log_file=self.tmp_dir / "test.jsonl")
        
        # Add some log entries
        logger.info("test_event", "Test message")
        logger.error("error_event", "Error message")
        
        # Export metrics
        export_path = self.tmp_dir / "metrics.json"
        logger.export_metrics(export_path)
        
        # Check that export file was created
        self.assertTrue(export_path.exists())
        
        # Load and verify exported data
        with export_path.open("r") as f:
            exported_data = json.load(f)
        
        self.assertIn("total_entries", exported_data)
        self.assertIn("entries_by_level", exported_data)
        self.assertIn("entries_by_event", exported_data)
        self.assertIn("error_count", exported_data)
        self.assertIn("export_timestamp", exported_data)

    def test_global_logger_functions(self):
        """Test global logger functions."""
        # Test get_logger
        logger = get_logger(session_id="test_session")
        self.assertIsInstance(logger, StructuredLogger)
        self.assertEqual(logger.session_id, "test_session")
        
        # Test get_log_metrics
        metrics = get_log_metrics()
        self.assertIsInstance(metrics, LogMetrics)
        
        # Test export_log_metrics
        export_path = self.tmp_dir / "global_metrics.json"
        export_log_metrics(export_path)
        self.assertTrue(export_path.exists())

    def test_cleanup_old_logs(self):
        """Test cleanup of old log files."""
        # Create some old log files
        old_file1 = self.tmp_dir / "old_log1.jsonl"
        old_file2 = self.tmp_dir / "old_log2.jsonl"
        current_file = self.tmp_dir / "run.jsonl"
        
        old_file1.write_text("old content 1")
        old_file2.write_text("old content 2")
        current_file.write_text("current content")
        
        # Mock file modification times to make them old
        with mock.patch("pathlib.Path.stat") as mock_stat:
            def mock_stat_side_effect(self):
                # Return different mtime for different files
                if self.name == "run.jsonl":
                    return mock.Mock(st_mtime=time.time())  # Current time
                else:
                    return mock.Mock(st_mtime=0)  # Very old timestamp
            
            mock_stat.side_effect = mock_stat_side_effect
            
            removed_count = cleanup_old_logs(max_age_days=30)
            
            # Should remove old files but not current one
            self.assertEqual(removed_count, 2)
            self.assertFalse(old_file1.exists())
            self.assertFalse(old_file2.exists())
            self.assertTrue(current_file.exists())

    def test_log_rotation_integration(self):
        """Test log rotation integration with structured logger."""
        # Create a logger with very small size limit
        logger = StructuredLogger(
            log_file=self.tmp_dir / "test.jsonl",
            max_size_mb=0.001,  # 1KB limit
            max_files=2
        )
        
        # Add enough content to trigger rotation
        large_content = "x" * 2000  # 2KB
        for i in range(10):
            logger.info("test_event", f"Message {i}", {"content": large_content})
        
        # Check that rotation occurred
        self.assertGreater(logger.metrics.rotation_count, 0)
        
        # Check that rotated files exist
        rotated_files = list(self.tmp_dir.glob("test_*.jsonl"))
        self.assertGreater(len(rotated_files), 0)

    def test_logger_session_and_user_tracking(self):
        """Test session and user ID tracking in logs."""
        logger = StructuredLogger(
            log_file=self.tmp_dir / "test.jsonl",
            session_id="session_123",
            user_id="user_456"
        )
        
        logger.info("test_event", "Test message")
        
        # Read log entry and check session/user IDs
        entries = logger._read_log_entries()
        self.assertEqual(len(entries), 1)
        
        entry = entries[0]
        self.assertEqual(entry["session_id"], "session_123")
        self.assertEqual(entry["user_id"], "user_456")

    def test_correlation_id_tracking(self):
        """Test correlation ID tracking in logs."""
        logger = StructuredLogger(log_file=self.tmp_dir / "test.jsonl")
        
        correlation_id = "corr_789"
        logger.info("test_event", "Test message", correlation_id=correlation_id)
        
        # Read log entry and check correlation ID
        entries = logger._read_log_entries()
        self.assertEqual(len(entries), 1)
        
        entry = entries[0]
        self.assertEqual(entry["correlation_id"], correlation_id)
