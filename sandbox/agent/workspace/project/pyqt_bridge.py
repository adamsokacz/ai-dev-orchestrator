"""Thin integration layer between program setup actions and PyQt."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

from .actions import perform_program_setup, summarize_status
from .dependency_scanner import run_dependency_scan
from .video_ingest import ingest_video, validate_video_file
from .sharp_frames import process_sharp_frames, validate_frame_map
from .colmap import run_colmap_reconstruction, validate_colmap_installation
from .ply_generation import generate_ply_from_colmap, validate_ply_file
from .parameter_sweeps import run_parameter_sweep, validate_parameter_ranges
from .logging_metrics import get_logger, get_log_metrics, export_log_metrics, cleanup_old_logs, LogLevel
from .installer import InstallationError, install_toolchain
from .performance import get_global_monitor, get_performance_recommendations, optimize_system_performance

try:  # pragma: no cover - optional dependency
    from PyQt5.QtCore import QObject, pyqtSignal
except Exception:  # pragma: no cover - fallback when PyQt not available
    class QObject:  # type: ignore[misc]
        pass

    def pyqtSignal(*_args, **_kwargs):  # type: ignore[misc]
        return None


Callback = Callable[[str], None]


@dataclass
class PyQtActionBridge(QObject):
    """Encapsulate PyQt connections without requiring PyQt in tests."""

    on_status: Optional[Callback] = field(default=None)
    on_error: Optional[Callback] = field(default=None)

    def trigger_setup(self, target: Path, *, force: bool = False) -> None:
        try:
            result = perform_program_setup(target, force=force)
            if self.on_status:
                self.on_status(result.message)
        except Exception as exc:  # pragma: no cover - defensive
            if self.on_error:
                self.on_error(str(exc))
            else:
                raise

    def trigger_status(self, target: Path) -> None:
        status = summarize_status(target)
        message = f"{status['status']}: {status['message']}"
        if self.on_status:
            self.on_status(message)

    def trigger_dependency_scan(self, output: Path | None = None) -> None:
        try:
            report = run_dependency_scan(output_path=output)
            if self.on_status:
                self.on_status("Dependency report generated.")
                if output:
                    self.on_status(f"Report path: {output}")
        except Exception as exc:  # pragma: no cover - defensive
            if self.on_error:
                self.on_error(str(exc))
            else:
                raise

    def trigger_video_ingest(self, video_path: Path, output_dir: Path, interval: float = 1.0) -> None:
        try:
            # Validate video file first
            is_valid, message = validate_video_file(video_path)
            if not is_valid:
                if self.on_error:
                    self.on_error(f"Video validation failed: {message}")
                return
            
            if self.on_status:
                self.on_status(f"Starting video ingest: {video_path.name}")
            
            result = ingest_video(video_path, output_dir, interval)
            
            if result.success:
                if self.on_status:
                    self.on_status(f"Video ingest completed: {result.frames_extracted} frames extracted")
            else:
                if self.on_error:
                    self.on_error(f"Video ingest failed: {result.message}")
        except Exception as exc:  # pragma: no cover - defensive
            if self.on_error:
                self.on_error(str(exc))
            else:
                raise

    def trigger_sharp_frames(self, frame_map_path: Path, output_dir: Path, threshold: float = 0.01, max_frames: Optional[int] = None) -> None:
        try:
            # Validate frame map file first
            is_valid, message = validate_frame_map(frame_map_path)
            if not is_valid:
                if self.on_error:
                    self.on_error(f"Frame map validation failed: {message}")
                return
            
            if self.on_status:
                self.on_status(f"Starting sharp frames processing: {frame_map_path.name}")
            
            result = process_sharp_frames(frame_map_path, output_dir, threshold, max_frames)
            
            if result.success:
                if self.on_status:
                    self.on_status(f"Sharp frames completed: {result.output_frames} keyframes selected, {result.duplicates_removed} duplicates removed")
            else:
                if self.on_error:
                    self.on_error(f"Sharp frames processing failed: {result.message}")
        except Exception as exc:  # pragma: no cover - defensive
            if self.on_error:
                self.on_error(str(exc))
            else:
                raise

    def trigger_colmap_reconstruction(self, image_path: Path, output_dir: Path, quality: str = "medium") -> None:
        try:
            # Validate COLMAP installation first
            is_valid, message = validate_colmap_installation()
            if not is_valid:
                if self.on_error:
                    self.on_error(f"COLMAP validation failed: {message}")
                return
            
            if self.on_status:
                self.on_status(f"Starting COLMAP reconstruction: {image_path.name} (quality: {quality})")
            
            result = run_colmap_reconstruction(image_path, output_dir, quality)
            
            if result.success:
                if self.on_status:
                    self.on_status(f"COLMAP reconstruction completed: {result.input_images} images processed in {result.processing_time:.1f}s")
            else:
                if self.on_error:
                    self.on_error(f"COLMAP reconstruction failed: {result.message}")
        except Exception as exc:  # pragma: no cover - defensive
            if self.on_error:
                self.on_error(str(exc))
            else:
                raise

    def trigger_ply_generation(self, model_path: Path, output_ply_path: Path, max_size_mb: float = 100.0) -> None:
        try:
            # Validate COLMAP model first
            is_valid, message = validate_colmap_model(model_path)
            if not is_valid:
                if self.on_error:
                    self.on_error(f"COLMAP model validation failed: {message}")
                return
            
            if self.on_status:
                self.on_status(f"Starting PLY generation: {model_path.name} -> {output_ply_path.name}")
            
            result = generate_ply_from_colmap(model_path, output_ply_path, max_size_mb)
            
            if result.success:
                if self.on_status:
                    self.on_status(f"PLY generation completed: {result.vertex_count} vertices, {result.file_size_bytes / (1024 * 1024):.2f}MB")
            else:
                if self.on_error:
                    self.on_error(f"PLY generation failed: {result.message}")
        except Exception as exc:  # pragma: no cover - defensive
            if self.on_error:
                self.on_error(str(exc))
            else:
                raise

    def trigger_parameter_sweep(
        self,
        input_video: Path,
        output_directory: Path,
        video_intervals: list[float],
        sharp_thresholds: list[float],
        colmap_qualities: list[str],
        ply_max_sizes: list[float],
        sweep_id: Optional[str] = None,
        resume_from: Optional[int] = None,
    ) -> None:
        try:
            # Validate parameter ranges first
            is_valid, message = validate_parameter_ranges(
                video_intervals, sharp_thresholds, colmap_qualities, ply_max_sizes
            )
            if not is_valid:
                if self.on_error:
                    self.on_error(f"Parameter validation failed: {message}")
                return
            
            if self.on_status:
                total_runs = len(video_intervals) * len(sharp_thresholds) * len(colmap_qualities) * len(ply_max_sizes)
                self.on_status(f"Starting parameter sweep: {total_runs} runs with {input_video.name}")
            
            result = run_parameter_sweep(
                input_video,
                output_directory,
                video_intervals,
                sharp_thresholds,
                colmap_qualities,
                ply_max_sizes,
                sweep_id,
                resume_from
            )
            
            if result.success:
                if self.on_status:
                    self.on_status(f"Parameter sweep completed: {result.successful_runs}/{result.total_runs} runs successful")
            else:
                if self.on_error:
                    self.on_error(f"Parameter sweep failed: {result.message}")
        except Exception as exc:  # pragma: no cover - defensive
            if self.on_error:
                self.on_error(str(exc))
            else:
                raise

    def trigger_install(
        self,
        package: Path,
        *,
        preferred: Path | None = None,
        fallback: Path | None = None,
        force: bool = False,
    ) -> None:
        try:
            result = install_toolchain(
                package,
                preferred_path=preferred,
                fallback_path=fallback,
                force=force,
            )
            if self.on_status:
                self.on_status(f"Installed to {result.target}")
        except InstallationError as exc:
            if self.on_error:
                self.on_error(str(exc))
            else:
                raise

    def trigger_log_metrics_export(self, output_path: Path) -> None:
        """Export logging metrics to file."""
        try:
            export_log_metrics(output_path)
            if self.on_status:
                self.on_status(f"Log metrics exported to {output_path.name}")
        except Exception as exc:  # pragma: no cover - defensive
            if self.on_error:
                self.on_error(str(exc))
            else:
                raise

    def trigger_log_cleanup(self, max_age_days: int) -> None:
        """Clean up old log files."""
        try:
            removed_count = cleanup_old_logs(max_age_days)
            if self.on_status:
                self.on_status(f"Cleaned up {removed_count} old log files")
        except Exception as exc:  # pragma: no cover - defensive
            if self.on_error:
                self.on_error(str(exc))
            else:
                raise

    def get_log_metrics(self) -> Dict[str, Any]:
        """Get current logging metrics."""
        try:
            metrics = get_log_metrics()
            return {
                "total_entries": metrics.total_entries,
                "entries_by_level": metrics.entries_by_level,
                "entries_by_event": metrics.entries_by_event,
                "error_count": metrics.error_count,
                "warning_count": metrics.warning_count,
                "last_entry_time": metrics.last_entry_time,
                "first_entry_time": metrics.first_entry_time,
                "log_file_size_bytes": metrics.log_file_size_bytes,
                "rotation_count": metrics.rotation_count
            }
        except Exception as exc:  # pragma: no cover - defensive
            if self.on_error:
                self.on_error(str(exc))
            return {}

    def get_log_entries(
        self,
        level: Optional[str] = None,
        event: Optional[str] = None,
        limit: Optional[int] = None
    ) -> List[Dict[str, Any]]:
        """Get filtered log entries."""
        try:
            logger = get_logger()
            log_level = LogLevel(level) if level else None
            return logger.get_log_entries(
                level=log_level,
                event=event,
                limit=limit
            )
        except Exception as exc:  # pragma: no cover - defensive
            if self.on_error:
                self.on_error(str(exc))
            return []
    
    def get_performance_metrics(self) -> Dict[str, Any]:
        """Get current performance metrics."""
        try:
            monitor = get_global_monitor()
            resources = monitor.get_system_resources()
            return {
                "system_resources": {
                    "total_memory_mb": resources.total_memory_mb,
                    "available_memory_mb": resources.available_memory_mb,
                    "memory_percent": resources.memory_percent,
                    "cpu_count": resources.cpu_count,
                    "cpu_percent": resources.cpu_percent,
                    "disk_usage_percent": resources.disk_usage_percent
                },
                "total_metrics": len(monitor.metrics)
            }
        except Exception as exc:  # pragma: no cover - defensive
            if self.on_error:
                self.on_error(str(exc))
            return {}
    
    def get_performance_profile(self, operation: str) -> Dict[str, Any]:
        """Get performance profile for specific operation."""
        try:
            monitor = get_global_monitor()
            profile = monitor.get_performance_profile(operation)
            return {
                "operation": profile.operation,
                "total_duration": profile.total_duration,
                "memory_peak_mb": profile.memory_peak_mb,
                "memory_average_mb": profile.memory_average_mb,
                "cpu_average_percent": profile.cpu_average_percent,
                "success_rate": profile.success_rate,
                "recommendations": profile.recommendations
            }
        except Exception as exc:  # pragma: no cover - defensive
            if self.on_error:
                self.on_error(str(exc))
            return {}
    
    def optimize_performance(self) -> Dict[str, Any]:
        """Run performance optimization."""
        try:
            optimizations = optimize_system_performance()
            monitor = get_global_monitor()
            memory_opt = monitor.optimize_memory_usage()
            
            if self.on_status:
                self.on_status("Performance optimization completed")
            
            return {
                "optimizations": optimizations,
                "memory_optimization": memory_opt
            }
        except Exception as exc:  # pragma: no cover - defensive
            if self.on_error:
                self.on_error(str(exc))
            return {}
    
    def get_performance_recommendations(self) -> List[str]:
        """Get performance optimization recommendations."""
        try:
            recommendations = get_performance_recommendations()
            return recommendations
        except Exception as exc:  # pragma: no cover - defensive
            if self.on_error:
                self.on_error(str(exc))
            return []
    
    def export_performance_metrics(self, output_path: Path) -> None:
        """Export performance metrics to file."""
        try:
            import json
            monitor = get_global_monitor()
            resources = monitor.get_system_resources()
            metrics_data = {
                "system_resources": {
                    "total_memory_mb": resources.total_memory_mb,
                    "available_memory_mb": resources.available_memory_mb,
                    "memory_percent": resources.memory_percent,
                    "cpu_count": resources.cpu_count,
                    "cpu_percent": resources.cpu_percent,
                    "disk_usage_percent": resources.disk_usage_percent
                },
                "metrics": [
                    {
                        "operation": m.operation,
                        "duration": m.duration,
                        "memory_usage_mb": m.memory_usage_mb,
                        "peak_memory_mb": m.peak_memory_mb,
                        "cpu_percent": m.cpu_percent,
                        "success": m.success,
                        "error_message": m.error_message
                    }
                    for m in monitor.metrics
                ]
            }
            output_path.write_text(json.dumps(metrics_data, indent=2))
            if self.on_status:
                self.on_status(f"Performance metrics exported to {output_path.name}")
        except Exception as exc:  # pragma: no cover - defensive
            if self.on_error:
                self.on_error(str(exc))

    def trigger_model_comparison(
        self,
        model_a_path: Path,
        model_b_path: Path,
        output_dir: Path,
        params_a: Optional[Dict[str, Any]] = None,
        params_b: Optional[Dict[str, Any]] = None
    ) -> None:
        try:
            # Validate PLY files first
            from .comparison_engine import validate_ply_file
            
            is_valid_a, message_a = validate_ply_file(model_a_path)
            if not is_valid_a:
                if self.on_error:
                    self.on_error(f"Model A validation failed: {message_a}")
                return
            
            is_valid_b, message_b = validate_ply_file(model_b_path)
            if not is_valid_b:
                if self.on_error:
                    self.on_error(f"Model B validation failed: {message_b}")
                return
            
            if self.on_status:
                self.on_status(f"Starting model comparison: {model_a_path.name} vs {model_b_path.name}")
            
            from .comparison_engine import compare_models
            result = compare_models(model_a_path, model_b_path, params_a, params_b, output_dir)
            
            if result.success:
                if self.on_status:
                    self.on_status(f"Comparison completed: PSNR={result.metrics.psnr:.2f}dB, SSIM={result.metrics.ssim:.3f}")
                    self.on_status(f"HTML report: {result.html_report_path}")
            else:
                if self.on_error:
                    self.on_error(f"Model comparison failed: {result.message}")
        except Exception as exc:  # pragma: no cover - defensive
            if self.on_error:
                self.on_error(str(exc))
            else:
                raise


    def trigger_documentation_generation(
        self,
        output_dir: Path,
        include_screenshots: bool = True
    ) -> None:
        try:
            if self.on_status:
                self.on_status(f"Starting documentation generation: {output_dir.name}")
            
            from .docs_training import generate_documentation
            result = generate_documentation(output_dir, include_screenshots)
            
            if result.success:
                if self.on_status:
                    self.on_status(f"Documentation generated: {len(result.generated_files)} files created")
                    self.on_status(f"Screenshots taken: {result.screenshots_taken}")
            else:
                if self.on_error:
                    self.on_error(f"Documentation generation failed: {result.message}")
        except Exception as exc:  # pragma: no cover - defensive
            if self.on_error:
                self.on_error(str(exc))
            else:
                raise

    def trigger_training_workflow(
        self,
        output_dir: Path,
        workflow_id: str = "video_to_ply_training"
    ) -> None:
        try:
            if self.on_status:
                self.on_status(f"Starting training workflow: {workflow_id}")
            
            from .docs_training import run_training_workflow
            result = run_training_workflow(output_dir, workflow_id)
            
            if result.success:
                if self.on_status:
                    self.on_status(f"Training completed: {result.steps_completed} steps successful")
                    self.on_status(f"Files generated: {len(result.generated_files)}")
            else:
                if self.on_error:
                    self.on_error(f"Training workflow failed: {result.message}")
        except Exception as exc:  # pragma: no cover - defensive
            if self.on_error:
                self.on_error(str(exc))
            else:
                raise


    def trigger_error_recovery_status(self) -> None:
        try:
            if self.on_status:
                self.on_status("Getting error recovery status...")
            
            from .error_recovery import create_recovery_manager, get_recovery_statistics
            recovery_manager = create_recovery_manager()
            stats = get_recovery_statistics(recovery_manager)
            
            if self.on_status:
                active_count = stats["active_checkpoints"]
                checkpoint_dir = stats["checkpoint_dir"]
                self.on_status(f"Active checkpoints: {active_count}")
                self.on_status(f"Checkpoint directory: {checkpoint_dir}")
        except Exception as exc:  # pragma: no cover - defensive
            if self.on_error:
                self.on_error(str(exc))
            else:
                raise

    def trigger_checkpoint_cleanup(self, max_age_hours: float = 24.0) -> None:
        try:
            if self.on_status:
                self.on_status(f"Cleaning up checkpoints older than {max_age_hours} hours...")
            
            from .error_recovery import create_recovery_manager
            recovery_manager = create_recovery_manager()
            cleaned_count = recovery_manager.cleanup_old_checkpoints(max_age_hours)
            
            if self.on_status:
                self.on_status(f"Cleaned up {cleaned_count} old checkpoints")
        except Exception as exc:  # pragma: no cover - defensive
            if self.on_error:
                self.on_error(str(exc))
            else:
                raise

    def trigger_checkpoint_restore(self, checkpoint_id: str) -> None:
        try:
            if self.on_status:
                self.on_status(f"Restoring checkpoint: {checkpoint_id}")
            
            from .error_recovery import create_recovery_manager
            recovery_manager = create_recovery_manager()
            checkpoint = recovery_manager.restore_checkpoint(checkpoint_id)
            
            if checkpoint:
                if self.on_status:
                    self.on_status(f"Checkpoint restored: {checkpoint.stage} at {checkpoint.timestamp}")
                    self.on_status(f"Data: {checkpoint.data}")
            else:
                if self.on_error:
                    self.on_error(f"Failed to restore checkpoint: {checkpoint_id}")
        except Exception as exc:  # pragma: no cover - defensive
            if self.on_error:
                self.on_error(str(exc))
            else:
                raise


    def trigger_windows_toolchain_install(
        self,
        tools: Optional[List[str]] = None,
        use_admin: bool = False,
        fallback_to_user: bool = True
    ) -> None:
        try:
            if self.on_status:
                tools_str = ", ".join(tools) if tools else "all tools"
                self.on_status(f"Starting Windows toolchain installation: {tools_str}")
            
            from .windows_installer import install_toolchain_windows
            results = install_toolchain_windows(
                tools=tools,
                use_admin=use_admin,
                fallback_to_user=fallback_to_user
            )
            
            successful_tools = [tool for tool, result in results.items() if result.success]
            failed_tools = [tool for tool, result in results.items() if not result.success]
            
            if self.on_status:
                self.on_status(f"Installation completed: {len(successful_tools)} successful, {len(failed_tools)} failed")
                for tool in successful_tools:
                    result = results[tool]
                    self.on_status(f"✓ {tool}: {result.message}")
                for tool in failed_tools:
                    result = results[tool]
                    self.on_status(f"✗ {tool}: {result.message}")
        except Exception as exc:  # pragma: no cover - defensive
            if self.on_error:
                self.on_error(str(exc))
            else:
                raise

    def trigger_windows_toolchain_status(self) -> None:
        try:
            if self.on_status:
                self.on_status("Checking Windows toolchain status...")
            
            from .windows_installer import check_windows_toolchain_status
            summary = check_windows_toolchain_status()
            
            if self.on_status:
                total_tools = summary["total_tools"]
                installed_tools = summary["installed_tools"]
                failed_tools = summary["failed_tools"]
                not_installed_tools = summary["not_installed_tools"]
                outdated_tools = summary["outdated_tools"]
                self.on_status(f"Total tools: {total_tools}")
                self.on_status(f"Installed: {installed_tools}")
                self.on_status(f"Failed: {failed_tools}")
                self.on_status(f"Not installed: {not_installed_tools}")
                self.on_status(f"Outdated: {outdated_tools}")
        except Exception as exc:  # pragma: no cover - defensive
            if self.on_error:
                self.on_error(str(exc))
            else:
                raise

    def trigger_windows_toolchain_check(self, tools: Optional[List[str]] = None) -> None:
        try:
            if self.on_status:
                tools_str = ", ".join(tools) if tools else "all tools"
                self.on_status(f"Checking Windows toolchain: {tools_str}")
            
            from .windows_installer import check_windows_toolchain_status
            summary = check_windows_toolchain_status()
            
            if tools:
                filtered_tools = {tool: summary["tools"].get(tool, {}) for tool in tools}
                for tool, tool_info in filtered_tools.items():
                    if tool_info:
                        status = tool_info.get("status", "unknown")
                        version = tool_info.get("version", "unknown")
                        self.on_status(f"{tool}: {status} (version: {version})")
                    else:
                        self.on_status(f"{tool}: not found")
            else:
                for tool, tool_info in summary["tools"].items():
                    status = tool_info.get("status", "unknown")
                    version = tool_info.get("version", "unknown")
                    self.on_status(f"{tool}: {status} (version: {version})")
        except Exception as exc:  # pragma: no cover - defensive
            if self.on_error:
                self.on_error(str(exc))
            else:
                raise


    def trigger_ply_generation(
        self,
        colmap_model_path: Path,
        output_path: Path,
        max_file_size_mb: float = 100.0,
        format: str = "ascii",
        quality: str = "medium"
    ) -> None:
        try:
            if self.on_status:
                self.on_status(f"Starting PLY generation: {colmap_model_path.name} -> {output_path.name}")
            
            from .ply_generation import generate_ply_from_colmap, PLYFormat, MeshQuality
            
            # Convert format string to enum
            format_map = {
                "ascii": PLYFormat.ASCII,
                "binary_little_endian": PLYFormat.BINARY_LITTLE_ENDIAN,
                "binary_big_endian": PLYFormat.BINARY_BIG_ENDIAN
            }
            ply_format = format_map.get(format, PLYFormat.ASCII)
            
            # Convert quality string to enum
            quality_map = {
                "low": MeshQuality.LOW,
                "medium": MeshQuality.MEDIUM,
                "high": MeshQuality.HIGH,
                "ultra": MeshQuality.ULTRA
            }
            mesh_quality = quality_map.get(quality, MeshQuality.MEDIUM)
            
            result = generate_ply_from_colmap(
                colmap_model_path=colmap_model_path,
                output_path=output_path,
                max_file_size_mb=max_file_size_mb,
                format=ply_format,
                quality=mesh_quality
            )
            
            if result.success:
                if self.on_status:
                    self.on_status(f"PLY generation completed: {result.vertex_count} vertices, {result.face_count} faces")
                    self.on_status(f"File size: {result.file_size_bytes / (1024*1024):.2f} MB")
                    self.on_status(f"Generation time: {result.generation_time_seconds:.2f} seconds")
            else:
                if self.on_error:
                    self.on_error(f"PLY generation failed: {result.message}")
        except Exception as exc:  # pragma: no cover - defensive
            if self.on_error:
                self.on_error(str(exc))
            else:
                raise
