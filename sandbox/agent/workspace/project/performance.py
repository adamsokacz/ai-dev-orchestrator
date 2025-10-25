"""Performance optimization and monitoring functionality."""

from __future__ import annotations

import gc
import json
import multiprocessing
import os
import struct
import time
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple, Union

try:
    import psutil
    PSUTIL_AVAILABLE = True
except ImportError:
    PSUTIL_AVAILABLE = False
    from unittest.mock import MagicMock
    # Create dummy classes for testing without psutil
    class Process:  # type: ignore[misc]
        def memory_info(self):  # type: ignore[misc]
            return MagicMock(rss=1024*1024*100)  # 100MB
        
        def cpu_percent(self):  # type: ignore[misc]
            return 50.0
    
    def virtual_memory():  # type: ignore[misc]
        return MagicMock(
            total=8*1024*1024*1024,  # 8GB
            available=4*1024*1024*1024,  # 4GB
            percent=50.0
        )
    
    def cpu_count():  # type: ignore[misc]
        return 4
    
    def cpu_percent(interval=None):  # type: ignore[misc]
        return 50.0
    
    def disk_usage(path):  # type: ignore[misc]
        return MagicMock(percent=50.0)
    
    psutil = MagicMock()  # type: ignore[misc]
    psutil.Process = Process
    psutil.virtual_memory = virtual_memory
    psutil.cpu_count = cpu_count
    psutil.cpu_percent = cpu_percent
    psutil.disk_usage = disk_usage

from .logging_util import log_event


@dataclass
class PerformanceMetrics:
    """Performance metrics for a single operation."""
    operation: str
    start_time: float
    end_time: float
    duration: float
    memory_usage_mb: float
    peak_memory_mb: float
    cpu_percent: float
    success: bool
    error_message: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class SystemResources:
    """System resource information."""
    total_memory_mb: float
    available_memory_mb: float
    memory_percent: float
    cpu_count: int
    cpu_percent: float
    disk_usage_percent: float


@dataclass
class PerformanceProfile:
    """Complete performance profile for an operation."""
    operation: str
    total_duration: float
    memory_peak_mb: float
    memory_average_mb: float
    cpu_average_percent: float
    success_rate: float
    metrics: List[PerformanceMetrics]
    recommendations: List[str]


class PerformanceMonitor:
    """Monitor and track performance metrics."""
    
    def __init__(self, max_metrics: int = 1000):
        self.max_metrics = max_metrics
        self.metrics: List[PerformanceMetrics] = []
        self.start_time = time.time()
        self.process = psutil.Process()
    
    def start_operation(self, operation: str, metadata: Optional[Dict[str, Any]] = None) -> str:
        """Start monitoring an operation."""
        operation_id = f"{operation}_{int(time.time() * 1000)}"
        
        # Get initial memory usage
        memory_info = self.process.memory_info()
        memory_mb = memory_info.rss / (1024 * 1024)
        
        metric = PerformanceMetrics(
            operation=operation,
            start_time=time.time(),
            end_time=0.0,
            duration=0.0,
            memory_usage_mb=memory_mb,
            peak_memory_mb=memory_mb,
            cpu_percent=0.0,
            success=False,
            metadata=metadata or {}
        )
        
        self.metrics.append(metric)
        
        # Trim metrics if we exceed max
        if len(self.metrics) > self.max_metrics:
            self.metrics = self.metrics[-self.max_metrics:]
        
        return operation_id
    
    def end_operation(self, operation_id: str, success: bool = True, error_message: Optional[str] = None) -> PerformanceMetrics:
        """End monitoring an operation."""
        # Find the metric by operation name and start time
        metric = None
        for m in reversed(self.metrics):
            if m.operation in operation_id and m.end_time == 0.0:
                metric = m
                break
        
        if not metric:
            # Create a new metric if not found
            metric = PerformanceMetrics(
                operation=operation_id,
                start_time=time.time(),
                end_time=time.time(),
                duration=0.0,
                memory_usage_mb=0.0,
                peak_memory_mb=0.0,
                cpu_percent=0.0,
                success=success,
                error_message=error_message
            )
            self.metrics.append(metric)
        
        # Update metric
        metric.end_time = time.time()
        metric.duration = metric.end_time - metric.start_time
        metric.success = success
        metric.error_message = error_message
        
        # Get final memory usage
        memory_info = self.process.memory_info()
        metric.memory_usage_mb = memory_info.rss / (1024 * 1024)
        metric.peak_memory_mb = max(metric.memory_usage_mb, metric.peak_memory_mb)
        
        # Get CPU usage
        metric.cpu_percent = self.process.cpu_percent()
        
        return metric
    
    def get_system_resources(self) -> SystemResources:
        """Get current system resource usage."""
        memory = psutil.virtual_memory()
        cpu_percent = psutil.cpu_percent(interval=0.1)
        disk_usage = psutil.disk_usage('/')
        
        return SystemResources(
            total_memory_mb=memory.total / (1024 * 1024),
            available_memory_mb=memory.available / (1024 * 1024),
            memory_percent=memory.percent,
            cpu_count=psutil.cpu_count(),
            cpu_percent=cpu_percent,
            disk_usage_percent=disk_usage.percent
        )
    
    def get_performance_profile(self, operation: str) -> PerformanceProfile:
        """Get performance profile for a specific operation."""
        operation_metrics = [m for m in self.metrics if operation in m.operation]
        
        if not operation_metrics:
            return PerformanceProfile(
                operation=operation,
                total_duration=0.0,
                memory_peak_mb=0.0,
                memory_average_mb=0.0,
                cpu_average_percent=0.0,
                success_rate=0.0,
                metrics=[],
                recommendations=[]
            )
        
        total_duration = sum(m.duration for m in operation_metrics)
        memory_peak = max(m.peak_memory_mb for m in operation_metrics)
        memory_average = sum(m.memory_usage_mb for m in operation_metrics) / len(operation_metrics)
        cpu_average = sum(m.cpu_percent for m in operation_metrics) / len(operation_metrics)
        success_rate = sum(1 for m in operation_metrics if m.success) / len(operation_metrics)
        
        # Generate recommendations
        recommendations = []
        if memory_peak > 1000:  # > 1GB
            recommendations.append("Consider reducing memory usage - peak memory exceeds 1GB")
        if cpu_average > 80:
            recommendations.append("High CPU usage detected - consider optimization")
        if success_rate < 0.9:
            recommendations.append("Low success rate - investigate error causes")
        if total_duration > 300:  # > 5 minutes
            recommendations.append("Long processing time - consider parallelization")
        
        return PerformanceProfile(
            operation=operation,
            total_duration=total_duration,
            memory_peak_mb=memory_peak,
            memory_average_mb=memory_average,
            cpu_average_percent=cpu_average,
            success_rate=success_rate,
            metrics=operation_metrics,
            recommendations=recommendations
        )
    
    def optimize_memory_usage(self) -> Dict[str, Any]:
        """Optimize memory usage by cleaning up resources."""
        # Force garbage collection
        collected = gc.collect()
        
        # Get memory info before and after
        memory_before = self.process.memory_info().rss / (1024 * 1024)
        
        # Additional cleanup
        gc.set_threshold(700, 10, 10)  # More aggressive garbage collection
        
        memory_after = self.process.memory_info().rss / (1024 * 1024)
        memory_freed = memory_before - memory_after
        
        log_event("memory_optimization", {
            "memory_before_mb": memory_before,
            "memory_after_mb": memory_after,
            "memory_freed_mb": memory_freed,
            "garbage_collected": collected
        })
        
        return {
            "memory_before_mb": memory_before,
            "memory_after_mb": memory_after,
            "memory_freed_mb": memory_freed,
            "garbage_collected": collected
        }


class OptimizedVideoProcessor:
    """Optimized video processing with parallel frame extraction."""
    
    def __init__(self, max_workers: Optional[int] = None):
        self.max_workers = max_workers or min(multiprocessing.cpu_count(), 4)
        self.monitor = PerformanceMonitor()
    
    def extract_frames_parallel(
        self,
        video_path: Path,
        output_dir: Path,
        frame_interval: float = 1.0,
        chunk_size: int = 10
    ) -> List[Path]:
        """Extract frames in parallel for better performance."""
        operation_id = self.monitor.start_operation("parallel_frame_extraction", {
            "video_path": str(video_path),
            "frame_interval": frame_interval,
            "chunk_size": chunk_size
        })
        
        try:
            # First, get video duration to calculate total frames
            import subprocess
            cmd = [
                "ffprobe", "-v", "quiet", "-print_format", "json",
                "-show_format", str(video_path)
            ]
            result = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
            
            if result.returncode != 0:
                raise RuntimeError(f"Failed to get video info: {result.stderr}")
            
            video_info = json.loads(result.stdout)
            duration = float(video_info["format"]["duration"])
            total_frames = int(duration / frame_interval)
            
            # Create frame extraction tasks
            tasks = []
            for i in range(0, total_frames, chunk_size):
                start_time = i * frame_interval
                end_time = min((i + chunk_size) * frame_interval, duration)
                tasks.append((start_time, end_time, i // chunk_size))
            
            # Extract frames in parallel
            output_dir.mkdir(parents=True, exist_ok=True)
            frame_paths = []
            
            with ThreadPoolExecutor(max_workers=self.max_workers) as executor:
                futures = []
                for start_time, end_time, chunk_id in tasks:
                    future = executor.submit(
                        self._extract_frame_chunk,
                        video_path, output_dir, start_time, end_time, chunk_id
                    )
                    futures.append(future)
                
                # Collect results
                for future in futures:
                    chunk_frames = future.result()
                    frame_paths.extend(chunk_frames)
            
            # Sort frames by timestamp
            frame_paths.sort(key=lambda p: float(p.stem.split('_')[-1]))
            
            self.monitor.end_operation(operation_id, success=True)
            return frame_paths
            
        except Exception as e:
            self.monitor.end_operation(operation_id, success=False, error_message=str(e))
            raise
    
    def _extract_frame_chunk(
        self,
        video_path: Path,
        output_dir: Path,
        start_time: float,
        end_time: float,
        chunk_id: int
    ) -> List[Path]:
        """Extract a chunk of frames from video."""
        import subprocess
        
        chunk_dir = output_dir / f"chunk_{chunk_id}"
        chunk_dir.mkdir(exist_ok=True)
        
        cmd = [
            "ffmpeg", "-i", str(video_path),
            "-ss", str(start_time),
            "-t", str(end_time - start_time),
            "-vf", "fps=1/1.0",  # 1 frame per second
            str(chunk_dir / "frame_%06d.png"),
            "-y"
        ]
        
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
        
        if result.returncode != 0:
            raise RuntimeError(f"Frame extraction failed: {result.stderr}")
        
        # Return frame paths
        frame_files = sorted(chunk_dir.glob("frame_*.png"))
        return frame_files


class OptimizedImageProcessor:
    """Optimized image processing with batch operations."""
    
    def __init__(self, batch_size: int = 10):
        self.batch_size = batch_size
        self.monitor = PerformanceMonitor()
    
    def process_images_batch(
        self,
        image_paths: List[Path],
        output_dir: Path,
        operation: str = "analyze"
    ) -> List[Dict[str, Any]]:
        """Process images in batches for better memory efficiency."""
        operation_id = self.monitor.start_operation("batch_image_processing", {
            "image_count": len(image_paths),
            "batch_size": self.batch_size,
            "operation": operation
        })
        
        try:
            results = []
            
            # Process images in batches
            for i in range(0, len(image_paths), self.batch_size):
                batch = image_paths[i:i + self.batch_size]
                batch_results = self._process_image_batch(batch, output_dir, operation)
                results.extend(batch_results)
                
                # Optimize memory after each batch
                self.monitor.optimize_memory_usage()
            
            self.monitor.end_operation(operation_id, success=True)
            return results
            
        except Exception as e:
            self.monitor.end_operation(operation_id, success=False, error_message=str(e))
            raise
    
    def _process_image_batch(
        self,
        image_paths: List[Path],
        output_dir: Path,
        operation: str
    ) -> List[Dict[str, Any]]:
        """Process a batch of images."""
        results = []
        
        for image_path in image_paths:
            try:
                if operation == "analyze":
                    result = self._analyze_image(image_path)
                elif operation == "resize":
                    result = self._resize_image(image_path, output_dir)
                else:
                    result = {"error": f"Unknown operation: {operation}"}
                
                results.append(result)
                
            except Exception as e:
                results.append({"error": str(e), "path": str(image_path)})
        
        return results
    
    def _analyze_image(self, image_path: Path) -> Dict[str, Any]:
        """Analyze a single image for sharpness, brightness, contrast."""
        try:
            from PIL import Image, ImageStat
            import numpy as np
            
            with Image.open(image_path) as img:
                # Convert to grayscale for analysis
                img_gray = img.convert('L')
                
                # Calculate sharpness using Laplacian variance
                img_array = np.array(img_gray)
                laplacian = np.array([[0, -1, 0], [-1, 4, -1], [0, -1, 0]])
                filtered = np.abs(np.convolve(img_array.flatten(), laplacian.flatten(), mode='valid'))
                sharpness = float(np.var(filtered))
                
                # Calculate brightness and contrast
                stat = ImageStat.new(img)
                brightness = float(stat.mean[0]) if stat.mean else 0.0
                contrast = float(stat.stddev[0]) if stat.stddev else 0.0
                
                return {
                    "path": str(image_path),
                    "sharpness": sharpness,
                    "brightness": brightness,
                    "contrast": contrast,
                    "success": True
                }
                
        except Exception as e:
            return {
                "path": str(image_path),
                "error": str(e),
                "success": False
            }
    
    def _resize_image(self, image_path: Path, output_dir: Path) -> Dict[str, Any]:
        """Resize image for optimization."""
        try:
            from PIL import Image
            
            with Image.open(image_path) as img:
                # Resize to max 1920x1080 while maintaining aspect ratio
                img.thumbnail((1920, 1080), Image.Resampling.LANCZOS)
                
                output_path = output_dir / f"optimized_{image_path.name}"
                img.save(output_path, optimize=True, quality=85)
                
                return {
                    "path": str(image_path),
                    "output_path": str(output_path),
                    "success": True
                }
                
        except Exception as e:
            return {
                "path": str(image_path),
                "error": str(e),
                "success": False
            }


class OptimizedPLYGenerator:
    """Optimized PLY generation with streaming and compression."""
    
    def __init__(self):
        self.monitor = PerformanceMonitor()
    
    def generate_ply_streaming(
        self,
        model_path: Path,
        output_path: Path,
        max_size_mb: float = 100.0,
        compression: bool = True
    ) -> Dict[str, Any]:
        """Generate PLY file with streaming and compression."""
        operation_id = self.monitor.start_operation("streaming_ply_generation", {
            "model_path": str(model_path),
            "max_size_mb": max_size_mb,
            "compression": compression
        })
        
        try:
            # Parse COLMAP model files
            points3d = self._parse_points3d_streaming(model_path / "points3D.bin")
            
            if not points3d:
                raise RuntimeError("No 3D points found in COLMAP model")
            
            # Generate PLY with streaming
            vertex_count = 0
            file_size_bytes = 0
            max_size_bytes = max_size_mb * 1024 * 1024
            
            output_path.parent.mkdir(parents=True, exist_ok=True)
            
            with output_path.open('w') as f:
                # Write header
                header = self._generate_ply_header(len(points3d))
                f.write(header)
                header_size = len(header.encode('utf-8'))
                file_size_bytes += header_size
                
                # Write vertices in streaming fashion
                for point_id, point_data in points3d.items():
                    if file_size_bytes > max_size_bytes:
                        break
                    
                    x, y, z = point_data['xyz']
                    r, g, b = point_data['rgb']
                    vertex_line = f"{x:.6f} {y:.6f} {z:.6f} {r} {g} {b}\n"
                    f.write(vertex_line)
                    vertex_count += 1
                    file_size_bytes += len(vertex_line.encode('utf-8'))
            
            # Compress if requested and file is large
            if compression and file_size_bytes > 10 * 1024 * 1024:  # > 10MB
                compressed_path = output_path.with_suffix('.ply.gz')
                import gzip
                with open(output_path, 'rb') as f_in:
                    with gzip.open(compressed_path, 'wb') as f_out:
                        f_out.writelines(f_in)
                output_path.unlink()  # Remove original
                output_path = compressed_path
            
            self.monitor.end_operation(operation_id, success=True)
            
            return {
                "output_path": str(output_path),
                "vertex_count": vertex_count,
                "file_size_bytes": file_size_bytes,
                "file_size_mb": file_size_bytes / (1024 * 1024),
                "success": True
            }
            
        except Exception as e:
            self.monitor.end_operation(operation_id, success=False, error_message=str(e))
            raise
    
    def _parse_points3d_streaming(self, points3d_file: Path) -> Dict[int, Dict]:
        """Parse COLMAP points3D.bin file with streaming."""
        points3d = {}
        
        if not points3d_file.exists():
            return points3d
        
        try:
            with points3d_file.open('rb') as f:
                # Read number of 3D points
                num_points3d = struct.unpack('<Q', f.read(8))[0]
                
                # Process in chunks to manage memory
                chunk_size = 1000
                for i in range(0, num_points3d, chunk_size):
                    chunk_points = self._parse_points3d_chunk(f, min(chunk_size, num_points3d - i))
                    points3d.update(chunk_points)
                    
                    # Force garbage collection after each chunk
                    if i % (chunk_size * 10) == 0:
                        gc.collect()
        
        except Exception as e:
            log_event("points3d_parse_error", {
                "points3d_file": str(points3d_file),
                "error": str(e)
            })
        
        return points3d
    
    def _parse_points3d_chunk(self, f, chunk_size: int) -> Dict[int, Dict]:
        """Parse a chunk of 3D points."""
        import struct
        points3d = {}
        
        for _ in range(chunk_size):
            try:
                # Read point ID
                point_id = struct.unpack('<I', f.read(4))[0]
                
                # Read XYZ coordinates
                x, y, z = struct.unpack('<3d', f.read(24))
                
                # Read RGB color
                r, g, b = struct.unpack('<3B', f.read(3))
                
                # Read error
                error = struct.unpack('<d', f.read(8))[0]
                
                # Read number of track elements
                track_length = struct.unpack('<Q', f.read(8))[0]
                
                # Skip track elements
                f.read(track_length * 8)
                
                points3d[point_id] = {
                    'xyz': [x, y, z],
                    'rgb': [r, g, b],
                    'error': error
                }
                
            except struct.error:
                break  # End of file
        
        return points3d
    
    def _generate_ply_header(self, vertex_count: int) -> str:
        """Generate PLY file header."""
        header_lines = [
            "ply",
            "format ascii 1.0",
            f"element vertex {vertex_count}",
            "property float x",
            "property float y", 
            "property float z",
            "property uchar red",
            "property uchar green",
            "property uchar blue",
            "end_header"
        ]
        
        return "\n".join(header_lines) + "\n"


def get_performance_recommendations() -> List[str]:
    """Get performance optimization recommendations."""
    recommendations = []
    
    # Check system resources
    memory = psutil.virtual_memory()
    cpu_count = psutil.cpu_count()
    
    if memory.percent > 80:
        recommendations.append("High memory usage detected - consider reducing batch sizes")
    
    if cpu_count < 4:
        recommendations.append("Limited CPU cores - consider reducing parallelization")
    
    # Check disk space
    disk_usage = psutil.disk_usage('/')
    if disk_usage.percent > 90:
        recommendations.append("Low disk space - consider cleanup or compression")
    
    return recommendations


def optimize_system_performance() -> Dict[str, Any]:
    """Optimize system performance settings."""
    optimizations = {}
    
    # Set process priority
    try:
        import os
        if hasattr(os, 'nice'):
            os.nice(-5)  # Higher priority
            optimizations['process_priority'] = 'increased'
    except:
        pass
    
    # Optimize garbage collection
    gc.set_threshold(700, 10, 10)
    optimizations['garbage_collection'] = 'optimized'
    
    # Set environment variables for better performance
    os.environ['PYTHONHASHSEED'] = '0'
    os.environ['PYTHONUNBUFFERED'] = '1'
    optimizations['environment'] = 'optimized'
    
    return optimizations


# Global performance monitor instance
_global_monitor = PerformanceMonitor()


def get_global_monitor() -> PerformanceMonitor:
    """Get the global performance monitor instance."""
    return _global_monitor


def log_performance_metrics(operation: str, duration: float, memory_mb: float, success: bool) -> None:
    """Log performance metrics to the global monitor."""
    operation_id = _global_monitor.start_operation(operation)
    _global_monitor.end_operation(operation_id, success=success)
    
    log_event("performance_metrics", {
        "operation": operation,
        "duration": duration,
        "memory_mb": memory_mb,
        "success": success
    })
