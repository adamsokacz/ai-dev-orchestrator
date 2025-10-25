"""Error handling and recovery system for the video-to-PLY processing pipeline."""

from __future__ import annotations

import json
import shutil
import time
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Any, Callable, Union
import hashlib
import pickle

from .logging_util import log_event


class ErrorType(Enum):
    """Types of errors that can occur."""
    TRANSIENT = "transient"  # Temporary, can be retried
    PERMANENT = "permanent"  # Cannot be recovered from
    RESOURCE = "resource"    # Resource-related (disk space, memory)
    NETWORK = "network"      # Network-related
    DEPENDENCY = "dependency"  # Missing dependencies
    PERMISSION = "permission"   # Permission issues
    CORRUPTION = "corruption"  # Data corruption


class RecoveryAction(Enum):
    """Recovery actions to take."""
    RETRY = "retry"
    SKIP = "skip"
    FALLBACK = "fallback"
    ABORT = "abort"
    RESTART = "restart"


@dataclass
class Checkpoint:
    """A checkpoint for recovery purposes."""
    checkpoint_id: str
    stage: str
    timestamp: float
    data: Dict[str, Any]
    checksum: str
    file_path: Path


@dataclass
class ErrorContext:
    """Context information about an error."""
    error_type: ErrorType
    stage: str
    operation: str
    error_message: str
    retry_count: int = 0
    max_retries: int = 3
    recovery_action: RecoveryAction = RecoveryAction.RETRY
    context_data: Dict[str, Any] = field(default_factory=dict)


@dataclass
class RecoveryResult:
    """Result of a recovery operation."""
    success: bool
    action_taken: RecoveryAction
    message: str
    checkpoint_restored: Optional[Checkpoint] = None
    retry_count: int = 0


class ErrorRecoveryManager:
    """Manages error recovery and resilience for the pipeline."""
    
    def __init__(self, checkpoint_dir: Path):
        self.checkpoint_dir = checkpoint_dir
        self.checkpoint_dir.mkdir(parents=True, exist_ok=True)
        self.active_checkpoints: Dict[str, Checkpoint] = {}
        self.retry_configs: Dict[str, Dict[str, Any]] = {
            "default": {
                "max_retries": 3,
                "base_delay": 1.0,
                "max_delay": 60.0,
                "backoff_factor": 2.0
            },
            "network": {
                "max_retries": 5,
                "base_delay": 2.0,
                "max_delay": 120.0,
                "backoff_factor": 2.0
            },
            "resource": {
                "max_retries": 2,
                "base_delay": 5.0,
                "max_delay": 30.0,
                "backoff_factor": 1.5
            }
        }
    
    def create_checkpoint(
        self,
        stage: str,
        data: Dict[str, Any],
        checkpoint_id: Optional[str] = None
    ) -> Checkpoint:
        """Create a checkpoint for the current stage."""
        if checkpoint_id is None:
            checkpoint_id = f"{stage}_{int(time.time())}"
        
        # Calculate checksum of data
        data_str = json.dumps(data, sort_keys=True)
        checksum = hashlib.md5(data_str.encode()).hexdigest()
        
        checkpoint = Checkpoint(
            checkpoint_id=checkpoint_id,
            stage=stage,
            timestamp=time.time(),
            data=data,
            checksum=checksum,
            file_path=self.checkpoint_dir / f"{checkpoint_id}.checkpoint"
        )
        
        # Save checkpoint to disk
        self._save_checkpoint(checkpoint)
        self.active_checkpoints[checkpoint_id] = checkpoint
        
        log_event("checkpoint_created", {
            "checkpoint_id": checkpoint_id,
            "stage": stage,
            "data_size": len(data_str)
        })
        
        return checkpoint
    
    def restore_checkpoint(self, checkpoint_id: str) -> Optional[Checkpoint]:
        """Restore a checkpoint by ID."""
        if checkpoint_id in self.active_checkpoints:
            return self.active_checkpoints[checkpoint_id]
        
        checkpoint_file = self.checkpoint_dir / f"{checkpoint_id}.checkpoint"
        if not checkpoint_file.exists():
            return None
        
        try:
            with checkpoint_file.open('rb') as f:
                checkpoint = pickle.load(f)
            
            # Verify checksum
            data_str = json.dumps(checkpoint.data, sort_keys=True)
            expected_checksum = hashlib.md5(data_str.encode()).hexdigest()
            
            if checkpoint.checksum != expected_checksum:
                log_event("checkpoint_corrupted", {
                    "checkpoint_id": checkpoint_id,
                    "expected_checksum": expected_checksum,
                    "actual_checksum": checkpoint.checksum
                })
                return None
            
            self.active_checkpoints[checkpoint_id] = checkpoint
            
            log_event("checkpoint_restored", {
                "checkpoint_id": checkpoint_id,
                "stage": checkpoint.stage
            })
            
            return checkpoint
            
        except Exception as e:
            log_event("checkpoint_restore_failed", {
                "checkpoint_id": checkpoint_id,
                "error": str(e)
            })
            return None
    
    def cleanup_checkpoint(self, checkpoint_id: str) -> bool:
        """Clean up a checkpoint."""
        try:
            if checkpoint_id in self.active_checkpoints:
                del self.active_checkpoints[checkpoint_id]
            
            checkpoint_file = self.checkpoint_dir / f"{checkpoint_id}.checkpoint"
            if checkpoint_file.exists():
                checkpoint_file.unlink()
            
            log_event("checkpoint_cleaned", {
                "checkpoint_id": checkpoint_id
            })
            
            return True
            
        except Exception as e:
            log_event("checkpoint_cleanup_failed", {
                "checkpoint_id": checkpoint_id,
                "error": str(e)
            })
            return False
    
    def _save_checkpoint(self, checkpoint: Checkpoint) -> None:
        """Save checkpoint to disk."""
        try:
            with checkpoint.file_path.open('wb') as f:
                pickle.dump(checkpoint, f)
        except Exception as e:
            log_event("checkpoint_save_failed", {
                "checkpoint_id": checkpoint.checkpoint_id,
                "error": str(e)
            })
            raise
    
    def classify_error(self, error: Exception, context: Dict[str, Any]) -> ErrorType:
        """Classify an error to determine recovery strategy."""
        error_str = str(error).lower()
        
        # Network-related errors
        if any(keyword in error_str for keyword in ['network', 'connection', 'timeout', 'unreachable']):
            return ErrorType.NETWORK
        
        # Resource-related errors
        if any(keyword in error_str for keyword in ['disk', 'space', 'memory', 'resource']):
            return ErrorType.RESOURCE
        
        # Permission errors
        if any(keyword in error_str for keyword in ['permission', 'access', 'denied', 'forbidden']):
            return ErrorType.PERMISSION
        
        # Dependency errors
        if any(keyword in error_str for keyword in ['import', 'module', 'not found', 'missing']):
            return ErrorType.DEPENDENCY
        
        # Corruption errors
        if any(keyword in error_str for keyword in ['corrupt', 'invalid', 'malformed', 'checksum']):
            return ErrorType.CORRUPTION
        
        # Default to transient for unknown errors
        return ErrorType.TRANSIENT
    
    def determine_recovery_action(self, error_context: ErrorContext) -> RecoveryAction:
        """Determine the appropriate recovery action."""
        if error_context.retry_count >= error_context.max_retries:
            return RecoveryAction.ABORT
        
        if error_context.error_type == ErrorType.PERMANENT:
            return RecoveryAction.ABORT
        
        if error_context.error_type == ErrorType.CORRUPTION:
            return RecoveryAction.RESTART
        
        if error_context.error_type == ErrorType.DEPENDENCY:
            return RecoveryAction.ABORT
        
        if error_context.error_type == ErrorType.PERMISSION:
            return RecoveryAction.ABORT
        
        return RecoveryAction.RETRY
    
    def calculate_retry_delay(self, error_context: ErrorContext) -> float:
        """Calculate the delay before retrying."""
        config = self.retry_configs.get(error_context.error_type.value, self.retry_configs["default"])
        
        base_delay = config["base_delay"]
        max_delay = config["max_delay"]
        backoff_factor = config["backoff_factor"]
        
        delay = base_delay * (backoff_factor ** error_context.retry_count)
        return min(delay, max_delay)
    
    def handle_error(
        self,
        error: Exception,
        stage: str,
        operation: str,
        context_data: Optional[Dict[str, Any]] = None
    ) -> RecoveryResult:
        """Handle an error and determine recovery action."""
        error_context = ErrorContext(
            error_type=self.classify_error(error, context_data or {}),
            stage=stage,
            operation=operation,
            error_message=str(error),
            context_data=context_data or {}
        )
        
        recovery_action = self.determine_recovery_action(error_context)
        
        log_event("error_handled", {
            "error_type": error_context.error_type.value,
            "stage": stage,
            "operation": operation,
            "recovery_action": recovery_action.value,
            "retry_count": error_context.retry_count
        })
        
        if recovery_action == RecoveryAction.RETRY:
            delay = self.calculate_retry_delay(error_context)
            time.sleep(delay)
            
            return RecoveryResult(
                success=True,
                action_taken=RecoveryAction.RETRY,
                message=f"Retrying after {delay:.1f}s delay",
                retry_count=error_context.retry_count + 1
            )
        
        elif recovery_action == RecoveryAction.RESTART:
            # Find the most recent checkpoint for this stage
            latest_checkpoint = self._find_latest_checkpoint(stage)
            
            if latest_checkpoint:
                return RecoveryResult(
                    success=True,
                    action_taken=RecoveryAction.RESTART,
                    message="Restarting from checkpoint",
                    checkpoint_restored=latest_checkpoint
                )
            else:
                return RecoveryResult(
                    success=False,
                    action_taken=RecoveryAction.ABORT,
                    message="No checkpoint available for restart"
                )
        
        else:
            return RecoveryResult(
                success=False,
                action_taken=recovery_action,
                message=f"Cannot recover from {error_context.error_type.value} error"
            )
    
    def _find_latest_checkpoint(self, stage: str) -> Optional[Checkpoint]:
        """Find the most recent checkpoint for a stage."""
        stage_checkpoints = [
            cp for cp in self.active_checkpoints.values()
            if cp.stage == stage
        ]
        
        if not stage_checkpoints:
            return None
        
        return max(stage_checkpoints, key=lambda cp: cp.timestamp)
    
    def cleanup_old_checkpoints(self, max_age_hours: float = 24.0) -> int:
        """Clean up old checkpoints."""
        current_time = time.time()
        max_age_seconds = max_age_hours * 3600
        cleaned_count = 0
        
        for checkpoint_id, checkpoint in list(self.active_checkpoints.items()):
            if current_time - checkpoint.timestamp > max_age_seconds:
                if self.cleanup_checkpoint(checkpoint_id):
                    cleaned_count += 1
        
        log_event("old_checkpoints_cleaned", {
            "cleaned_count": cleaned_count,
            "max_age_hours": max_age_hours
        })
        
        return cleaned_count


def with_error_recovery(
    stage: str,
    operation: str,
    max_retries: int = 3,
    checkpoint_data: Optional[Dict[str, Any]] = None
):
    """Decorator for adding error recovery to functions."""
    def decorator(func: Callable) -> Callable:
        def wrapper(*args, **kwargs):
            # Get error recovery manager from kwargs or create default
            recovery_manager = kwargs.get('recovery_manager')
            if recovery_manager is None:
                checkpoint_dir = Path("run_artifacts/checkpoints")
                recovery_manager = ErrorRecoveryManager(checkpoint_dir)
            
            retry_count = 0
            
            while retry_count <= max_retries:
                try:
                    # Create checkpoint before operation
                    if checkpoint_data:
                        checkpoint = recovery_manager.create_checkpoint(
                            stage,
                            checkpoint_data,
                            f"{stage}_{operation}_{retry_count}"
                        )
                    
                    # Execute the function
                    result = func(*args, **kwargs)
                    
                    # Clean up checkpoint on success
                    if checkpoint_data and retry_count > 0:
                        recovery_manager.cleanup_checkpoint(f"{stage}_{operation}_{retry_count}")
                    
                    return result
                    
                except Exception as e:
                    retry_count += 1
                    
                    # Handle the error
                    recovery_result = recovery_manager.handle_error(
                        e, stage, operation, checkpoint_data
                    )
                    
                    if not recovery_result.success:
                        log_event("operation_failed", {
                            "stage": stage,
                            "operation": operation,
                            "error": str(e),
                            "retry_count": retry_count,
                            "recovery_action": recovery_result.action_taken.value
                        })
                        raise e
                    
                    if recovery_result.action_taken == RecoveryAction.RESTART:
                        # Restore from checkpoint
                        if recovery_result.checkpoint_restored:
                            # Update kwargs with restored data
                            kwargs.update(recovery_result.checkpoint_restored.data)
                    
                    log_event("operation_retry", {
                        "stage": stage,
                        "operation": operation,
                        "retry_count": retry_count,
                        "recovery_action": recovery_result.action_taken.value
                    })
                    
                    # If this was the last retry, raise the exception
                    if retry_count > max_retries:
                        raise e
            
            # If we get here, all retries failed
            raise Exception(f"Operation failed after {max_retries} retries")
        
        return wrapper
    return decorator


def create_recovery_manager(checkpoint_dir: Optional[Path] = None) -> ErrorRecoveryManager:
    """Create a new error recovery manager."""
    if checkpoint_dir is None:
        checkpoint_dir = Path("run_artifacts/checkpoints")
    
    return ErrorRecoveryManager(checkpoint_dir)


def validate_checkpoint_integrity(checkpoint: Checkpoint) -> bool:
    """Validate checkpoint integrity."""
    try:
        data_str = json.dumps(checkpoint.data, sort_keys=True)
        expected_checksum = hashlib.md5(data_str.encode()).hexdigest()
        return checkpoint.checksum == expected_checksum
    except Exception:
        return False


def get_recovery_statistics(recovery_manager: ErrorRecoveryManager) -> Dict[str, Any]:
    """Get recovery statistics."""
    return {
        "active_checkpoints": len(recovery_manager.active_checkpoints),
        "checkpoint_dir": str(recovery_manager.checkpoint_dir),
        "retry_configs": recovery_manager.retry_configs
    }
