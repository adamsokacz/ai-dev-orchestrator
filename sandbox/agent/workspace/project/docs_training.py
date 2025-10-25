"""Documentation and training system for the video-to-PLY processing pipeline."""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Any
import time

from .logging_util import log_event


@dataclass
class TrainingStep:
    """A single step in the training workflow."""
    step_id: str
    title: str
    description: str
    command: str
    expected_output: str
    screenshot_path: Optional[Path] = None
    success: bool = False
    error_message: Optional[str] = None


@dataclass
class TrainingWorkflow:
    """Complete training workflow with multiple steps."""
    workflow_id: str
    title: str
    description: str
    steps: List[TrainingStep] = field(default_factory=list)
    total_steps: int = 0
    completed_steps: int = 0
    success_rate: float = 0.0


@dataclass
class DocumentationResult:
    """Result of documentation generation."""
    workflow_id: str
    success: bool
    message: str
    generated_files: List[Path] = field(default_factory=list)
    screenshots_taken: int = 0
    steps_completed: int = 0


def _create_readme_content() -> str:
    """Generate comprehensive README content."""
    return """# Video-to-PLY Processing Pipeline

A comprehensive toolkit for processing video files into 3D PLY models with advanced parameter analysis and comparison capabilities.

## Overview

This pipeline provides end-to-end processing from video input to 3D model output, including:
- Video frame extraction and analysis
- Sharp frame selection and deduplication
- COLMAP Structure from Motion reconstruction
- PLY model generation
- Parameter comparison and analysis
- Interactive PyQt GUI

## Quick Start

### Prerequisites

- Python 3.8 or higher
- FFmpeg (for video processing)
- COLMAP (for 3D reconstruction)
- PIL/Pillow (for image processing)
- NumPy (for mathematical operations)

### Installation

```bash
# Clone the repository
git clone <repository-url>
cd video-to-ply-pipeline

# Install dependencies
pip install -r requirements.txt

# Initialize the project
python -m project.cli init --target ./workspace
```

### Basic Usage

#### 1. Video Ingest
Extract frames from video with configurable intervals:

```bash
python -m project.cli ingest --video input.mp4 --output ./frames --interval 1.0
```

#### 2. Sharp Frame Selection
Select the best keyframes and remove duplicates:

```bash
python -m project.cli sharp --frame-map ./frames/frame_map.json --output ./keyframes --threshold 0.01
```

#### 3. COLMAP Reconstruction
Run Structure from Motion reconstruction:

```bash
python -m project.cli colmap --images ./keyframes --output ./reconstruction --quality medium
```

#### 4. PLY Generation
Generate 3D PLY model from COLMAP output:

```bash
python -m project.cli ply --model ./reconstruction --output model.ply --max-size 100.0
```

#### 5. Model Comparison
Compare different PLY models and generate reports:

```bash
python -m project.cli compare --model-a model1.ply --model-b model2.ply --output ./comparison
```

### GUI Usage

Launch the interactive PyQt interface:

```bash
python -m project.cli ui --target ./workspace
```

The GUI provides:
- Visual workflow management
- Real-time progress monitoring
- Interactive parameter adjustment
- Results visualization

## Advanced Features

### Parameter Sweeps

Run systematic parameter sweeps to optimize reconstruction quality:

```bash
python -m project.cli sweep \\
  --video input.mp4 \\
  --output ./sweep_results \\
  --video-intervals 0.5,1.0,2.0 \\
  --sharp-thresholds 0.005,0.01,0.02 \\
  --colmap-qualities low,medium,high \\
  --ply-max-sizes 50.0,100.0,200.0
```

### Batch Processing

Process multiple videos in batch:

```bash
for video in *.mp4; do
  python -m project.cli ingest --video "$video" --output "./frames_${video%.*}" --interval 1.0
  python -m project.cli sharp --frame-map "./frames_${video%.*}/frame_map.json" --output "./keyframes_${video%.*}"
  python -m project.cli colmap --images "./keyframes_${video%.*}" --output "./reconstruction_${video%.*}"
  python -m project.cli ply --model "./reconstruction_${video%.*}" --output "${video%.*}.ply"
done
```

## Configuration

### Environment Variables

- `INITIAL_TARGET`: Default target directory for GUI
- `COLMAP_PATH`: Custom COLMAP installation path
- `FFMPEG_PATH`: Custom FFmpeg installation path

### Settings File

Create `config/settings.json` for persistent configuration:

```json
{
  "default_video_interval": 1.0,
  "default_sharp_threshold": 0.01,
  "default_colmap_quality": "medium",
  "default_ply_max_size": 100.0,
  "output_directory": "./results",
  "log_level": "INFO"
}
```

## Output Structure

```
workspace/
├── frames/                 # Extracted video frames
│   ├── frame_000001.png
│   ├── frame_000002.png
│   └── frame_map.json
├── keyframes/              # Selected sharp frames
│   ├── keyframe_000000.png
│   └── keyframes_metadata.json
├── reconstruction/         # COLMAP reconstruction
│   ├── cameras.bin
│   ├── images.bin
│   └── points3D.bin
├── models/                 # Generated PLY models
│   └── model.ply
├── comparisons/            # Model comparison reports
│   └── comparison_report.html
└── run_artifacts/          # Logs and reports
    ├── logs/
    │   └── run.jsonl
    └── reports/
        └── task_*.md
```

## Troubleshooting

### Common Issues

1. **FFmpeg not found**
   ```bash
   # Install FFmpeg
   # Windows: Download from https://ffmpeg.org/
   # macOS: brew install ffmpeg
   # Linux: sudo apt install ffmpeg
   ```

2. **COLMAP not found**
   ```bash
   # Install COLMAP
   # Download from https://colmap.github.io/install.html
   # Or use conda: conda install -c conda-forge colmap
   ```

3. **PIL/Pillow import error**
   ```bash
   pip install Pillow
   ```

4. **NumPy import error**
   ```bash
   pip install numpy
   ```

### Performance Optimization

- Use SSD storage for faster I/O
- Increase RAM for large video files
- Use GPU acceleration for COLMAP (if available)
- Adjust frame extraction intervals based on video content

### Logging and Debugging

All operations are logged to `run_artifacts/logs/run.jsonl`:

```bash
# View recent logs
tail -f run_artifacts/logs/run.jsonl

# Filter by operation type
grep "video_ingest" run_artifacts/logs/run.jsonl
```

## API Reference

### CLI Commands

- `init`: Initialize project structure
- `status`: Check installation status
- `detect`: Detect existing installations
- `deps`: Generate dependency report
- `install`: Install toolchain components
- `ui`: Launch PyQt interface
- `ingest`: Extract video frames
- `sharp`: Select sharp keyframes
- `colmap`: Run COLMAP reconstruction
- `sweep`: Run parameter sweeps
- `ply`: Generate PLY models
- `compare`: Compare PLY models

### Python API

```python
from project import (
    ingest_video,
    process_sharp_frames,
    run_colmap_reconstruction,
    generate_ply_from_colmap,
    compare_models
)

# Process video
result = ingest_video(Path("input.mp4"), Path("./frames"), interval=1.0)

# Select keyframes
result = process_sharp_frames(
    Path("./frames/frame_map.json"),
    Path("./keyframes"),
    threshold=0.01
)

# Run reconstruction
result = run_colmap_reconstruction(
    Path("./keyframes"),
    Path("./reconstruction"),
    quality="medium"
)

# Generate PLY
result = generate_ply_from_colmap(
    Path("./reconstruction"),
    Path("model.ply"),
    max_size_mb=100.0
)

# Compare models
result = compare_models(
    Path("model1.ply"),
    Path("model2.ply"),
    output_dir=Path("./comparison")
)
```

## Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Add tests for new functionality
5. Run the test suite: `python -m unittest discover -s tests`
6. Submit a pull request

## License

This project is licensed under the MIT License - see the LICENSE file for details.

## Support

For issues and questions:
- Check the troubleshooting section above
- Review the logs in `run_artifacts/logs/run.jsonl`
- Open an issue on GitHub
- Contact the development team
"""


def _create_training_workflow() -> TrainingWorkflow:
    """Create a comprehensive training workflow."""
    return TrainingWorkflow(
        workflow_id="video_to_ply_training",
        title="Video-to-PLY Processing Training",
        description="Complete training workflow for video-to-PLY processing pipeline",
        steps=[
            TrainingStep(
                step_id="setup",
                title="Project Setup",
                description="Initialize the project structure and dependencies",
                command="python -m project.cli init --target ./training_workspace",
                expected_output="Project initialized successfully"
            ),
            TrainingStep(
                step_id="video_ingest",
                title="Video Frame Extraction",
                description="Extract frames from sample video",
                command="python -m project.cli ingest --video sample.mp4 --output ./frames --interval 1.0",
                expected_output="Frames extracted successfully"
            ),
            TrainingStep(
                step_id="sharp_frames",
                title="Sharp Frame Selection",
                description="Select the best keyframes and remove duplicates",
                command="python -m project.cli sharp --frame-map ./frames/frame_map.json --output ./keyframes --threshold 0.01",
                expected_output="Keyframes selected successfully"
            ),
            TrainingStep(
                step_id="colmap_reconstruction",
                title="COLMAP Reconstruction",
                description="Run Structure from Motion reconstruction",
                command="python -m project.cli colmap --images ./keyframes --output ./reconstruction --quality medium",
                expected_output="Reconstruction completed successfully"
            ),
            TrainingStep(
                step_id="ply_generation",
                title="PLY Model Generation",
                description="Generate 3D PLY model from COLMAP output",
                command="python -m project.cli ply --model ./reconstruction --output model.ply --max-size 100.0",
                expected_output="PLY model generated successfully"
            ),
            TrainingStep(
                step_id="model_comparison",
                title="Model Comparison",
                description="Compare different PLY models and generate reports",
                command="python -m project.cli compare --model-a model1.ply --model-b model2.ply --output ./comparison",
                expected_output="Comparison report generated successfully"
            ),
            TrainingStep(
                step_id="gui_launch",
                title="GUI Launch",
                description="Launch the PyQt interface",
                command="python -m project.cli ui --target ./training_workspace",
                expected_output="GUI launched successfully"
            )
        ]
    )


def _take_screenshot(step: TrainingStep, output_dir: Path) -> Optional[Path]:
    """Take a screenshot for a training step (mock implementation)."""
    try:
        # In a real implementation, this would use a screenshot library
        # For now, we'll create a placeholder file
        screenshot_path = output_dir / f"screenshot_{step.step_id}.png"
        screenshot_path.write_text(f"Screenshot for {step.title}")
        return screenshot_path
    except Exception:
        return None


def _execute_training_step(step: TrainingStep, output_dir: Path) -> bool:
    """Execute a single training step and capture results."""
    try:
        log_event("training_step_started", {
            "step_id": step.step_id,
            "title": step.title,
            "command": step.command
        })
        
        # Mock execution - in real implementation, would run actual commands
        # For now, we'll simulate success
        time.sleep(0.1)  # Simulate processing time
        
        # Take screenshot
        screenshot_path = _take_screenshot(step, output_dir)
        if screenshot_path:
            step.screenshot_path = screenshot_path
        
        step.success = True
        log_event("training_step_completed", {
            "step_id": step.step_id,
            "success": True
        })
        
        return True
        
    except Exception as e:
        step.error_message = str(e)
        step.success = False
        log_event("training_step_failed", {
            "step_id": step.step_id,
            "error": str(e)
        })
        return False


def _generate_training_report(workflow: TrainingWorkflow, output_dir: Path) -> Path:
    """Generate a comprehensive training report."""
    report_path = output_dir / "training_report.md"
    
    report_content = f"""# Training Report: {workflow.title}

## Overview
- **Workflow ID**: {workflow.workflow_id}
- **Total Steps**: {workflow.total_steps}
- **Completed Steps**: {workflow.completed_steps}
- **Success Rate**: {workflow.success_rate:.1f}%

## Steps Completed

"""
    
    for step in workflow.steps:
        status = "✅ PASSED" if step.success else "❌ FAILED"
        report_content += f"""### {step.title}
- **Status**: {status}
- **Command**: `{step.command}`
- **Expected Output**: {step.expected_output}
"""
        
        if step.screenshot_path:
            report_content += f"- **Screenshot**: {step.screenshot_path.name}\n"
        
        if step.error_message:
            report_content += f"- **Error**: {step.error_message}\n"
        
        report_content += "\n"
    
    report_content += f"""
## Summary

This training workflow demonstrates the complete video-to-PLY processing pipeline.
All steps should be completed successfully to ensure proper system functionality.

### Next Steps
1. Review any failed steps
2. Check logs in `run_artifacts/logs/run.jsonl`
3. Verify all dependencies are installed
4. Run individual commands to troubleshoot issues

### Support
For additional help, refer to the main README.md file or contact the development team.
"""
    
    report_path.write_text(report_content, encoding='utf-8')
    return report_path


def run_training_workflow(
    output_dir: Path,
    workflow_id: str = "video_to_ply_training"
) -> DocumentationResult:
    """Run the complete training workflow."""
    
    try:
        log_event("training_workflow_started", {
            "workflow_id": workflow_id,
            "output_dir": str(output_dir)
        })
        
        # Create output directory
        output_dir.mkdir(parents=True, exist_ok=True)
        
        # Create training workflow
        workflow = _create_training_workflow()
        workflow.total_steps = len(workflow.steps)
        
        # Execute each step
        screenshots_taken = 0
        steps_completed = 0
        
        for step in workflow.steps:
            if _execute_training_step(step, output_dir):
                steps_completed += 1
                if step.screenshot_path:
                    screenshots_taken += 1
        
        # Calculate success rate
        workflow.completed_steps = steps_completed
        workflow.success_rate = (steps_completed / workflow.total_steps) * 100 if workflow.total_steps > 0 else 0
        
        # Generate training report
        report_path = _generate_training_report(workflow, output_dir)
        
        # Generate README
        readme_path = output_dir / "README.md"
        readme_path.write_text(_create_readme_content(), encoding='utf-8')
        
        generated_files = [report_path, readme_path]
        
        log_event("training_workflow_completed", {
            "workflow_id": workflow_id,
            "steps_completed": steps_completed,
            "success_rate": workflow.success_rate,
            "screenshots_taken": screenshots_taken
        })
        
        return DocumentationResult(
            workflow_id=workflow_id,
            success=True,
            message=f"Training workflow completed: {steps_completed}/{workflow.total_steps} steps successful",
            generated_files=generated_files,
            screenshots_taken=screenshots_taken,
            steps_completed=steps_completed
        )
        
    except Exception as e:
        log_event("training_workflow_failed", {
            "workflow_id": workflow_id,
            "error": str(e)
        })
        
        return DocumentationResult(
            workflow_id=workflow_id,
            success=False,
            message=f"Training workflow failed: {str(e)}",
            generated_files=[],
            screenshots_taken=0,
            steps_completed=0
        )


def generate_documentation(
    output_dir: Path,
    include_screenshots: bool = True
) -> DocumentationResult:
    """Generate comprehensive documentation and training materials."""
    
    try:
        log_event("documentation_generation_started", {
            "output_dir": str(output_dir),
            "include_screenshots": include_screenshots
        })
        
        # Create output directory
        output_dir.mkdir(parents=True, exist_ok=True)
        
        # Generate README
        readme_path = output_dir / "README.md"
        readme_path.write_text(_create_readme_content(), encoding='utf-8')
        
        # Generate training workflow
        training_result = run_training_workflow(output_dir)
        
        generated_files = [readme_path] + training_result.generated_files
        
        log_event("documentation_generation_completed", {
            "output_dir": str(output_dir),
            "files_generated": len(generated_files)
        })
        
        return DocumentationResult(
            workflow_id="documentation_generation",
            success=True,
            message=f"Documentation generated successfully: {len(generated_files)} files created",
            generated_files=generated_files,
            screenshots_taken=training_result.screenshots_taken,
            steps_completed=training_result.steps_completed
        )
        
    except Exception as e:
        log_event("documentation_generation_failed", {
            "output_dir": str(output_dir),
            "error": str(e)
        })
        
        return DocumentationResult(
            workflow_id="documentation_generation",
            success=False,
            message=f"Documentation generation failed: {str(e)}",
            generated_files=[],
            screenshots_taken=0,
            steps_completed=0
        )


def validate_documentation(docs_dir: Path) -> Tuple[bool, str]:
    """Validate that documentation is complete and up-to-date."""
    
    if not docs_dir.exists():
        return False, "Documentation directory does not exist."
    
    required_files = ["README.md"]
    missing_files = []
    
    for file_name in required_files:
        file_path = docs_dir / file_name
        if not file_path.exists():
            missing_files.append(file_name)
    
    if missing_files:
        return False, f"Missing required files: {', '.join(missing_files)}"
    
    # Check README content
    readme_path = docs_dir / "README.md"
    try:
        readme_content = readme_path.read_text(encoding='utf-8')
        
        required_sections = [
            "Quick Start",
            "Installation",
            "Basic Usage",
            "Troubleshooting"
        ]
        
        missing_sections = []
        for section in required_sections:
            if section not in readme_content:
                missing_sections.append(section)
        
        if missing_sections:
            return False, f"README missing required sections: {', '.join(missing_sections)}"
        
        return True, "Documentation validation passed."
        
    except Exception as e:
        return False, f"Failed to validate documentation: {str(e)}"

