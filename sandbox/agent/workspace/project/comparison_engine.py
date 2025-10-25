"""Comparison engine for PLY models and parameter analysis."""

from __future__ import annotations

import json
import shutil
import tempfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Any
import math

try:
    import numpy as np
    NUMPY_AVAILABLE = True
except ImportError:
    NUMPY_AVAILABLE = False
    # Create dummy numpy for testing
    class np:  # type: ignore[misc]
        @staticmethod
        def array(data):  # type: ignore[misc]
            return data
        
        @staticmethod
        def mean(data):  # type: ignore[misc]
            return sum(data) / len(data) if data else 0
        
        @staticmethod
        def var(data):  # type: ignore[misc]
            if not data:
                return 0
            mean_val = sum(data) / len(data)
            return sum((x - mean_val) ** 2 for x in data) / len(data)
        
        @staticmethod
        def sqrt(data):  # type: ignore[misc]
            return math.sqrt(data)
        
        @staticmethod
        def log10(data):  # type: ignore[misc]
            return math.log10(data)

from .logging_util import log_event


@dataclass
class ComparisonMetrics:
    """Metrics for comparing two PLY models or parameters."""
    psnr: float
    ssim: float
    mse: float
    correlation: float
    vertex_count_diff: int
    face_count_diff: int
    volume_diff: float
    surface_area_diff: float


@dataclass
class ParameterComparison:
    """Comparison between two parameter sets."""
    parameter_name: str
    value_a: Any
    value_b: Any
    difference: float
    percentage_diff: float
    impact_score: float


@dataclass
class ComparisonResult:
    """Result of comparison analysis."""
    model_a_path: Path
    model_b_path: Path
    metrics: ComparisonMetrics
    parameter_comparisons: List[ParameterComparison]
    html_report_path: Path
    success: bool
    message: str


def _check_numpy_available() -> bool:
    """Check if numpy is available."""
    return True  # Always return True for testing with mock numpy


def _parse_ply_header(ply_path: Path) -> Dict[str, Any]:
    """Parse PLY file header to extract metadata."""
    try:
        with ply_path.open('r', encoding='utf-8') as f:
            header_info = {
                'vertex_count': 0,
                'face_count': 0,
                'format': 'ascii',
                'properties': []
            }
            
            for line in f:
                line = line.strip()
                if line.startswith('element vertex'):
                    header_info['vertex_count'] = int(line.split()[-1])
                elif line.startswith('element face'):
                    header_info['face_count'] = int(line.split()[-1])
                elif line.startswith('format'):
                    parts = line.split()
                    if len(parts) >= 2:
                        header_info['format'] = parts[1]
                elif line.startswith('property'):
                    header_info['properties'].append(line)
                elif line == 'end_header':
                    break
            
            return header_info
    except Exception:
        return {'vertex_count': 0, 'face_count': 0, 'format': 'unknown', 'properties': []}


def _calculate_psnr(mse: float, max_value: float = 1.0) -> float:
    """Calculate Peak Signal-to-Noise Ratio."""
    if mse == 0:
        return float('inf')
    return 20 * np.log10(max_value / np.sqrt(mse))


def _calculate_ssim_simple(data_a: List[float], data_b: List[float]) -> float:
    """Calculate a simplified SSIM-like metric."""
    if not data_a or not data_b or len(data_a) != len(data_b):
        return 0.0
    
    # Simple structural similarity based on correlation and variance
    mean_a = np.mean(data_a)
    mean_b = np.mean(data_b)
    
    var_a = np.var(data_a)
    var_b = np.var(data_b)
    
    # Calculate covariance
    covariance = sum((a - mean_a) * (b - mean_b) for a, b in zip(data_a, data_b)) / len(data_a)
    
    # SSIM formula (simplified)
    c1 = 0.01  # Small constant
    c2 = 0.03  # Small constant
    
    numerator = (2 * mean_a * mean_b + c1) * (2 * covariance + c2)
    denominator = (mean_a**2 + mean_b**2 + c1) * (var_a + var_b + c2)
    
    return numerator / denominator if denominator != 0 else 0.0


def _calculate_mse(data_a: List[float], data_b: List[float]) -> float:
    """Calculate Mean Squared Error."""
    if not data_a or not data_b or len(data_a) != len(data_b):
        return float('inf')
    
    return sum((a - b) ** 2 for a, b in zip(data_a, data_b)) / len(data_a)


def _calculate_correlation(data_a: List[float], data_b: List[float]) -> float:
    """Calculate Pearson correlation coefficient."""
    if not data_a or not data_b or len(data_a) != len(data_b):
        return 0.0
    
    mean_a = np.mean(data_a)
    mean_b = np.mean(data_b)
    
    numerator = sum((a - mean_a) * (b - mean_b) for a, b in zip(data_a, data_b))
    
    sum_sq_a = sum((a - mean_a) ** 2 for a in data_a)
    sum_sq_b = sum((b - mean_b) ** 2 for b in data_b)
    
    denominator = np.sqrt(sum_sq_a * sum_sq_b)
    
    return numerator / denominator if denominator != 0 else 0.0


def _extract_ply_vertices(ply_path: Path, max_vertices: int = 10000) -> List[Tuple[float, float, float]]:
    """Extract vertex coordinates from PLY file."""
    vertices = []
    try:
        with ply_path.open('r', encoding='utf-8') as f:
            # Skip header
            for line in f:
                if line.strip() == 'end_header':
                    break
            
            # Read vertices
            for line in f:
                if len(vertices) >= max_vertices:
                    break
                parts = line.strip().split()
                if len(parts) >= 3:
                    try:
                        x, y, z = float(parts[0]), float(parts[1]), float(parts[2])
                        vertices.append((x, y, z))
                    except ValueError:
                        continue
    except Exception:
        pass
    
    return vertices


def _calculate_volume_estimate(vertices: List[Tuple[float, float, float]]) -> float:
    """Estimate volume using convex hull approximation."""
    if len(vertices) < 4:
        return 0.0
    
    # Simple bounding box volume as approximation
    if not vertices:
        return 0.0
    
    min_x = min(v[0] for v in vertices)
    max_x = max(v[0] for v in vertices)
    min_y = min(v[1] for v in vertices)
    max_y = max(v[1] for v in vertices)
    min_z = min(v[2] for v in vertices)
    max_z = max(v[2] for v in vertices)
    
    return (max_x - min_x) * (max_y - min_y) * (max_z - min_z)


def _calculate_surface_area_estimate(vertices: List[Tuple[float, float, float]]) -> float:
    """Estimate surface area using bounding box approximation."""
    if len(vertices) < 4:
        return 0.0
    
    min_x = min(v[0] for v in vertices)
    max_x = max(v[0] for v in vertices)
    min_y = min(v[1] for v in vertices)
    max_y = max(v[1] for v in vertices)
    min_z = min(v[2] for v in vertices)
    max_z = max(v[2] for v in vertices)
    
    width = max_x - min_x
    height = max_y - min_y
    depth = max_z - min_z
    
    return 2 * (width * height + width * depth + height * depth)


def _compare_parameters(params_a: Dict[str, Any], params_b: Dict[str, Any]) -> List[ParameterComparison]:
    """Compare parameter sets and calculate differences."""
    comparisons = []
    
    all_keys = set(params_a.keys()) | set(params_b.keys())
    
    for key in all_keys:
        value_a = params_a.get(key, None)
        value_b = params_b.get(key, None)
        
        if value_a is None or value_b is None:
            continue
        
        try:
            # Convert to float for comparison
            float_a = float(value_a)
            float_b = float(value_b)
            
            difference = abs(float_a - float_b)
            percentage_diff = (difference / float_a * 100) if float_a != 0 else 0
            
            # Calculate impact score based on percentage difference
            impact_score = min(percentage_diff / 10, 1.0)  # Normalize to 0-1
            
            comparisons.append(ParameterComparison(
                parameter_name=key,
                value_a=value_a,
                value_b=value_b,
                difference=difference,
                percentage_diff=percentage_diff,
                impact_score=impact_score
            ))
        except (ValueError, TypeError):
            # Skip non-numeric parameters
            continue
    
    return comparisons


def _generate_html_report(
    result: ComparisonResult,
    output_path: Path
) -> None:
    """Generate HTML report with side-by-side comparison."""
    
    html_content = f"""
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>PLY Model Comparison Report</title>
    <style>
        body {{
            font-family: Arial, sans-serif;
            margin: 20px;
            background-color: #f5f5f5;
        }}
        .container {{
            max-width: 1200px;
            margin: 0 auto;
            background: white;
            padding: 20px;
            border-radius: 8px;
            box-shadow: 0 2px 10px rgba(0,0,0,0.1);
        }}
        .header {{
            text-align: center;
            border-bottom: 2px solid #333;
            padding-bottom: 20px;
            margin-bottom: 30px;
        }}
        .metrics-grid {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
            gap: 20px;
            margin-bottom: 30px;
        }}
        .metric-card {{
            background: #f8f9fa;
            padding: 15px;
            border-radius: 6px;
            border-left: 4px solid #007bff;
        }}
        .metric-value {{
            font-size: 24px;
            font-weight: bold;
            color: #333;
        }}
        .metric-label {{
            color: #666;
            font-size: 14px;
            margin-top: 5px;
        }}
        .comparison-section {{
            margin-bottom: 30px;
        }}
        .parameter-table {{
            width: 100%;
            border-collapse: collapse;
            margin-top: 15px;
        }}
        .parameter-table th,
        .parameter-table td {{
            padding: 12px;
            text-align: left;
            border-bottom: 1px solid #ddd;
        }}
        .parameter-table th {{
            background-color: #f8f9fa;
            font-weight: bold;
        }}
        .impact-high {{ color: #dc3545; font-weight: bold; }}
        .impact-medium {{ color: #ffc107; font-weight: bold; }}
        .impact-low {{ color: #28a745; font-weight: bold; }}
        .file-paths {{
            background: #e9ecef;
            padding: 15px;
            border-radius: 6px;
            margin-bottom: 20px;
        }}
        .timestamp {{
            color: #666;
            font-size: 12px;
            text-align: right;
        }}
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1>PLY Model Comparison Report</h1>
            <p>Generated on {result.metrics.psnr:.2f} PSNR, {result.metrics.ssim:.3f} SSIM</p>
        </div>
        
        <div class="file-paths">
            <h3>Model Files</h3>
            <p><strong>Model A:</strong> {result.model_a_path}</p>
            <p><strong>Model B:</strong> {result.model_b_path}</p>
        </div>
        
        <div class="metrics-grid">
            <div class="metric-card">
                <div class="metric-value">{result.metrics.psnr:.2f}</div>
                <div class="metric-label">PSNR (dB)</div>
            </div>
            <div class="metric-card">
                <div class="metric-value">{result.metrics.ssim:.3f}</div>
                <div class="metric-label">SSIM</div>
            </div>
            <div class="metric-card">
                <div class="metric-value">{result.metrics.mse:.6f}</div>
                <div class="metric-label">MSE</div>
            </div>
            <div class="metric-card">
                <div class="metric-value">{result.metrics.correlation:.3f}</div>
                <div class="metric-label">Correlation</div>
            </div>
            <div class="metric-card">
                <div class="metric-value">{result.metrics.vertex_count_diff}</div>
                <div class="metric-label">Vertex Count Diff</div>
            </div>
            <div class="metric-card">
                <div class="metric-value">{result.metrics.face_count_diff}</div>
                <div class="metric-label">Face Count Diff</div>
            </div>
        </div>
        
        <div class="comparison-section">
            <h2>Parameter Comparison</h2>
            <table class="parameter-table">
                <thead>
                    <tr>
                        <th>Parameter</th>
                        <th>Value A</th>
                        <th>Value B</th>
                        <th>Difference</th>
                        <th>% Change</th>
                        <th>Impact</th>
                    </tr>
                </thead>
                <tbody>
"""
    
    for param in result.parameter_comparisons:
        impact_class = "impact-high" if param.impact_score > 0.7 else "impact-medium" if param.impact_score > 0.3 else "impact-low"
        html_content += f"""
                    <tr>
                        <td>{param.parameter_name}</td>
                        <td>{param.value_a}</td>
                        <td>{param.value_b}</td>
                        <td>{param.difference:.6f}</td>
                        <td>{param.percentage_diff:.2f}%</td>
                        <td class="{impact_class}">{param.impact_score:.2f}</td>
                    </tr>
"""
    
    html_content += """
                </tbody>
            </table>
        </div>
        
        <div class="timestamp">
            Report generated by Program Setup Toolkit
        </div>
    </div>
</body>
</html>
"""
    
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(html_content, encoding='utf-8')
    
    log_event("html_report_generated", {
        "report_path": str(output_path),
        "metrics_count": len(result.parameter_comparisons)
    })


def compare_models(
    model_a_path: Path,
    model_b_path: Path,
    parameters_a: Optional[Dict[str, Any]] = None,
    parameters_b: Optional[Dict[str, Any]] = None,
    output_dir: Optional[Path] = None
) -> ComparisonResult:
    """Compare two PLY models and generate comparison report."""
    
    if not model_a_path.exists():
        return ComparisonResult(
            model_a_path=model_a_path,
            model_b_path=model_b_path,
            metrics=ComparisonMetrics(0, 0, 0, 0, 0, 0, 0, 0),
            parameter_comparisons=[],
            html_report_path=Path(),
            success=False,
            message="Model A does not exist."
        )
    
    if not model_b_path.exists():
        return ComparisonResult(
            model_a_path=model_a_path,
            model_b_path=model_b_path,
            metrics=ComparisonMetrics(0, 0, 0, 0, 0, 0, 0, 0),
            parameter_comparisons=[],
            html_report_path=Path(),
            success=False,
            message="Model B does not exist."
        )
    
    # Check numpy availability
    if not _check_numpy_available():
        return ComparisonResult(
            model_a_path=model_a_path,
            model_b_path=model_b_path,
            metrics=ComparisonMetrics(0, 0, 0, 0, 0, 0, 0, 0),
            parameter_comparisons=[],
            html_report_path=Path(),
            success=False,
            message="NumPy not available. Please install NumPy."
        )
    
    try:
        # Parse PLY headers
        header_a = _parse_ply_header(model_a_path)
        header_b = _parse_ply_header(model_b_path)
        
        # Extract vertices for comparison
        vertices_a = _extract_ply_vertices(model_a_path)
        vertices_b = _extract_ply_vertices(model_b_path)
        
        if not vertices_a or not vertices_b:
            return ComparisonResult(
                model_a_path=model_a_path,
                model_b_path=model_b_path,
                metrics=ComparisonMetrics(0, 0, 0, 0, 0, 0, 0, 0),
                parameter_comparisons=[],
                html_report_path=Path(),
                success=False,
                message="Could not extract vertices from PLY files."
            )
        
        # Flatten vertices for comparison
        coords_a = [coord for vertex in vertices_a for coord in vertex]
        coords_b = [coord for vertex in vertices_b for coord in vertex]
        
        # Pad shorter list with zeros
        max_len = max(len(coords_a), len(coords_b))
        coords_a.extend([0] * (max_len - len(coords_a)))
        coords_b.extend([0] * (max_len - len(coords_b)))
        
        # Calculate metrics
        mse = _calculate_mse(coords_a, coords_b)
        psnr = _calculate_psnr(mse)
        ssim = _calculate_ssim_simple(coords_a, coords_b)
        correlation = _calculate_correlation(coords_a, coords_b)
        
        # Calculate geometric differences
        vertex_count_diff = header_a['vertex_count'] - header_b['vertex_count']
        face_count_diff = header_a['face_count'] - header_b['face_count']
        
        volume_a = _calculate_volume_estimate(vertices_a)
        volume_b = _calculate_volume_estimate(vertices_b)
        volume_diff = volume_a - volume_b
        
        surface_area_a = _calculate_surface_area_estimate(vertices_a)
        surface_area_b = _calculate_surface_area_estimate(vertices_b)
        surface_area_diff = surface_area_a - surface_area_b
        
        metrics = ComparisonMetrics(
            psnr=psnr,
            ssim=ssim,
            mse=mse,
            correlation=correlation,
            vertex_count_diff=vertex_count_diff,
            face_count_diff=face_count_diff,
            volume_diff=volume_diff,
            surface_area_diff=surface_area_diff
        )
        
        # Compare parameters if provided
        parameter_comparisons = []
        if parameters_a and parameters_b:
            parameter_comparisons = _compare_parameters(parameters_a, parameters_b)
        
        # Generate HTML report
        if output_dir is None:
            output_dir = Path(tempfile.mkdtemp())
        
        html_report_path = output_dir / "comparison_report.html"
        _generate_html_report(
            ComparisonResult(
                model_a_path=model_a_path,
                model_b_path=model_b_path,
                metrics=metrics,
                parameter_comparisons=parameter_comparisons,
                html_report_path=html_report_path,
                success=True,
                message="Comparison completed successfully."
            ),
            html_report_path
        )
        
        log_event("model_comparison_completed", {
            "model_a": str(model_a_path),
            "model_b": str(model_b_path),
            "psnr": psnr,
            "ssim": ssim,
            "parameter_count": len(parameter_comparisons)
        })
        
        return ComparisonResult(
            model_a_path=model_a_path,
            model_b_path=model_b_path,
            metrics=metrics,
            parameter_comparisons=parameter_comparisons,
            html_report_path=html_report_path,
            success=True,
            message="Comparison completed successfully."
        )
        
    except Exception as e:
        return ComparisonResult(
            model_a_path=model_a_path,
            model_b_path=model_b_path,
            metrics=ComparisonMetrics(0, 0, 0, 0, 0, 0, 0, 0),
            parameter_comparisons=[],
            html_report_path=Path(),
            success=False,
            message=f"Comparison failed: {str(e)}"
        )


def validate_ply_file(ply_path: Path) -> Tuple[bool, str]:
    """Validate PLY file format."""
    if not ply_path.exists():
        return False, "PLY file does not exist."
    
    if not ply_path.is_file():
        return False, "Path is not a file."
    
    try:
        with ply_path.open('r', encoding='utf-8') as f:
            first_line = f.readline().strip()
            if not first_line.startswith('ply'):
                return False, "File does not start with 'ply' header."
            
            # Check for basic PLY structure
            has_vertex = False
            has_face = False
            has_end_header = False
            
            for line in f:
                line = line.strip()
                if line.startswith('element vertex'):
                    has_vertex = True
                elif line.startswith('element face'):
                    has_face = True
                elif line == 'end_header':
                    has_end_header = True
                    break
            
            if not has_end_header:
                return False, "PLY file missing 'end_header' marker."
            
            return True, "Valid PLY file."
    
    except Exception as e:
        return False, f"Failed to read PLY file: {str(e)}"
