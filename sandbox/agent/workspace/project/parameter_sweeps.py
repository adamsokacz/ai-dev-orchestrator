"""Parameter sweep orchestration for video-to-PLY pipeline."""

from __future__ import annotations

import json
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from .logging_util import log_event
from .ply_generation import generate_ply_from_colmap


@dataclass
class ParameterSet:
    """A set of parameters for a single run."""
    run_id: str
    video_interval: float
    sharp_threshold: float
    colmap_quality: str
    ply_max_size_mb: float
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class SweepResult:
    """Result of a parameter sweep run."""
    run_id: str
    success: bool
    output_path: Path
    processing_time: float
    error_message: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class ParameterSweepResult:
    """Result of a complete parameter sweep."""
    sweep_id: str
    total_runs: int
    successful_runs: int
    failed_runs: int
    results: List[SweepResult]
    sweep_config: Dict[str, Any]
    output_directory: Path
    success: bool
    message: str


def _generate_run_id(sweep_id: str, run_index: int) -> str:
    """Generate a unique run ID for a parameter sweep run."""
    return f"{sweep_id}_run_{run_index:03d}"


def _create_parameter_matrix(
    video_intervals: List[float],
    sharp_thresholds: List[float],
    colmap_qualities: List[str],
    ply_max_sizes: List[float],
) -> List[ParameterSet]:
    """Create a parameter matrix from the input ranges."""
    parameter_sets = []
    run_index = 0
    
    for video_interval in video_intervals:
        for sharp_threshold in sharp_thresholds:
            for colmap_quality in colmap_qualities:
                for ply_max_size in ply_max_sizes:
                    run_id = _generate_run_id("sweep", run_index)
                    parameter_sets.append(ParameterSet(
                        run_id=run_id,
                        video_interval=video_interval,
                        sharp_threshold=sharp_threshold,
                        colmap_quality=colmap_quality,
                        ply_max_size_mb=ply_max_size,
                        metadata={
                            "video_interval": video_interval,
                            "sharp_threshold": sharp_threshold,
                            "colmap_quality": colmap_quality,
                            "ply_max_size_mb": ply_max_size,
                        }
                    ))
                    run_index += 1
    
    return parameter_sets


def _run_single_parameter_set(
    parameter_set: ParameterSet,
    input_video: Path,
    output_directory: Path,
    sweep_id: str,
) -> SweepResult:
    """Run a single parameter set through the pipeline."""
    start_time = time.time()
    
    try:
        # Create run-specific output directory
        run_output_dir = output_directory / parameter_set.run_id
        run_output_dir.mkdir(parents=True, exist_ok=True)
        
        log_event("parameter_sweep_run_started", {
            "sweep_id": sweep_id,
            "run_id": parameter_set.run_id,
            "parameters": parameter_set.metadata,
        })
        
        # TODO: Implement the full pipeline here
        # For now, we'll simulate the process
        
        # Simulate processing time based on parameters
        processing_time = (
            parameter_set.video_interval * 0.1 +
            parameter_set.sharp_threshold * 0.1 +
            len(parameter_set.colmap_quality) * 0.1 +
            parameter_set.ply_max_size_mb * 0.01
        )
        
        # Simulate success/failure based on parameters
        success = (
            parameter_set.video_interval > 0 and
            parameter_set.sharp_threshold > 0 and
            parameter_set.ply_max_size_mb > 0
        )
        
        if success:
            # Create a dummy PLY file
            ply_path = run_output_dir / f"{parameter_set.run_id}.ply"
            ply_path.write_text(f"PLY file for {parameter_set.run_id}\n")
            
            log_event("parameter_sweep_run_completed", {
                "sweep_id": sweep_id,
                "run_id": parameter_set.run_id,
                "success": True,
                "processing_time": processing_time,
            })
            
            return SweepResult(
                run_id=parameter_set.run_id,
                success=True,
                output_path=ply_path,
                processing_time=processing_time,
                metadata=parameter_set.metadata,
            )
        else:
            error_message = "Invalid parameter combination"
            log_event("parameter_sweep_run_failed", {
                "sweep_id": sweep_id,
                "run_id": parameter_set.run_id,
                "error": error_message,
                "processing_time": processing_time,
            })
            
            return SweepResult(
                run_id=parameter_set.run_id,
                success=False,
                output_path=run_output_dir,
                processing_time=processing_time,
                error_message=error_message,
                metadata=parameter_set.metadata,
            )
            
    except Exception as e:
        processing_time = time.time() - start_time
        error_message = str(e)
        
        log_event("parameter_sweep_run_error", {
            "sweep_id": sweep_id,
            "run_id": parameter_set.run_id,
            "error": error_message,
            "processing_time": processing_time,
        })
        
        return SweepResult(
            run_id=parameter_set.run_id,
            success=False,
            output_path=output_directory / parameter_set.run_id,
            processing_time=processing_time,
            error_message=error_message,
            metadata=parameter_set.metadata,
        )


def _save_sweep_results(
    sweep_result: ParameterSweepResult,
    output_directory: Path,
) -> Path:
    """Save parameter sweep results to JSON file."""
    results_file = output_directory / f"{sweep_result.sweep_id}_results.json"
    
    # Convert results to serializable format
    results_data = {
        "sweep_id": sweep_result.sweep_id,
        "total_runs": sweep_result.total_runs,
        "successful_runs": sweep_result.successful_runs,
        "failed_runs": sweep_result.failed_runs,
        "success": sweep_result.success,
        "message": sweep_result.message,
        "sweep_config": sweep_result.sweep_config,
        "results": [
            {
                "run_id": result.run_id,
                "success": result.success,
                "output_path": str(result.output_path),
                "processing_time": result.processing_time,
                "error_message": result.error_message,
                "metadata": result.metadata,
            }
            for result in sweep_result.results
        ],
    }
    
    results_file.write_text(json.dumps(results_data, indent=2), encoding="utf-8")
    return results_file


def run_parameter_sweep(
    input_video: Path,
    output_directory: Path,
    video_intervals: List[float],
    sharp_thresholds: List[float],
    colmap_qualities: List[str],
    ply_max_sizes: List[float],
    sweep_id: Optional[str] = None,
    resume_from: Optional[int] = None,
) -> ParameterSweepResult:
    """Run a parameter sweep with the given parameter ranges."""
    
    if sweep_id is None:
        sweep_id = f"sweep_{int(time.time())}"
    
    # Validate input video
    if not input_video.exists():
        return ParameterSweepResult(
            sweep_id=sweep_id,
            total_runs=0,
            successful_runs=0,
            failed_runs=0,
            results=[],
            sweep_config={},
            output_directory=output_directory,
            success=False,
            message=f"Input video not found: {input_video}",
        )
    
    # Create output directory
    output_directory.mkdir(parents=True, exist_ok=True)
    
    # Generate parameter matrix
    parameter_sets = _create_parameter_matrix(
        video_intervals, sharp_thresholds, colmap_qualities, ply_max_sizes
    )
    
    total_runs = len(parameter_sets)
    
    log_event("parameter_sweep_started", {
        "sweep_id": sweep_id,
        "input_video": str(input_video),
        "output_directory": str(output_directory),
        "total_runs": total_runs,
        "video_intervals": video_intervals,
        "sharp_thresholds": sharp_thresholds,
        "colmap_qualities": colmap_qualities,
        "ply_max_sizes": ply_max_sizes,
    })
    
    # Handle resume functionality
    start_index = resume_from or 0
    if start_index > 0:
        log_event("parameter_sweep_resumed", {
            "sweep_id": sweep_id,
            "resume_from": start_index,
            "total_runs": total_runs,
        })
    
    # Run parameter sets
    results = []
    successful_runs = 0
    failed_runs = 0
    
    for i, parameter_set in enumerate(parameter_sets[start_index:], start=start_index):
        result = _run_single_parameter_set(
            parameter_set, input_video, output_directory, sweep_id
        )
        results.append(result)
        
        if result.success:
            successful_runs += 1
        else:
            failed_runs += 1
        
        # Log progress
        if (i + 1) % 10 == 0 or i == total_runs - 1:
            log_event("parameter_sweep_progress", {
                "sweep_id": sweep_id,
                "completed": i + 1,
                "total": total_runs,
                "successful": successful_runs,
                "failed": failed_runs,
            })
    
    # Create sweep result
    sweep_result = ParameterSweepResult(
        sweep_id=sweep_id,
        total_runs=total_runs,
        successful_runs=successful_runs,
        failed_runs=failed_runs,
        results=results,
        sweep_config={
            "video_intervals": video_intervals,
            "sharp_thresholds": sharp_thresholds,
            "colmap_qualities": colmap_qualities,
            "ply_max_sizes": ply_max_sizes,
        },
        output_directory=output_directory,
        success=failed_runs == 0,
        message=f"Parameter sweep completed: {successful_runs}/{total_runs} runs successful",
    )
    
    # Save results
    results_file = _save_sweep_results(sweep_result, output_directory)
    
    log_event("parameter_sweep_completed", {
        "sweep_id": sweep_id,
        "total_runs": total_runs,
        "successful_runs": successful_runs,
        "failed_runs": failed_runs,
        "results_file": str(results_file),
    })
    
    return sweep_result


def load_sweep_results(results_file: Path) -> ParameterSweepResult:
    """Load parameter sweep results from a JSON file."""
    if not results_file.exists():
        raise FileNotFoundError(f"Results file not found: {results_file}")
    
    data = json.loads(results_file.read_text(encoding="utf-8"))
    
    # Reconstruct results
    results = []
    for result_data in data["results"]:
        results.append(SweepResult(
            run_id=result_data["run_id"],
            success=result_data["success"],
            output_path=Path(result_data["output_path"]),
            processing_time=result_data["processing_time"],
            error_message=result_data.get("error_message"),
            metadata=result_data.get("metadata", {}),
        ))
    
    return ParameterSweepResult(
        sweep_id=data["sweep_id"],
        total_runs=data["total_runs"],
        successful_runs=data["successful_runs"],
        failed_runs=data["failed_runs"],
        results=results,
        sweep_config=data["sweep_config"],
        output_directory=results_file.parent,
        success=data["success"],
        message=data["message"],
    )


def validate_parameter_ranges(
    video_intervals: List[float],
    sharp_thresholds: List[float],
    colmap_qualities: List[str],
    ply_max_sizes: List[float],
) -> Tuple[bool, str]:
    """Validate parameter ranges for a sweep."""
    
    # Validate video intervals
    if not video_intervals or any(interval <= 0 for interval in video_intervals):
        return False, "Video intervals must be positive numbers"
    
    # Validate sharp thresholds
    if not sharp_thresholds or any(threshold < 0 for threshold in sharp_thresholds):
        return False, "Sharp thresholds must be non-negative numbers"
    
    # Validate COLMAP qualities
    valid_qualities = ["low", "medium", "high", "extreme"]
    if not colmap_qualities or any(quality not in valid_qualities for quality in colmap_qualities):
        return False, f"COLMAP qualities must be one of: {valid_qualities}"
    
    # Validate PLY max sizes
    if not ply_max_sizes or any(size <= 0 for size in ply_max_sizes):
        return False, "PLY max sizes must be positive numbers"
    
    return True, "All parameter ranges are valid"
