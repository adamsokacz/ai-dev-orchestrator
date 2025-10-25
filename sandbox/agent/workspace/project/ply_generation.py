"""PLY generation from COLMAP reconstruction for the video-to-PLY processing pipeline."""

from __future__ import annotations

import json
import math
import struct
import tempfile
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Any, Union
import numpy as np

from .logging_util import log_event


class PLYFormat(Enum):
    """PLY file formats."""
    ASCII = "ascii"
    BINARY_LITTLE_ENDIAN = "binary_little_endian"
    BINARY_BIG_ENDIAN = "binary_big_endian"


class MeshQuality(Enum):
    """Mesh quality levels."""
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    ULTRA = "ultra"


@dataclass
class PLYHeader:
    """PLY file header information."""
    format: PLYFormat
    vertex_count: int
    face_count: int
    properties: List[str] = field(default_factory=list)
    comments: List[str] = field(default_factory=list)


@dataclass
class PLYVertex:
    """PLY vertex data."""
    x: float
    y: float
    z: float
    r: int = 255
    g: int = 255
    b: int = 255
    a: int = 255
    nx: float = 0.0
    ny: float = 0.0
    nz: float = 0.0


@dataclass
class PLYFace:
    """PLY face data."""
    vertex_indices: List[int]
    r: int = 255
    g: int = 255
    b: int = 255
    a: int = 255


@dataclass
class PLYGenerationResult:
    """Result of PLY generation."""
    success: bool
    message: str
    output_path: Optional[Path] = None
    vertex_count: int = 0
    face_count: int = 0
    file_size_bytes: int = 0
    generation_time_seconds: float = 0.0
    quality_metrics: Dict[str, Any] = field(default_factory=dict)


class PLYGenerator:
    """PLY file generator from COLMAP reconstruction."""
    
    def __init__(self, max_file_size_mb: float = 100.0):
        self.max_file_size_mb = max_file_size_mb
        self.max_file_size_bytes = int(max_file_size_mb * 1024 * 1024)
    
    def _read_colmap_cameras(self, cameras_path: Path) -> Dict[int, Dict[str, Any]]:
        """Read COLMAP cameras.bin file."""
        cameras = {}
        
        try:
            with cameras_path.open('rb') as f:
                # Read number of cameras
                num_cameras = struct.unpack('<Q', f.read(8))[0]
                
                for _ in range(num_cameras):
                    # Read camera ID
                    camera_id = struct.unpack('<I', f.read(4))[0]
                    
                    # Read model type
                    model_type = struct.unpack('<I', f.read(4))[0]
                    
                    # Read width and height
                    width = struct.unpack('<Q', f.read(8))[0]
                    height = struct.unpack('<Q', f.read(8))[0]
                    
                    # Read parameters
                    num_params = struct.unpack('<Q', f.read(8))[0]
                    params = []
                    for _ in range(num_params):
                        param = struct.unpack('<d', f.read(8))[0]
                        params.append(param)
                    
                    cameras[camera_id] = {
                        'model_type': model_type,
                        'width': width,
                        'height': height,
                        'params': params
                    }
                    
        except Exception as e:
            log_event("colmap_cameras_read_error", {
                "path": str(cameras_path),
                "error": str(e)
            })
            raise
        
        return cameras
    
    def _read_colmap_images(self, images_path: Path) -> Dict[int, Dict[str, Any]]:
        """Read COLMAP images.bin file."""
        images = {}
        
        try:
            with images_path.open('rb') as f:
                # Read number of images
                num_images = struct.unpack('<Q', f.read(8))[0]
                
                for _ in range(num_images):
                    # Read image ID
                    image_id = struct.unpack('<I', f.read(4))[0]
                    
                    # Read camera ID
                    camera_id = struct.unpack('<I', f.read(4))[0]
                    
                    # Read quaternion (4 floats)
                    qw, qx, qy, qz = struct.unpack('<ffff', f.read(16))
                    
                    # Read translation (3 floats)
                    tx, ty, tz = struct.unpack('<fff', f.read(12))
                    
                    # Read image name length and name
                    name_length = struct.unpack('<Q', f.read(8))[0]
                    name_bytes = f.read(name_length)
                    name = name_bytes.decode('utf-8')
                    
                    # Read number of 2D points
                    num_points2d = struct.unpack('<Q', f.read(8))[0]
                    
                    # Read 2D points
                    points2d = []
                    for _ in range(num_points2d):
                        x, y = struct.unpack('<dd', f.read(16))
                        points2d.append((x, y))
                    
                    images[image_id] = {
                        'camera_id': camera_id,
                        'quaternion': (qw, qx, qy, qz),
                        'translation': (tx, ty, tz),
                        'name': name,
                        'points2d': points2d
                    }
                    
        except Exception as e:
            log_event("colmap_images_read_error", {
                "path": str(images_path),
                "error": str(e)
            })
            raise
        
        return images
    
    def _read_colmap_points3d(self, points3d_path: Path) -> Dict[int, Dict[str, Any]]:
        """Read COLMAP points3D.bin file."""
        points3d = {}
        
        try:
            with points3d_path.open('rb') as f:
                # Read number of 3D points
                num_points = struct.unpack('<Q', f.read(8))[0]
                
                for _ in range(num_points):
                    # Read point ID
                    point_id = struct.unpack('<I', f.read(4))[0]
                    
                    # Read 3D coordinates
                    x, y, z = struct.unpack('<ddd', f.read(24))
                    
                    # Read color
                    r, g, b = struct.unpack('<BBB', f.read(3))
                    
                    # Read error
                    error = struct.unpack('<f', f.read(4))[0]
                    
                    # Read number of track elements
                    num_track_elements = struct.unpack('<Q', f.read(8))[0]
                    
                    # Read track elements
                    track_elements = []
                    for _ in range(num_track_elements):
                        image_id = struct.unpack('<I', f.read(4))[0]
                        point2d_idx = struct.unpack('<I', f.read(4))[0]
                        track_elements.append((image_id, point2d_idx))
                    
                    points3d[point_id] = {
                        'coordinates': (x, y, z),
                        'color': (r, g, b),
                        'error': error,
                        'track_elements': track_elements
                    }
                    
        except Exception as e:
            log_event("colmap_points3d_read_error", {
                "path": str(points3d_path),
                "error": str(e)
            })
            raise
        
        return points3d
    
    def _quaternion_to_rotation_matrix(self, qw: float, qx: float, qy: float, qz: float) -> np.ndarray:
        """Convert quaternion to rotation matrix."""
        # Normalize quaternion
        norm = math.sqrt(qw*qw + qx*qx + qy*qy + qz*qz)
        qw, qx, qy, qz = qw/norm, qx/norm, qy/norm, qz/norm
        
        # Convert to rotation matrix
        R = np.array([
            [1 - 2*(qy*qy + qz*qz), 2*(qx*qy - qw*qz), 2*(qx*qz + qw*qy)],
            [2*(qx*qy + qw*qz), 1 - 2*(qx*qx + qz*qz), 2*(qy*qz - qw*qx)],
            [2*(qx*qz - qw*qy), 2*(qy*qz + qw*qx), 1 - 2*(qx*qx + qy*qy)]
        ])
        
        return R
    
    def _generate_mesh_from_points(self, points3d: Dict[int, Dict[str, Any]], quality: MeshQuality) -> Tuple[List[PLYVertex], List[PLYFace]]:
        """Generate mesh from 3D points using Delaunay triangulation."""
        vertices = []
        faces = []
        
        # Extract points and colors
        points = []
        colors = []
        
        for point_data in points3d.values():
            coords = point_data['coordinates']
            color = point_data['color']
            points.append(coords)
            colors.append(color)
        
        if len(points) < 3:
            return vertices, faces
        
        # Convert to numpy arrays
        points_array = np.array(points)
        colors_array = np.array(colors)
        
        # Create vertices
        for i, (point, color) in enumerate(zip(points_array, colors_array)):
            vertex = PLYVertex(
                x=float(point[0]),
                y=float(point[1]),
                z=float(point[2]),
                r=int(color[0]),
                g=int(color[1]),
                b=int(color[2])
            )
            vertices.append(vertex)
        
        # Generate faces using Delaunay triangulation
        try:
            from scipy.spatial import Delaunay
            
            # Project points to 2D for triangulation
            if points_array.shape[1] == 3:
                # Use PCA to project to 2D
                centered = points_array - np.mean(points_array, axis=0)
                cov_matrix = np.cov(centered.T)
                eigenvalues, eigenvectors = np.linalg.eigh(cov_matrix)
                
                # Use the two largest eigenvectors
                sorted_indices = np.argsort(eigenvalues)[::-1]
                projection_matrix = eigenvectors[:, sorted_indices[:2]]
                points_2d = centered @ projection_matrix
            else:
                points_2d = points_array[:, :2]
            
            # Perform Delaunay triangulation
            tri = Delaunay(points_2d)
            
            # Create faces
            for simplex in tri.simplices:
                if len(simplex) == 3:  # Triangle
                    face = PLYFace(vertex_indices=list(simplex))
                    faces.append(face)
                    
        except ImportError:
            # Fallback: create simple triangulation
            log_event("scipy_not_available", {"message": "Using fallback triangulation"})
            
            # Simple grid-based triangulation
            for i in range(0, len(points) - 2, 2):
                if i + 2 < len(points):
                    face = PLYFace(vertex_indices=[i, i + 1, i + 2])
                    faces.append(face)
        
        return vertices, faces
    
    def _write_ply_header(self, f, header: PLYHeader) -> None:
        """Write PLY file header."""
        f.write(b"ply\n")
        f.write(f"format {header.format.value} 1.0\n".encode())
        f.write(f"comment Generated by VideoToPLY pipeline\n".encode())
        
        for comment in header.comments:
            f.write(f"comment {comment}\n".encode())
        
        f.write(f"element vertex {header.vertex_count}\n".encode())
        f.write(b"property float x\n")
        f.write(b"property float y\n")
        f.write(b"property float z\n")
        f.write(b"property uchar red\n")
        f.write(b"property uchar green\n")
        f.write(b"property uchar blue\n")
        f.write(b"property uchar alpha\n")
        f.write(b"property float nx\n")
        f.write(b"property float ny\n")
        f.write(b"property float nz\n")
        
        f.write(f"element face {header.face_count}\n".encode())
        f.write(b"property list uchar int vertex_indices\n")
        f.write(b"property uchar red\n")
        f.write(b"property uchar green\n")
        f.write(b"property uchar blue\n")
        f.write(b"property uchar alpha\n")
        f.write(b"end_header\n")
    
    def _write_ply_ascii(self, output_path: Path, vertices: List[PLYVertex], faces: List[PLYFace]) -> None:
        """Write PLY file in ASCII format."""
        with output_path.open('w') as f:
            header = PLYHeader(
                format=PLYFormat.ASCII,
                vertex_count=len(vertices),
                face_count=len(faces)
            )
            
            # Write header
            f.write("ply\n")
            f.write(f"format ascii 1.0\n")
            f.write(f"comment Generated by VideoToPLY pipeline\n")
            f.write(f"element vertex {header.vertex_count}\n")
            f.write("property float x\n")
            f.write("property float y\n")
            f.write("property float z\n")
            f.write("property uchar red\n")
            f.write("property uchar green\n")
            f.write("property uchar blue\n")
            f.write("property uchar alpha\n")
            f.write("property float nx\n")
            f.write("property float ny\n")
            f.write("property float nz\n")
            f.write(f"element face {header.face_count}\n")
            f.write("property list uchar int vertex_indices\n")
            f.write("property uchar red\n")
            f.write("property uchar green\n")
            f.write("property uchar blue\n")
            f.write("property uchar alpha\n")
            f.write("end_header\n")
            
            # Write vertices
            for vertex in vertices:
                f.write(f"{vertex.x} {vertex.y} {vertex.z} {vertex.r} {vertex.g} {vertex.b} {vertex.a} {vertex.nx} {vertex.ny} {vertex.nz}\n")
            
            # Write faces
            for face in faces:
                indices_str = " ".join(map(str, face.vertex_indices))
                f.write(f"{len(face.vertex_indices)} {indices_str} {face.r} {face.g} {face.b} {face.a}\n")
    
    def _write_ply_binary(self, output_path: Path, vertices: List[PLYVertex], faces: List[PLYFace]) -> None:
        """Write PLY file in binary format."""
        with output_path.open('wb') as f:
            header = PLYHeader(
                format=PLYFormat.BINARY_LITTLE_ENDIAN,
                vertex_count=len(vertices),
                face_count=len(faces)
            )
            
            # Write header
            f.write(b"ply\n")
            f.write(b"format binary_little_endian 1.0\n")
            f.write(b"comment Generated by VideoToPLY pipeline\n")
            f.write(f"element vertex {header.vertex_count}\n".encode())
            f.write(b"property float x\n")
            f.write(b"property float y\n")
            f.write(b"property float z\n")
            f.write(b"property uchar red\n")
            f.write(b"property uchar green\n")
            f.write(b"property uchar blue\n")
            f.write(b"property uchar alpha\n")
            f.write(b"property float nx\n")
            f.write(b"property float ny\n")
            f.write(b"property float nz\n")
            f.write(f"element face {header.face_count}\n".encode())
            f.write(b"property list uchar int vertex_indices\n")
            f.write(b"property uchar red\n")
            f.write(b"property uchar green\n")
            f.write(b"property uchar blue\n")
            f.write(b"property uchar alpha\n")
            f.write(b"end_header\n")
            
            # Write vertices
            for vertex in vertices:
                f.write(struct.pack('<fffBBBBfff', 
                    vertex.x, vertex.y, vertex.z,
                    vertex.r, vertex.g, vertex.b, vertex.a,
                    vertex.nx, vertex.ny, vertex.nz
                ))
            
            # Write faces
            for face in faces:
                f.write(struct.pack('<B', len(face.vertex_indices)))
                for idx in face.vertex_indices:
                    f.write(struct.pack('<I', idx))
                f.write(struct.pack('<BBBB', face.r, face.g, face.b, face.a))
    
    def _validate_ply_file(self, ply_path: Path) -> Tuple[bool, str]:
        """Validate PLY file format and content."""
        try:
            with ply_path.open('rb') as f:
                # Check PLY header
                header_line = f.readline().decode().strip()
                if not header_line.startswith('ply'):
                    return False, "Invalid PLY header"
                
                # Read header
                in_header = True
                vertex_count = 0
                face_count = 0
                
                while in_header:
                    line = f.readline().decode().strip()
                    if line.startswith('element vertex'):
                        vertex_count = int(line.split()[-1])
                    elif line.startswith('element face'):
                        face_count = int(line.split()[-1])
                    elif line == 'end_header':
                        in_header = False
                
                # Check file size
                file_size = ply_path.stat().st_size
                if file_size > self.max_file_size_bytes:
                    return False, f"File size {file_size} exceeds limit {self.max_file_size_bytes}"
                
                return True, f"Valid PLY file with {vertex_count} vertices and {face_count} faces"
                
        except Exception as e:
            return False, f"PLY validation error: {str(e)}"
    
    def generate_ply_from_colmap(
        self,
        colmap_model_path: Path,
        output_path: Path,
        format: PLYFormat = PLYFormat.ASCII,
        quality: MeshQuality = MeshQuality.MEDIUM
    ) -> PLYGenerationResult:
        """Generate PLY file from COLMAP reconstruction."""
        import time
        start_time = time.time()
        
        try:
            log_event("ply_generation_started", {
                "colmap_model_path": str(colmap_model_path),
                "output_path": str(output_path),
                "format": format.value,
                "quality": quality.value
            })
            
            # Check if COLMAP model exists
            if not colmap_model_path.exists():
                return PLYGenerationResult(
                    success=False,
                    message=f"COLMAP model path does not exist: {colmap_model_path}"
                )
            
            # Read COLMAP data
            cameras_path = colmap_model_path / "cameras.bin"
            images_path = colmap_model_path / "images.bin"
            points3d_path = colmap_model_path / "points3D.bin"
            
            if not all(p.exists() for p in [cameras_path, images_path, points3d_path]):
                return PLYGenerationResult(
                    success=False,
                    message="Missing COLMAP files (cameras.bin, images.bin, or points3D.bin)"
                )
            
            # Read COLMAP data
            cameras = self._read_colmap_cameras(cameras_path)
            images = self._read_colmap_images(images_path)
            points3d = self._read_colmap_points3d(points3d_path)
            
            log_event("colmap_data_read", {
                "cameras": len(cameras),
                "images": len(images),
                "points3d": len(points3d)
            })
            
            # Generate mesh
            vertices, faces = self._generate_mesh_from_points(points3d, quality)
            
            if not vertices:
                return PLYGenerationResult(
                    success=False,
                    message="No vertices generated from COLMAP data"
                )
            
            # Write PLY file
            if format == PLYFormat.ASCII:
                self._write_ply_ascii(output_path, vertices, faces)
            else:
                self._write_ply_binary(output_path, vertices, faces)
            
            # Validate generated file
            is_valid, validation_message = self._validate_ply_file(output_path)
            if not is_valid:
                return PLYGenerationResult(
                    success=False,
                    message=f"Generated PLY file is invalid: {validation_message}"
                )
            
            # Get file statistics
            file_size = output_path.stat().st_size
            generation_time = time.time() - start_time
            
            # Calculate quality metrics
            quality_metrics = {
                "vertex_count": len(vertices),
                "face_count": len(faces),
                "file_size_bytes": file_size,
                "file_size_mb": file_size / (1024 * 1024),
                "vertices_per_face": len(vertices) / len(faces) if faces else 0,
                "compression_ratio": file_size / (len(vertices) * 3 * 4) if vertices else 0
            }
            
            log_event("ply_generation_completed", {
                "output_path": str(output_path),
                "vertex_count": len(vertices),
                "face_count": len(faces),
                "file_size_bytes": file_size,
                "generation_time_seconds": generation_time
            })
            
            return PLYGenerationResult(
                success=True,
                message="PLY generation completed successfully",
                output_path=output_path,
                vertex_count=len(vertices),
                face_count=len(faces),
                file_size_bytes=file_size,
                generation_time_seconds=generation_time,
                quality_metrics=quality_metrics
            )
            
        except Exception as e:
            log_event("ply_generation_failed", {
                "colmap_model_path": str(colmap_model_path),
                "output_path": str(output_path),
                "error": str(e)
            })
            
            return PLYGenerationResult(
                success=False,
                message=f"PLY generation failed: {str(e)}"
            )


def generate_ply_from_colmap(
    colmap_model_path: Path,
    output_path: Path,
    max_file_size_mb: float = 100.0,
    format: PLYFormat = PLYFormat.ASCII,
    quality: MeshQuality = MeshQuality.MEDIUM
) -> PLYGenerationResult:
    """Generate PLY file from COLMAP reconstruction."""
    generator = PLYGenerator(max_file_size_mb=max_file_size_mb)
    return generator.generate_ply_from_colmap(
        colmap_model_path=colmap_model_path,
        output_path=output_path,
        format=format,
        quality=quality
    )


def validate_ply_file(ply_path: Path, max_file_size_mb: float = 100.0) -> Tuple[bool, str]:
    """Validate PLY file format and size."""
    generator = PLYGenerator(max_file_size_mb=max_file_size_mb)
    return generator._validate_ply_file(ply_path)