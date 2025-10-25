"""Tests for error recovery and resilience functionality."""

import hashlib
import json
import shutil
import sys
import tempfile
import time
from pathlib import Path
from unittest import TestCase, mock

WORKSPACE_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(WORKSPACE_ROOT))

from project.error_recovery import (  # noqa: E402
    ErrorType,
    RecoveryAction,
    Checkpoint,
    ErrorContext,
    RecoveryResult,
    ErrorRecoveryManager,
    with_error_recovery,
    create_recovery_manager,
    validate_checkpoint_integrity,
    get_recovery_statistics,
)
from project.logging_util import read_logs  # noqa: E402


class TestErrorRecovery(TestCase):
    """Test cases for error recovery functionality."""
    
    def setUp(self):
        """Set up test environment."""
        self.tmp_dir = Path(tempfile.mkdtemp())
        self.addCleanup(lambda: shutil.rmtree(self.tmp_dir) if self.tmp_dir.exists() else None)
    
    def test_error_type_enum(self):
        """Test ErrorType enum values."""
        self.assertEqual(ErrorType.TRANSIENT.value, "transient")
        self.assertEqual(ErrorType.PERMANENT.value, "permanent")
        self.assertEqual(ErrorType.RESOURCE.value, "resource")
        self.assertEqual(ErrorType.NETWORK.value, "network")
        self.assertEqual(ErrorType.DEPENDENCY.value, "dependency")
        self.assertEqual(ErrorType.PERMISSION.value, "permission")
        self.assertEqual(ErrorType.CORRUPTION.value, "corruption")
    
    def test_recovery_action_enum(self):
        """Test RecoveryAction enum values."""
        self.assertEqual(RecoveryAction.RETRY.value, "retry")
        self.assertEqual(RecoveryAction.SKIP.value, "skip")
        self.assertEqual(RecoveryAction.FALLBACK.value, "fallback")
        self.assertEqual(RecoveryAction.ABORT.value, "abort")
        self.assertEqual(RecoveryAction.RESTART.value, "restart")
    
    def test_checkpoint_creation(self):
        """Test Checkpoint dataclass creation."""
        checkpoint = Checkpoint(
            checkpoint_id="test_checkpoint",
            stage="test_stage",
            timestamp=time.time(),
            data={"key": "value"},
            checksum="test_checksum",
            file_path=Path("test.checkpoint")
        )
        
        self.assertEqual(checkpoint.checkpoint_id, "test_checkpoint")
        self.assertEqual(checkpoint.stage, "test_stage")
        self.assertEqual(checkpoint.data, {"key": "value"})
        self.assertEqual(checkpoint.checksum, "test_checksum")
    
    def test_error_context_creation(self):
        """Test ErrorContext dataclass creation."""
        context = ErrorContext(
            error_type=ErrorType.TRANSIENT,
            stage="test_stage",
            operation="test_operation",
            error_message="Test error",
            retry_count=1,
            max_retries=3,
            recovery_action=RecoveryAction.RETRY
        )
        
        self.assertEqual(context.error_type, ErrorType.TRANSIENT)
        self.assertEqual(context.stage, "test_stage")
        self.assertEqual(context.operation, "test_operation")
        self.assertEqual(context.error_message, "Test error")
        self.assertEqual(context.retry_count, 1)
        self.assertEqual(context.max_retries, 3)
        self.assertEqual(context.recovery_action, RecoveryAction.RETRY)
    
    def test_recovery_result_creation(self):
        """Test RecoveryResult dataclass creation."""
        result = RecoveryResult(
            success=True,
            action_taken=RecoveryAction.RETRY,
            message="Test recovery",
            retry_count=1
        )
        
        self.assertTrue(result.success)
        self.assertEqual(result.action_taken, RecoveryAction.RETRY)
        self.assertEqual(result.message, "Test recovery")
        self.assertEqual(result.retry_count, 1)
    
    def test_error_recovery_manager_creation(self):
        """Test ErrorRecoveryManager creation."""
        manager = ErrorRecoveryManager(self.tmp_dir / "checkpoints")
        
        self.assertEqual(manager.checkpoint_dir, self.tmp_dir / "checkpoints")
        self.assertTrue(manager.checkpoint_dir.exists())
        self.assertEqual(len(manager.active_checkpoints), 0)
        self.assertIn("default", manager.retry_configs)
    
    def test_create_checkpoint(self):
        """Test checkpoint creation."""
        manager = ErrorRecoveryManager(self.tmp_dir / "checkpoints")
        
        data = {"test": "data", "value": 123}
        checkpoint = manager.create_checkpoint("test_stage", data)
        
        self.assertEqual(checkpoint.stage, "test_stage")
        self.assertEqual(checkpoint.data, data)
        self.assertIsNotNone(checkpoint.checksum)
        self.assertTrue(checkpoint.file_path.exists())
        self.assertIn(checkpoint.checkpoint_id, manager.active_checkpoints)
    
    def test_restore_checkpoint(self):
        """Test checkpoint restoration."""
        manager = ErrorRecoveryManager(self.tmp_dir / "checkpoints")
        
        # Create a checkpoint
        data = {"test": "data"}
        checkpoint = manager.create_checkpoint("test_stage", data)
        checkpoint_id = checkpoint.checkpoint_id
        
        # Clear active checkpoints
        manager.active_checkpoints.clear()
        
        # Restore checkpoint
        restored = manager.restore_checkpoint(checkpoint_id)
        
        self.assertIsNotNone(restored)
        self.assertEqual(restored.stage, "test_stage")
        self.assertEqual(restored.data, data)
        self.assertIn(checkpoint_id, manager.active_checkpoints)
    
    def test_restore_nonexistent_checkpoint(self):
        """Test restoring non-existent checkpoint."""
        manager = ErrorRecoveryManager(self.tmp_dir / "checkpoints")
        
        restored = manager.restore_checkpoint("nonexistent")
        self.assertIsNone(restored)
    
    def test_cleanup_checkpoint(self):
        """Test checkpoint cleanup."""
        manager = ErrorRecoveryManager(self.tmp_dir / "checkpoints")
        
        # Create a checkpoint
        data = {"test": "data"}
        checkpoint = manager.create_checkpoint("test_stage", data)
        checkpoint_id = checkpoint.checkpoint_id
        
        # Clean up checkpoint
        result = manager.cleanup_checkpoint(checkpoint_id)
        
        self.assertTrue(result)
        self.assertNotIn(checkpoint_id, manager.active_checkpoints)
        self.assertFalse(checkpoint.file_path.exists())
    
    def test_classify_error(self):
        """Test error classification."""
        manager = ErrorRecoveryManager(self.tmp_dir / "checkpoints")
        
        # Test network error
        network_error = Exception("Network connection timeout")
        error_type = manager.classify_error(network_error, {})
        self.assertEqual(error_type, ErrorType.NETWORK)
        
        # Test resource error
        resource_error = Exception("Disk space insufficient")
        error_type = manager.classify_error(resource_error, {})
        self.assertEqual(error_type, ErrorType.RESOURCE)
        
        # Test permission error
        permission_error = Exception("Permission denied")
        error_type = manager.classify_error(permission_error, {})
        self.assertEqual(error_type, ErrorType.PERMISSION)
        
        # Test dependency error
        dependency_error = Exception("Module not found")
        error_type = manager.classify_error(dependency_error, {})
        self.assertEqual(error_type, ErrorType.DEPENDENCY)
        
        # Test corruption error
        corruption_error = Exception("Data corruption detected")
        error_type = manager.classify_error(corruption_error, {})
        self.assertEqual(error_type, ErrorType.CORRUPTION)
        
        # Test unknown error (defaults to transient)
        unknown_error = Exception("Some unknown error")
        error_type = manager.classify_error(unknown_error, {})
        self.assertEqual(error_type, ErrorType.TRANSIENT)
    
    def test_determine_recovery_action(self):
        """Test recovery action determination."""
        manager = ErrorRecoveryManager(self.tmp_dir / "checkpoints")
        
        # Test transient error with retries available
        context = ErrorContext(
            error_type=ErrorType.TRANSIENT,
            stage="test",
            operation="test",
            error_message="Test",
            retry_count=1,
            max_retries=3
        )
        action = manager.determine_recovery_action(context)
        self.assertEqual(action, RecoveryAction.RETRY)
        
        # Test permanent error
        context.error_type = ErrorType.PERMANENT
        action = manager.determine_recovery_action(context)
        self.assertEqual(action, RecoveryAction.ABORT)
        
        # Test corruption error
        context.error_type = ErrorType.CORRUPTION
        action = manager.determine_recovery_action(context)
        self.assertEqual(action, RecoveryAction.RESTART)
        
        # Test max retries exceeded
        context.error_type = ErrorType.TRANSIENT
        context.retry_count = 5
        context.max_retries = 3
        action = manager.determine_recovery_action(context)
        self.assertEqual(action, RecoveryAction.ABORT)
    
    def test_calculate_retry_delay(self):
        """Test retry delay calculation."""
        manager = ErrorRecoveryManager(self.tmp_dir / "checkpoints")
        
        # Test default delay
        context = ErrorContext(
            error_type=ErrorType.TRANSIENT,
            stage="test",
            operation="test",
            error_message="Test",
            retry_count=0
        )
        delay = manager.calculate_retry_delay(context)
        self.assertGreater(delay, 0)
        
        # Test exponential backoff
        context.retry_count = 2
        delay2 = manager.calculate_retry_delay(context)
        self.assertGreater(delay2, delay)
        
        # Test network error delay
        context.error_type = ErrorType.NETWORK
        context.retry_count = 0
        network_delay = manager.calculate_retry_delay(context)
        self.assertGreater(network_delay, delay)
    
    def test_handle_error(self):
        """Test error handling."""
        manager = ErrorRecoveryManager(self.tmp_dir / "checkpoints")
        
        # Test transient error
        error = Exception("Network timeout")
        result = manager.handle_error(error, "test_stage", "test_operation")
        
        self.assertTrue(result.success)
        self.assertEqual(result.action_taken, RecoveryAction.RETRY)
        self.assertGreater(result.retry_count, 0)
        
        # Test permanent error
        error = Exception("Permanent failure")
        with mock.patch.object(manager, 'classify_error', return_value=ErrorType.PERMANENT):
            result = manager.handle_error(error, "test_stage", "test_operation")
            
            self.assertFalse(result.success)
            self.assertEqual(result.action_taken, RecoveryAction.ABORT)
    
    def test_find_latest_checkpoint(self):
        """Test finding latest checkpoint."""
        manager = ErrorRecoveryManager(self.tmp_dir / "checkpoints")
        
        # Create multiple checkpoints
        data1 = {"test": "data1"}
        checkpoint1 = manager.create_checkpoint("test_stage", data1)
        time.sleep(0.1)  # Ensure different timestamps
        
        data2 = {"test": "data2"}
        checkpoint2 = manager.create_checkpoint("test_stage", data2)
        
        # Find latest checkpoint
        latest = manager._find_latest_checkpoint("test_stage")
        
        self.assertIsNotNone(latest)
        self.assertEqual(latest.checkpoint_id, checkpoint2.checkpoint_id)
    
    def test_cleanup_old_checkpoints(self):
        """Test cleanup of old checkpoints."""
        manager = ErrorRecoveryManager(self.tmp_dir / "checkpoints")
        
        # Create a checkpoint
        data = {"test": "data"}
        checkpoint = manager.create_checkpoint("test_stage", data)
        
        # Mock old timestamp
        checkpoint.timestamp = time.time() - 25 * 3600  # 25 hours ago
        
        # Clean up old checkpoints
        cleaned_count = manager.cleanup_old_checkpoints(max_age_hours=24.0)
        
        self.assertEqual(cleaned_count, 1)
        self.assertNotIn(checkpoint.checkpoint_id, manager.active_checkpoints)
    
    def test_with_error_recovery_decorator(self):
        """Test error recovery decorator."""
        manager = ErrorRecoveryManager(self.tmp_dir / "checkpoints")
        
        # Test successful operation
        @with_error_recovery("test_stage", "test_operation")
        def successful_operation(recovery_manager=None):
            return "success"
        
        result = successful_operation(recovery_manager=manager)
        self.assertEqual(result, "success")
        
        # Test operation that fails then succeeds
        call_count = 0
        
        @with_error_recovery("test_stage", "test_operation", max_retries=2)
        def flaky_operation(recovery_manager=None):
            nonlocal call_count
            call_count += 1
            if call_count < 2:
                raise Exception("Temporary failure")
            return "success"
        
        # Mock the error classification to return transient
        with mock.patch.object(manager, 'classify_error', return_value=ErrorType.TRANSIENT):
            result = flaky_operation(recovery_manager=manager)
            self.assertEqual(result, "success")
            self.assertEqual(call_count, 2)
    
    def test_with_error_recovery_failure(self):
        """Test error recovery decorator with permanent failure."""
        manager = ErrorRecoveryManager(self.tmp_dir / "checkpoints")
        
        @with_error_recovery("test_stage", "test_operation", max_retries=1)
        def failing_operation(recovery_manager=None):
            raise Exception("Permanent failure")
        
        with self.assertRaises(Exception):
            failing_operation(recovery_manager=manager)
    
    def test_create_recovery_manager(self):
        """Test recovery manager creation."""
        manager = create_recovery_manager()
        
        self.assertIsInstance(manager, ErrorRecoveryManager)
        self.assertEqual(manager.checkpoint_dir, Path("run_artifacts/checkpoints"))
        
        # Test with custom directory
        custom_dir = self.tmp_dir / "custom_checkpoints"
        manager = create_recovery_manager(custom_dir)
        
        self.assertEqual(manager.checkpoint_dir, custom_dir)
    
    def test_validate_checkpoint_integrity(self):
        """Test checkpoint integrity validation."""
        # Test valid checkpoint
        data = {"test": "data"}
        data_str = json.dumps(data, sort_keys=True)
        checksum = hashlib.md5(data_str.encode()).hexdigest()
        
        checkpoint = Checkpoint(
            checkpoint_id="test",
            stage="test",
            timestamp=time.time(),
            data=data,
            checksum=checksum,
            file_path=Path("test.checkpoint")
        )
        
        self.assertTrue(validate_checkpoint_integrity(checkpoint))
        
        # Test invalid checkpoint
        checkpoint.checksum = "invalid_checksum"
        self.assertFalse(validate_checkpoint_integrity(checkpoint))
    
    def test_get_recovery_statistics(self):
        """Test recovery statistics."""
        manager = ErrorRecoveryManager(self.tmp_dir / "checkpoints")
        
        # Create some checkpoints
        manager.create_checkpoint("stage1", {"data": "1"})
        manager.create_checkpoint("stage2", {"data": "2"})
        
        stats = get_recovery_statistics(manager)
        
        self.assertEqual(stats["active_checkpoints"], 2)
        self.assertEqual(stats["checkpoint_dir"], str(self.tmp_dir / "checkpoints"))
        self.assertIn("retry_configs", stats)
    
    def test_error_recovery_logging(self):
        """Test that error recovery operations are properly logged."""
        manager = ErrorRecoveryManager(self.tmp_dir / "checkpoints")
        
        # Create checkpoint
        manager.create_checkpoint("test_stage", {"test": "data"})
        
        # Handle error
        manager.handle_error(Exception("Test error"), "test_stage", "test_operation")
        
        # Check that logging occurred
        logs = read_logs()
        checkpoint_logs = [log for log in logs if log.get("event") == "checkpoint_created"]
        error_logs = [log for log in logs if log.get("event") == "error_handled"]
        
        self.assertTrue(len(checkpoint_logs) > 0)
        self.assertTrue(len(error_logs) > 0)
    
    def test_checkpoint_data_persistence(self):
        """Test that checkpoint data persists across manager instances."""
        # Create first manager and checkpoint
        manager1 = ErrorRecoveryManager(self.tmp_dir / "checkpoints")
        data = {"test": "data", "value": 123}
        checkpoint = manager1.create_checkpoint("test_stage", data)
        checkpoint_id = checkpoint.checkpoint_id
        
        # Create second manager and restore checkpoint
        manager2 = ErrorRecoveryManager(self.tmp_dir / "checkpoints")
        restored = manager2.restore_checkpoint(checkpoint_id)
        
        self.assertIsNotNone(restored)
        self.assertEqual(restored.data, data)
        self.assertEqual(restored.stage, "test_stage")
    
    def test_retry_configuration(self):
        """Test retry configuration for different error types."""
        manager = ErrorRecoveryManager(self.tmp_dir / "checkpoints")
        
        # Test default config
        self.assertIn("default", manager.retry_configs)
        self.assertIn("max_retries", manager.retry_configs["default"])
        
        # Test network config
        self.assertIn("network", manager.retry_configs)
        self.assertGreater(manager.retry_configs["network"]["max_retries"], 0)
        
        # Test resource config
        self.assertIn("resource", manager.retry_configs)
        self.assertGreater(manager.retry_configs["resource"]["max_retries"], 0)
    
    def test_checkpoint_checksum_calculation(self):
        """Test checkpoint checksum calculation."""
        manager = ErrorRecoveryManager(self.tmp_dir / "checkpoints")
        
        data = {"test": "data", "nested": {"value": 123}}
        checkpoint = manager.create_checkpoint("test_stage", data)
        
        # Verify checksum is calculated correctly
        data_str = json.dumps(data, sort_keys=True)
        expected_checksum = hashlib.md5(data_str.encode()).hexdigest()
        
        self.assertEqual(checkpoint.checksum, expected_checksum)
    
    def test_error_recovery_with_checkpoint_restore(self):
        """Test error recovery with checkpoint restoration."""
        manager = ErrorRecoveryManager(self.tmp_dir / "checkpoints")
        
        # Create checkpoint
        checkpoint_data = {"stage": "test", "progress": 50}
        checkpoint = manager.create_checkpoint("test_stage", checkpoint_data)
        
        # Simulate error and restart
        error = Exception("Corruption detected")
        with mock.patch.object(manager, 'classify_error', return_value=ErrorType.CORRUPTION):
            result = manager.handle_error(error, "test_stage", "test_operation")
            
            self.assertTrue(result.success)
            self.assertEqual(result.action_taken, RecoveryAction.RESTART)
            self.assertIsNotNone(result.checkpoint_restored)
            self.assertEqual(result.checkpoint_restored.data, checkpoint_data)
