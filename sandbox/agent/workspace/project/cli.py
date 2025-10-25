"""Command line interface for program setup operations."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from .actions import perform_program_setup, summarize_status
from .logging_util import log_event


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Program setup tooling.")
    subparsers = parser.add_subparsers(dest="command", required=True)

    init_parser = subparsers.add_parser("init", help="Initialize program structure.")
    init_parser.add_argument(
        "--target",
        type=Path,
        required=True,
        help="Target directory for the installation.",
    )
    init_parser.add_argument(
        "--force",
        action="store_true",
        help="Overwrite existing installation markers.",
    )

    status_parser = subparsers.add_parser("status", help="Inspect installation status.")
    status_parser.add_argument(
        "--target",
        type=Path,
        required=True,
        help="Target directory to inspect.",
    )

    detect_parser = subparsers.add_parser("detect", help="Check for existing install.")
    detect_parser.add_argument(
        "--target",
        type=Path,
        required=True,
        help="Target directory to inspect.",
    )

    deps_parser = subparsers.add_parser("deps", help="Generate dependency report.")
    deps_parser.add_argument(
        "--output",
        type=Path,
        help="Optional path for the dependency report JSON.",
    )

    install_parser = subparsers.add_parser("install", help="Install the toolchain silently.")
    install_parser.add_argument(
        "--package",
        type=Path,
        required=True,
        help="Path to the toolchain package (zip/exe/etc).",
    )
    install_parser.add_argument(
        "--target",
        type=Path,
        help="Preferred installation directory.",
    )
    install_parser.add_argument(
        "--fallback",
        type=Path,
        help="Fallback installation directory if preferred path is not writable.",
    )
    install_parser.add_argument(
        "--force",
        action="store_true",
        help="Overwrite existing installation if present.",
    )

    ui_parser = subparsers.add_parser("ui", help="Launch PyQt graphical interface.")
    ui_parser.add_argument(
        "--target",
        type=Path,
        help="Initial target directory for the UI.",
    )

    ingest_parser = subparsers.add_parser("ingest", help="Ingest video and extract frames.")
    ingest_parser.add_argument(
        "--video",
        type=Path,
        required=True,
        help="Path to video file to ingest.",
    )
    ingest_parser.add_argument(
        "--output",
        type=Path,
        required=True,
        help="Output directory for extracted frames.",
    )
    ingest_parser.add_argument(
        "--interval",
        type=float,
        default=1.0,
        help="Frame extraction interval in seconds (default: 1.0).",
    )

    sharp_parser = subparsers.add_parser("sharp", help="Select sharp keyframes and remove duplicates.")
    sharp_parser.add_argument(
        "--frame-map",
        type=Path,
        required=True,
        help="Path to frame map JSON file.",
    )
    sharp_parser.add_argument(
        "--output",
        type=Path,
        required=True,
        help="Output directory for keyframes.",
    )
    sharp_parser.add_argument(
        "--threshold",
        type=float,
        default=0.01,
        help="Duplicate detection threshold (default: 0.01).",
    )
    sharp_parser.add_argument(
        "--max-frames",
        type=int,
        help="Maximum number of keyframes to select.",
    )

    colmap_parser = subparsers.add_parser("colmap", help="Run COLMAP Structure from Motion reconstruction.")
    colmap_parser.add_argument(
        "--images",
        type=Path,
        required=True,
        help="Path to directory containing images.",
    )
    colmap_parser.add_argument(
        "--output",
        type=Path,
        required=True,
        help="Output directory for COLMAP results.",
    )
    colmap_parser.add_argument(
        "--quality",
        type=str,
        default="medium",
        choices=["low", "medium", "high", "extreme"],
        help="Reconstruction quality (default: medium).",
    )

    gpu_parser = subparsers.add_parser("gpu", help="Detect GPU capabilities and CUDA availability.")
    gpu_parser.add_argument(
        "--summary",
        action="store_true",
        help="Show GPU summary information.",
    )
    gpu_parser.add_argument(
        "--validate",
        action="store_true",
        help="Validate GPU requirements for processing.",
    )
    gpu_parser.add_argument(
        "--settings",
        action="store_true",
        help="Get recommended processing settings.",
    )

    sweep_parser = subparsers.add_parser("sweep", help="Run parameter sweep for video-to-PLY pipeline.")
    sweep_parser.add_argument(
        "--video",
        type=Path,
        required=True,
        help="Path to input video file.",
    )
    sweep_parser.add_argument(
        "--output",
        type=Path,
        required=True,
        help="Output directory for sweep results.",
    )
    sweep_parser.add_argument(
        "--video-intervals",
        type=float,
        nargs="+",
        default=[1.0, 2.0, 5.0],
        help="Video frame extraction intervals in seconds (default: 1.0 2.0 5.0).",
    )
    sweep_parser.add_argument(
        "--sharp-thresholds",
        type=float,
        nargs="+",
        default=[0.01, 0.05, 0.1],
        help="Sharp frame detection thresholds (default: 0.01 0.05 0.1).",
    )
    sweep_parser.add_argument(
        "--colmap-qualities",
        type=str,
        nargs="+",
        default=["medium", "high"],
        choices=["low", "medium", "high", "extreme"],
        help="COLMAP reconstruction qualities (default: medium high).",
    )
    sweep_parser.add_argument(
        "--ply-max-sizes",
        type=float,
        nargs="+",
        default=[50.0, 100.0, 200.0],
        help="PLY file size limits in MB (default: 50.0 100.0 200.0).",
    )
    sweep_parser.add_argument(
        "--sweep-id",
        type=str,
        help="Custom sweep ID (default: auto-generated).",
    )
    sweep_parser.add_argument(
        "--resume-from",
        type=int,
        help="Resume sweep from specific run index (0-based).",
    )

    logs_parser = subparsers.add_parser("logs", help="Manage structured logging and metrics.")
    logs_parser.add_argument(
        "--export-metrics",
        type=Path,
        help="Export logging metrics to JSON file.",
    )
    logs_parser.add_argument(
        "--show-metrics",
        action="store_true",
        help="Display current logging metrics.",
    )
    logs_parser.add_argument(
        "--cleanup",
        type=int,
        metavar="DAYS",
        help="Clean up log files older than specified days.",
    )
    logs_parser.add_argument(
        "--level",
        type=str,
        choices=["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"],
        help="Filter logs by level.",
    )
    logs_parser.add_argument(
        "--event",
        type=str,
        help="Filter logs by event name.",
    )
    logs_parser.add_argument(
        "--limit",
        type=int,
        help="Limit number of log entries to display.",
    )
    
    # Performance monitoring subparser
    perf_parser = subparsers.add_parser("perf", help="Performance monitoring and optimization tools.")
    perf_parser.add_argument(
        "--monitor",
        action="store_true",
        help="Start performance monitoring.",
    )
    perf_parser.add_argument(
        "--profile",
        type=str,
        help="Get performance profile for specific operation.",
    )
    perf_parser.add_argument(
        "--metrics",
        action="store_true",
        help="Show current performance metrics.",
    )
    perf_parser.add_argument(
        "--optimize",
        action="store_true",
        help="Run system performance optimization.",
    )
    perf_parser.add_argument(
        "--recommendations",
        action="store_true",
        help="Get performance optimization recommendations.",
    )
    perf_parser.add_argument(
        "--export",
        type=Path,
        help="Export performance metrics to JSON file.",
    )

    ply_parser = subparsers.add_parser("ply", help="Generate PLY file from COLMAP model.")
    ply_parser.add_argument(
        "--model",
        type=Path,
        required=True,
        help="Path to COLMAP model directory.",
    )
    ply_parser.add_argument(
        "--output",
        type=Path,
        required=True,
        help="Output PLY file path.",
    )
    ply_parser.add_argument(
        "--max-size",
        type=float,
        default=100.0,
        help="Maximum PLY file size in MB (default: 100.0).",
    )

    compare_parser = subparsers.add_parser("compare", help="Compare PLY models and generate report.")
    compare_parser.add_argument(
        "--model-a",
        type=Path,
        required=True,
        help="Path to first PLY model.",
    )
    compare_parser.add_argument(
        "--model-b",
        type=Path,
        required=True,
        help="Path to second PLY model.",
    )
    compare_parser.add_argument(
        "--output",
        type=Path,
        required=True,
        help="Output directory for comparison report.",
    )
    compare_parser.add_argument(
        "--params-a",
        type=Path,
        help="Path to parameters JSON file for model A.",
    )
    compare_parser.add_argument(
        "--params-b",
        type=Path,
        help="Path to parameters JSON file for model B.",
    )

    docs_parser = subparsers.add_parser("docs", help="Generate documentation and training materials.")
    docs_parser.add_argument(
        "--output",
        type=Path,
        required=True,
        help="Output directory for documentation.",
    )
    docs_parser.add_argument(
        "--screenshots",
        action="store_true",
        help="Include screenshots in documentation.",
    )

    training_parser = subparsers.add_parser("training", help="Run training workflow.")
    training_parser.add_argument(
        "--output",
        type=Path,
        required=True,
        help="Output directory for training materials.",
    )
    training_parser.add_argument(
        "--workflow-id",
        type=str,
        default="video_to_ply_training",
        help="Training workflow ID.",
    )

    recovery_parser = subparsers.add_parser("recovery", help="Error recovery and resilience operations.")
    recovery_parser.add_argument(
        "--action",
        choices=["status", "cleanup", "restore", "stats"],
        required=True,
        help="Recovery action to perform.",
    )
    recovery_parser.add_argument(
        "--checkpoint-id",
        type=str,
        help="Checkpoint ID for restore action.",
    )
    recovery_parser.add_argument(
        "--max-age-hours",
        type=float,
        default=24.0,
        help="Maximum age in hours for cleanup action.",
    )

    windows_parser = subparsers.add_parser("windows", help="Windows installer operations.")
    windows_parser.add_argument(
        "--action",
        choices=["install", "status", "check"],
        required=True,
        help="Windows installer action to perform.",
    )
    windows_parser.add_argument(
        "--tools",
        nargs="+",
        help="Specific tools to install (default: all tools).",
    )
    windows_parser.add_argument(
        "--admin",
        action="store_true",
        help="Use administrator privileges for installation.",
    )
    windows_parser.add_argument(
        "--no-fallback",
        action="store_true",
        help="Do not fallback to user installation if admin fails.",
    )


    return parser


def _print_json(data: Any) -> None:
    json.dump(data, sys.stdout, indent=2, ensure_ascii=False)
    sys.stdout.write("\n")


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.command == "init":
        result = perform_program_setup(args.target, force=args.force)
        _print_json(
            {
                "target": str(result.target),
                "created": result.created,
                "message": result.message,
                "manifest": str(result.manifest_path),
            }
        )
        return 0

    if args.command == "status":
        status = summarize_status(args.target)
        _print_json(status)
        return 0

    if args.command == "detect":
        status = summarize_status(args.target)
        log_event("detect", status)
        _print_json(status)
        return 0

    if args.command == "deps":
        from .dependency_scanner import generate_report, write_report

        report = generate_report()
        write_report(report, output_path=args.output)
        _print_json(report)
        return 0

    if args.command == "install":
        from .installer import InstallationError, install_toolchain

        try:
            result = install_toolchain(
                args.package,
                preferred_path=args.target,
                fallback_path=args.fallback,
                force=args.force,
            )
            _print_json(
                {
                    "target": str(result.target),
                    "used_fallback": result.used_fallback,
                    "package_hash": result.package_hash,
                    "message": result.message,
                }
            )
            return 0
        except InstallationError as exc:
            log_event(
                "installation_failed",
                {"package": str(args.package), "error": str(exc)},
            )
            _print_json({"error": str(exc)})
            return 1

    if args.command == "ui":
        from .pyqt_ui import main as ui_main
        
        # Set initial target if provided
        if args.target:
            import os
            os.environ["INITIAL_TARGET"] = str(args.target)
        
        ui_main()
        return 0

    if args.command == "ingest":
        from .video_ingest import ingest_video
        
        result = ingest_video(args.video, args.output, args.interval)
        _print_json({
            "video_path": str(result.video_path),
            "frames_extracted": result.frames_extracted,
            "frame_map_path": str(result.frame_map_path),
            "success": result.success,
            "message": result.message,
            "metadata": {
                "duration": result.metadata.duration,
                "fps": result.metadata.fps,
                "width": result.metadata.width,
                "height": result.metadata.height,
                "format": result.metadata.format,
                "codec": result.metadata.codec
            }
        })
        return 0 if result.success else 1

    if args.command == "sharp":
        from .sharp_frames import process_sharp_frames
        
        result = process_sharp_frames(
            args.frame_map,
            args.output,
            args.threshold,
            args.max_frames
        )
        _print_json({
            "input_frames": result.input_frames,
            "output_frames": result.output_frames,
            "duplicates_removed": result.duplicates_removed,
            "keyframes_path": str(result.keyframes_path),
            "sidecar_path": str(result.sidecar_path),
            "success": result.success,
            "message": result.message
        })
        return 0 if result.success else 1

    if args.command == "colmap":
        from .colmap import run_colmap_reconstruction
        
        result = run_colmap_reconstruction(
            args.images,
            args.output,
            args.quality
        )
        _print_json({
            "input_images": result.input_images,
            "output_model_path": str(result.output_model_path),
            "text_model_path": str(result.text_model_path),
            "binary_model_path": str(result.binary_model_path),
            "success": result.success,
            "message": result.message,
            "processing_time": result.processing_time
        })
        return 0 if result.success else 1

    if args.command == "gpu":
        from .gpu_detection import detect_gpu_capabilities, get_gpu_summary, validate_gpu_requirements, get_recommended_settings
        
        if args.summary:
            summary = get_gpu_summary()
            _print_json(summary)
            return 0
        
        if args.validate:
            valid, message = validate_gpu_requirements()
            _print_json({
                "valid": valid,
                "message": message
            })
            return 0 if valid else 1
        
        if args.settings:
            settings = get_recommended_settings()
            _print_json(settings)
            return 0
        
        # Default: show full GPU detection results
        result = detect_gpu_capabilities()
        _print_json({
            "gpu_count": len(result.gpus),
            "cuda_available": result.cuda_available,
            "cuda_version": result.cuda_version,
            "fallback_to_cpu": result.fallback_to_cpu,
            "success": result.success,
            "message": result.message,
            "gpus": [
                {
                    "name": gpu.name,
                    "memory_total_mb": gpu.memory_total,
                    "memory_free_mb": gpu.memory_free,
                    "memory_used_mb": gpu.memory_used,
                    "driver_version": gpu.driver_version,
                    "cuda_version": gpu.cuda_version,
                    "compute_capability": gpu.compute_capability,
                    "is_available": gpu.is_available
                }
                for gpu in result.gpus
            ]
        })
        return 0 if result.success else 1

    if args.command == "ply":
        from .ply_generation import generate_ply_from_colmap
        
        result = generate_ply_from_colmap(
            args.model,
            args.output,
            args.max_size
        )
        _print_json({
            "input_model_path": str(result.input_model_path),
            "output_ply_path": str(result.output_ply_path),
            "vertex_count": result.vertex_count,
            "face_count": result.face_count,
            "file_size_bytes": result.file_size_bytes,
            "success": result.success,
            "message": result.message
        })
        return 0 if result.success else 1

    if args.command == "compare":
        from .comparison_engine import compare_models
        
        # Load parameters if provided
        params_a = None
        params_b = None
        
        if args.params_a and args.params_a.exists():
            with args.params_a.open('r', encoding='utf-8') as f:
                params_a = json.load(f)
        
        if args.params_b and args.params_b.exists():
            with args.params_b.open('r', encoding='utf-8') as f:
                params_b = json.load(f)
        
        result = compare_models(
            args.model_a,
            args.model_b,
            params_a,
            params_b,
            args.output
        )
        
        _print_json({
            "model_a_path": str(result.model_a_path),
            "model_b_path": str(result.model_b_path),
            "metrics": {
                "psnr": result.metrics.psnr,
                "ssim": result.metrics.ssim,
                "mse": result.metrics.mse,
                "correlation": result.metrics.correlation,
                "vertex_count_diff": result.metrics.vertex_count_diff,
                "face_count_diff": result.metrics.face_count_diff,
                "volume_diff": result.metrics.volume_diff,
                "surface_area_diff": result.metrics.surface_area_diff
            },
            "parameter_comparisons": [
                {
                    "parameter_name": p.parameter_name,
                    "value_a": p.value_a,
                    "value_b": p.value_b,
                    "difference": p.difference,
                    "percentage_diff": p.percentage_diff,
                    "impact_score": p.impact_score
                } for p in result.parameter_comparisons
            ],
            "html_report_path": str(result.html_report_path),
            "success": result.success,
            "message": result.message
        })
        return 0 if result.success else 1

    if args.command == "docs":
        from .docs_training import generate_documentation
        
        result = generate_documentation(
            args.output,
            include_screenshots=args.screenshots
        )
        
        _print_json({
            "workflow_id": result.workflow_id,
            "success": result.success,
            "message": result.message,
            "generated_files": [str(f) for f in result.generated_files],
            "screenshots_taken": result.screenshots_taken,
            "steps_completed": result.steps_completed
        })
        return 0 if result.success else 1

    if args.command == "training":
        from .docs_training import run_training_workflow
        
        result = run_training_workflow(
            args.output,
            workflow_id=args.workflow_id
        )
        
        _print_json({
            "workflow_id": result.workflow_id,
            "success": result.success,
            "message": result.message,
            "generated_files": [str(f) for f in result.generated_files],
            "screenshots_taken": result.screenshots_taken,
            "steps_completed": result.steps_completed
        })
        return 0 if result.success else 1

    if args.command == "recovery":
        from .error_recovery import create_recovery_manager, get_recovery_statistics
        
        recovery_manager = create_recovery_manager()
        
        if args.action == "status":
            stats = get_recovery_statistics(recovery_manager)
            _print_json({
                "active_checkpoints": stats["active_checkpoints"],
                "checkpoint_dir": stats["checkpoint_dir"],
                "retry_configs": stats["retry_configs"]
            })
            return 0
        
        elif args.action == "cleanup":
            cleaned_count = recovery_manager.cleanup_old_checkpoints(args.max_age_hours)
            _print_json({
                "action": "cleanup",
                "cleaned_count": cleaned_count,
                "max_age_hours": args.max_age_hours
            })
            return 0
        
        elif args.action == "restore":
            if not args.checkpoint_id:
                _print_json({
                    "error": "checkpoint-id is required for restore action"
                })
                return 1
            
            checkpoint = recovery_manager.restore_checkpoint(args.checkpoint_id)
            if checkpoint:
                _print_json({
                    "action": "restore",
                    "checkpoint_id": args.checkpoint_id,
                    "stage": checkpoint.stage,
                    "timestamp": checkpoint.timestamp,
                    "data": checkpoint.data
                })
                return 0
            else:
                _print_json({
                    "action": "restore",
                    "checkpoint_id": args.checkpoint_id,
                    "error": "Checkpoint not found or corrupted"
                })
                return 1
        
        elif args.action == "stats":
            stats = get_recovery_statistics(recovery_manager)
            _print_json({
                "action": "stats",
                "statistics": stats
            })
            return 0

    if args.command == "windows":
        from .windows_installer import install_toolchain_windows, check_windows_toolchain_status
        
        if args.action == "install":
            results = install_toolchain_windows(
                tools=args.tools,
                use_admin=args.admin,
                fallback_to_user=not args.no_fallback
            )
            
            _print_json({
                "action": "install",
                "tools_installed": len([r for r in results.values() if r.success]),
                "tools_failed": len([r for r in results.values() if not r.success]),
                "results": {
                    tool: {
                        "success": result.success,
                        "status": result.status.value,
                        "message": result.message,
                        "version": result.version,
                        "install_path": str(result.install_path) if result.install_path else None,
                        "error_details": result.error_details
                    } for tool, result in results.items()
                }
            })
            return 0
        
        elif args.action == "status":
            summary = check_windows_toolchain_status()
            _print_json({
                "action": "status",
                "summary": summary
            })
            return 0
        
        elif args.action == "check":
            # Check specific tools or all tools
            tools_to_check = args.tools if args.tools else None
            summary = check_windows_toolchain_status()
            
            if tools_to_check:
                filtered_summary = {
                    "total_tools": len(tools_to_check),
                    "installed_tools": 0,
                    "failed_tools": 0,
                    "not_installed_tools": 0,
                    "outdated_tools": 0,
                    "tools": {tool: summary["tools"].get(tool, {}) for tool in tools_to_check}
                }
                
                for tool in tools_to_check:
                    if tool in summary["tools"]:
                        status = summary["tools"][tool]["status"]
                        if status == "installed":
                            filtered_summary["installed_tools"] += 1
                        elif status == "failed":
                            filtered_summary["failed_tools"] += 1
                        elif status == "not_installed":
                            filtered_summary["not_installed_tools"] += 1
                        elif status == "outdated":
                            filtered_summary["outdated_tools"] += 1
                
                _print_json({
                    "action": "check",
                    "tools": tools_to_check,
                    "summary": filtered_summary
                })
            else:
                _print_json({
                    "action": "check",
                    "summary": summary
                })
            return 0

    if args.command == "ply":
        from .ply_generation import generate_ply_from_colmap, PLYFormat, MeshQuality
        
        # Convert format string to enum
        format_map = {
            "ascii": PLYFormat.ASCII,
            "binary_little_endian": PLYFormat.BINARY_LITTLE_ENDIAN,
            "binary_big_endian": PLYFormat.BINARY_BIG_ENDIAN
        }
        ply_format = format_map[args.format]
        
        # Convert quality string to enum
        quality_map = {
            "low": MeshQuality.LOW,
            "medium": MeshQuality.MEDIUM,
            "high": MeshQuality.HIGH,
            "ultra": MeshQuality.ULTRA
        }
        mesh_quality = quality_map[args.quality]
        
        result = generate_ply_from_colmap(
            colmap_model_path=args.model,
            output_path=args.output,
            max_file_size_mb=args.max_size,
            format=ply_format,
            quality=mesh_quality
        )
        
        _print_json({
            "success": result.success,
            "message": result.message,
            "output_path": str(result.output_path) if result.output_path else None,
            "vertex_count": result.vertex_count,
            "face_count": result.face_count,
            "file_size_bytes": result.file_size_bytes,
            "file_size_mb": result.file_size_bytes / (1024 * 1024) if result.file_size_bytes > 0 else 0,
            "generation_time_seconds": result.generation_time_seconds,
            "quality_metrics": result.quality_metrics
        })
        return 0 if result.success else 1

    if args.command == "sweep":
        from .parameter_sweeps import run_parameter_sweep, validate_parameter_ranges
        
        # Validate parameter ranges
        is_valid, validation_message = validate_parameter_ranges(
            args.video_intervals,
            args.sharp_thresholds,
            args.colmap_qualities,
            args.ply_max_sizes
        )
        
        if not is_valid:
            _print_json({"error": validation_message})
            return 1
        
        result = run_parameter_sweep(
            args.video,
            args.output,
            args.video_intervals,
            args.sharp_thresholds,
            args.colmap_qualities,
            args.ply_max_sizes,
            args.sweep_id,
            args.resume_from
        )
        
        _print_json({
            "sweep_id": result.sweep_id,
            "total_runs": result.total_runs,
            "successful_runs": result.successful_runs,
            "failed_runs": result.failed_runs,
            "output_directory": str(result.output_directory),
            "success": result.success,
            "message": result.message
        })
        return 0 if result.success else 1

    if args.command == "logs":
        from .logging_metrics import get_logger, get_log_metrics, export_log_metrics, cleanup_old_logs, LogLevel
        
        logger = get_logger()
        
        if args.export_metrics:
            export_log_metrics(args.export_metrics)
            _print_json({"message": f"Metrics exported to {args.export_metrics}"})
            return 0
        
        if args.show_metrics:
            metrics = get_log_metrics()
            _print_json({
                "total_entries": metrics.total_entries,
                "entries_by_level": metrics.entries_by_level,
                "entries_by_event": metrics.entries_by_event,
                "error_count": metrics.error_count,
                "warning_count": metrics.warning_count,
                "last_entry_time": metrics.last_entry_time,
                "first_entry_time": metrics.first_entry_time,
                "log_file_size_bytes": metrics.log_file_size_bytes,
                "rotation_count": metrics.rotation_count
            })
            return 0
        
        if args.cleanup is not None:
            removed_count = cleanup_old_logs(args.cleanup)
            _print_json({"message": f"Cleaned up {removed_count} old log files"})
            return 0
        
        # Show filtered log entries
        level = LogLevel(args.level) if args.level else None
        entries = logger.get_log_entries(
            level=level,
            event=args.event,
            limit=args.limit
        )
        
        _print_json({
            "total_entries": len(entries),
            "entries": entries
        })
        return 0
    
    if args.command == "perf":
        from .performance import get_global_monitor, get_performance_recommendations, optimize_system_performance
        
        monitor = get_global_monitor()
        
        if args.monitor:
            # Start monitoring mode
            _print_json({"message": "Performance monitoring started. Use Ctrl+C to stop."})
            try:
                import time
                while True:
                    resources = monitor.get_system_resources()
                    _print_json({
                        "timestamp": time.time(),
                        "memory_percent": resources.memory_percent,
                        "cpu_percent": resources.cpu_percent,
                        "available_memory_mb": resources.available_memory_mb
                    })
                    time.sleep(1)
            except KeyboardInterrupt:
                _print_json({"message": "Performance monitoring stopped."})
            return 0
        
        if args.profile:
            profile = monitor.get_performance_profile(args.profile)
            _print_json({
                "operation": profile.operation,
                "total_duration": profile.total_duration,
                "memory_peak_mb": profile.memory_peak_mb,
                "memory_average_mb": profile.memory_average_mb,
                "cpu_average_percent": profile.cpu_average_percent,
                "success_rate": profile.success_rate,
                "recommendations": profile.recommendations
            })
            return 0
        
        if args.metrics:
            resources = monitor.get_system_resources()
            _print_json({
                "system_resources": {
                    "total_memory_mb": resources.total_memory_mb,
                    "available_memory_mb": resources.available_memory_mb,
                    "memory_percent": resources.memory_percent,
                    "cpu_count": resources.cpu_count,
                    "cpu_percent": resources.cpu_percent,
                    "disk_usage_percent": resources.disk_usage_percent
                },
                "total_metrics": len(monitor.metrics)
            })
            return 0
        
        if args.optimize:
            optimizations = optimize_system_performance()
            memory_opt = monitor.optimize_memory_usage()
            _print_json({
                "optimizations": optimizations,
                "memory_optimization": memory_opt
            })
            return 0
        
        if args.recommendations:
            recommendations = get_performance_recommendations()
            _print_json({
                "recommendations": recommendations
            })
            return 0
        
        if args.export:
            import json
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
            args.export.write_text(json.dumps(metrics_data, indent=2))
            _print_json({"message": f"Performance metrics exported to {args.export}"})
            return 0
        
        # Default: show help
        _print_json({"message": "Use --help for available performance commands"})
        return 0

    parser.error(f"Unsupported command {args.command}")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
