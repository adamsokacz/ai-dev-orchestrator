"""Project setup package for program initialization workflow."""

from .actions import perform_program_setup
from .cli import main as cli_main
from .comparison_engine import compare_models, validate_ply_file, ComparisonMetrics, ComparisonResult
from .dependency_scanner import generate_report, run_dependency_scan, write_report
from .docs_training import generate_documentation, run_training_workflow, validate_documentation, TrainingStep, TrainingWorkflow, DocumentationResult
from .error_recovery import ErrorRecoveryManager, create_recovery_manager, with_error_recovery, ErrorType, RecoveryAction, Checkpoint, ErrorContext, RecoveryResult
from .gpu_detection import detect_gpu_capabilities, get_gpu_summary, validate_gpu_requirements, get_recommended_settings, GPUInfo, GPUDetectionResult
from .installer import InstallResult, InstallationError, install_toolchain
from .install_detector import detect_existing_install
from .ply_generation import PLYGenerator, generate_ply_from_colmap, validate_ply_file, PLYFormat, MeshQuality, PLYHeader, PLYVertex, PLYFace, PLYGenerationResult
from .pyqt_bridge import PyQtActionBridge
from .windows_installer import WindowsInstaller, create_windows_installer, install_toolchain_windows, check_windows_toolchain_status, InstallerType, InstallStatus, ToolInfo, WindowsInstallerConfig

__all__ = [
    "perform_program_setup",
    "cli_main",
    "detect_existing_install",
    "PyQtActionBridge",
    "generate_report",
    "run_dependency_scan",
    "write_report",
    "install_toolchain",
    "InstallationError",
    "InstallResult",
    "compare_models",
    "validate_ply_file",
    "ComparisonMetrics",
    "ComparisonResult",
    "generate_documentation",
    "run_training_workflow",
    "validate_documentation",
    "TrainingStep",
    "TrainingWorkflow",
    "DocumentationResult",
    "ErrorRecoveryManager",
    "create_recovery_manager",
    "with_error_recovery",
    "ErrorType",
    "RecoveryAction",
    "Checkpoint",
    "ErrorContext",
    "RecoveryResult",
    "detect_gpu_capabilities",
    "get_gpu_summary",
    "validate_gpu_requirements",
    "get_recommended_settings",
    "GPUInfo",
    "GPUDetectionResult",
    "PLYGenerator",
    "generate_ply_from_colmap",
    "validate_ply_file",
    "PLYFormat",
    "MeshQuality",
    "PLYHeader",
    "PLYVertex",
    "PLYFace",
    "PLYGenerationResult",
    "WindowsInstaller",
    "create_windows_installer",
    "install_toolchain_windows",
    "check_windows_toolchain_status",
    "InstallerType",
    "InstallStatus",
    "ToolInfo",
    "WindowsInstallerConfig",
]
