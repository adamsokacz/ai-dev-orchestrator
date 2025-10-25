"""Tests for PLY generation functionality."""

import json
import shutil
import struct
import sys
import tempfile
import time
from pathlib import Path
from unittest import TestCase, mock
import numpy as np

WORKSPACE_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(WORKSPACE_ROOT))

from project.ply_generation import (  # noqa: E402
    PLYFormat,
    MeshQuality,
    PLYHeader,
    PLYVertex,
    PLYFace,
    PLYGenerationResult,
    PLYGenerator,
    generate_ply_from_colmap,
    validate_ply_file,
)
from project.logging_util import read_logs  # noqa: E402


class TestPLYGeneration(TestCase):
    """Test cases for PLY generation functionality."""

    def setUp(self):
        """Set up test environment."""
        self.tmp_dir = Path(tempfile.mkdtemp())
        self.addCleanup(lambda: shutil.rmtree(self.tmp_dir) if self.tmp_dir.exists() else None)
    
    def test_ply_format_enum(self):
        """Test PLYFormat enum values."""
        self.assertEqual(PLYFormat.ASCII.value, "ascii")
        self.assertEqual(PLYFormat.BINARY_LITTLE_ENDIAN.value, "binary_little_endian")
        self.assertEqual(PLYFormat.BINARY_BIG_ENDIAN.value, "binary_big_endian")
    
    def test_mesh_quality_enum(self):
        """Test MeshQuality enum values."""
        self.assertEqual(MeshQuality.LOW.value, "low")
        self.assertEqual(MeshQuality.MEDIUM.value, "medium")
        self.assertEqual(MeshQuality.HIGH.value, "high")
        self.assertEqual(MeshQuality.ULTRA.value, "ultra")
    
    def test_ply_header_creation(self):
        """Test PLYHeader dataclass creation."""
        header = PLYHeader(
            format=PLYFormat.ASCII,
            vertex_count=100,
            face_count=50,
            properties=["x", "y", "z"],
            comments=["Test comment"]
        )
        
        self.assertEqual(header.format, PLYFormat.ASCII)
        self.assertEqual(header.vertex_count, 100)
        self.assertEqual(header.face_count, 50)
        self.assertEqual(header.properties, ["x", "y", "z"])
        self.assertEqual(header.comments, ["Test comment"])
    
    def test_ply_vertex_creation(self):
        """Test PLYVertex dataclass creation."""
        vertex = PLYVertex(
            x=1.0, y=2.0, z=3.0,
            r=255, g=128, b=64, a=255,
            nx=0.0, ny=0.0, nz=1.0
        )
        
        self.assertEqual(vertex.x, 1.0)
        self.assertEqual(vertex.y, 2.0)
        self.assertEqual(vertex.z, 3.0)
        self.assertEqual(vertex.r, 255)
        self.assertEqual(vertex.g, 128)
        self.assertEqual(vertex.b, 64)
        self.assertEqual(vertex.a, 255)
        self.assertEqual(vertex.nx, 0.0)
        self.assertEqual(vertex.ny, 0.0)
        self.assertEqual(vertex.nz, 1.0)
    
    def test_ply_face_creation(self):
        """Test PLYFace dataclass creation."""
        face = PLYFace(
            vertex_indices=[0, 1, 2],
            r=255, g=128, b=64, a=255
        )
        
        self.assertEqual(face.vertex_indices, [0, 1, 2])
        self.assertEqual(face.r, 255)
        self.assertEqual(face.g, 128)
        self.assertEqual(face.b, 64)
        self.assertEqual(face.a, 255)
    
    def test_ply_generation_result_creation(self):
        """Test PLYGenerationResult dataclass creation."""
        result = PLYGenerationResult(
            success=True,
            message="Test completed",
            output_path=Path("test.ply"),
            vertex_count=100,
            face_count=50,
            file_size_bytes=1024,
            generation_time_seconds=1.5,
            quality_metrics={"test": "value"}
        )
        
        self.assertTrue(result.success)
        self.assertEqual(result.message, "Test completed")
        self.assertEqual(result.output_path, Path("test.ply"))
        self.assertEqual(result.vertex_count, 100)
        self.assertEqual(result.face_count, 50)
        self.assertEqual(result.file_size_bytes, 1024)
        self.assertEqual(result.generation_time_seconds, 1.5)
        self.assertEqual(result.quality_metrics, {"test": "value"})
    
    def test_ply_generator_creation(self):
        """Test PLYGenerator creation."""
        generator = PLYGenerator(max_file_size_mb=50.0)
        
        self.assertEqual(generator.max_file_size_mb, 50.0)
        self.assertEqual(generator.max_file_size_bytes, 50 * 1024 * 1024)
    
    def test_read_colmap_cameras(self):
        """Test reading COLMAP cameras.bin file."""
        generator = PLYGenerator()
        
        # Create mock cameras.bin file
        cameras_path = self.tmp_dir / "cameras.bin"
        with cameras_path.open('wb') as f:
            # Write number of cameras
            f.write(struct.pack('<Q', 1))
            # Write camera ID
            f.write(struct.pack('<I', 1))
            # Write model type
            f.write(struct.pack('<I', 1))
            # Write width and height
            f.write(struct.pack('<Q', 1920))
            f.write(struct.pack('<Q', 1080))
            # Write number of parameters
            f.write(struct.pack('<Q', 4))
            # Write parameters
            for param in [1000.0, 500.0, 960.0, 540.0]:
                f.write(struct.pack('<d', param))
        
        cameras = generator._read_colmap_cameras(cameras_path)
        
        self.assertEqual(len(cameras), 1)
        self.assertIn(1, cameras)
        self.assertEqual(cameras[1]['model_type'], 1)
        self.assertEqual(cameras[1]['width'], 1920)
        self.assertEqual(cameras[1]['height'], 1080)
        self.assertEqual(len(cameras[1]['params']), 4)
    
    def test_read_colmap_images(self):
        """Test reading COLMAP images.bin file."""
        generator = PLYGenerator()
        
        # Create mock images.bin file
        images_path = self.tmp_dir / "images.bin"
        with images_path.open('wb') as f:
            # Write number of images
            f.write(struct.pack('<Q', 1))
            # Write image ID
            f.write(struct.pack('<I', 1))
            # Write camera ID
            f.write(struct.pack('<I', 1))
            # Write quaternion
            f.write(struct.pack('<ffff', 1.0, 0.0, 0.0, 0.0))
            # Write translation
            f.write(struct.pack('<fff', 0.0, 0.0, 0.0))
            # Write image name
            name = "test.jpg"
            f.write(struct.pack('<Q', len(name)))
            f.write(name.encode())
            # Write number of 2D points
            f.write(struct.pack('<Q', 0))
        
        images = generator._read_colmap_images(images_path)
        
        self.assertEqual(len(images), 1)
        self.assertIn(1, images)
        self.assertEqual(images[1]['camera_id'], 1)
        self.assertEqual(images[1]['quaternion'], (1.0, 0.0, 0.0, 0.0))
        self.assertEqual(images[1]['translation'], (0.0, 0.0, 0.0))
        self.assertEqual(images[1]['name'], "test.jpg")
    
    def test_read_colmap_points3d(self):
        """Test reading COLMAP points3D.bin file."""
        generator = PLYGenerator()
        
        # Create mock points3D.bin file
        points3d_path = self.tmp_dir / "points3D.bin"
        with points3d_path.open('wb') as f:
            # Write number of 3D points
            f.write(struct.pack('<Q', 1))
            # Write point ID
            f.write(struct.pack('<I', 1))
            # Write 3D coordinates
            f.write(struct.pack('<ddd', 1.0, 2.0, 3.0))
            # Write color
            f.write(struct.pack('<BBB', 255, 128, 64))
            # Write error
            f.write(struct.pack('<f', 0.1))
            # Write number of track elements
            f.write(struct.pack('<Q', 0))
        
        points3d = generator._read_colmap_points3d(points3d_path)
        
        self.assertEqual(len(points3d), 1)
        self.assertIn(1, points3d)
        self.assertEqual(points3d[1]['coordinates'], (1.0, 2.0, 3.0))
        self.assertEqual(points3d[1]['color'], (255, 128, 64))
        self.assertAlmostEqual(points3d[1]['error'], 0.1, places=6)
    
    def test_quaternion_to_rotation_matrix(self):
        """Test quaternion to rotation matrix conversion."""
        generator = PLYGenerator()
        
        # Test identity quaternion
        R = generator._quaternion_to_rotation_matrix(1.0, 0.0, 0.0, 0.0)
        expected = np.array([[1, 0, 0], [0, 1, 0], [0, 0, 1]])
        np.testing.assert_array_almost_equal(R, expected)
        
        # Test 90-degree rotation around Z-axis
        R = generator._quaternion_to_rotation_matrix(0.707, 0.0, 0.0, 0.707)
        # Should be approximately a 90-degree rotation around Z
        self.assertAlmostEqual(np.linalg.det(R), 1.0, places=2)
    
    def test_generate_mesh_from_points(self):
        """Test mesh generation from 3D points."""
        generator = PLYGenerator()
        
        # Create mock points3d data
        points3d = {
            1: {'coordinates': (0.0, 0.0, 0.0), 'color': (255, 0, 0)},
            2: {'coordinates': (1.0, 0.0, 0.0), 'color': (0, 255, 0)},
            3: {'coordinates': (0.0, 1.0, 0.0), 'color': (0, 0, 255)},
            4: {'coordinates': (1.0, 1.0, 0.0), 'color': (255, 255, 0)}
        }
        
        vertices, faces = generator._generate_mesh_from_points(points3d, MeshQuality.MEDIUM)
        
        self.assertEqual(len(vertices), 4)
        self.assertGreater(len(faces), 0)
        
        # Check vertex properties
        for vertex in vertices:
            self.assertIsInstance(vertex.x, float)
            self.assertIsInstance(vertex.y, float)
            self.assertIsInstance(vertex.z, float)
            self.assertIsInstance(vertex.r, int)
            self.assertIsInstance(vertex.g, int)
            self.assertIsInstance(vertex.b, int)
        
        # Check face properties
        for face in faces:
            self.assertIsInstance(face.vertex_indices, list)
            self.assertGreater(len(face.vertex_indices), 0)
    
    def test_write_ply_ascii(self):
        """Test writing PLY file in ASCII format."""
        generator = PLYGenerator()
        
        # Create test vertices and faces
        vertices = [
            PLYVertex(0.0, 0.0, 0.0, 255, 0, 0),
            PLYVertex(1.0, 0.0, 0.0, 0, 255, 0),
            PLYVertex(0.0, 1.0, 0.0, 0, 0, 255)
        ]
        faces = [PLYFace([0, 1, 2])]
        
        output_path = self.tmp_dir / "test_ascii.ply"
        generator._write_ply_ascii(output_path, vertices, faces)
        
        self.assertTrue(output_path.exists())
        
        # Check file content
        content = output_path.read_text()
        self.assertIn("ply", content)
        self.assertIn("format ascii 1.0", content)
        self.assertIn("element vertex 3", content)
        self.assertIn("element face 1", content)
        self.assertIn("end_header", content)
    
    def test_write_ply_binary(self):
        """Test writing PLY file in binary format."""
        generator = PLYGenerator()
        
        # Create test vertices and faces
        vertices = [
            PLYVertex(0.0, 0.0, 0.0, 255, 0, 0),
            PLYVertex(1.0, 0.0, 0.0, 0, 255, 0),
            PLYVertex(0.0, 1.0, 0.0, 0, 0, 255)
        ]
        faces = [PLYFace([0, 1, 2])]
        
        output_path = self.tmp_dir / "test_binary.ply"
        generator._write_ply_binary(output_path, vertices, faces)
        
        self.assertTrue(output_path.exists())
        
        # Check file content
        content = output_path.read_bytes()
        self.assertIn(b"ply", content)
        self.assertIn(b"format binary_little_endian 1.0", content)
        self.assertIn(b"element vertex 3", content)
        self.assertIn(b"element face 1", content)
        self.assertIn(b"end_header", content)
    
    def test_validate_ply_file(self):
        """Test PLY file validation."""
        generator = PLYGenerator(max_file_size_mb=1.0)
        
        # Create a valid PLY file
        ply_path = self.tmp_dir / "test.ply"
        with ply_path.open('w') as f:
            f.write("ply\n")
            f.write("format ascii 1.0\n")
            f.write("element vertex 3\n")
            f.write("property float x\n")
            f.write("property float y\n")
            f.write("property float z\n")
            f.write("element face 1\n")
            f.write("property list uchar int vertex_indices\n")
            f.write("end_header\n")
            f.write("0.0 0.0 0.0\n")
            f.write("1.0 0.0 0.0\n")
            f.write("0.0 1.0 0.0\n")
            f.write("3 0 1 2\n")
        
        is_valid, message = generator._validate_ply_file(ply_path)
        
        self.assertTrue(is_valid)
        self.assertIn("Valid PLY file", message)
    
    def test_validate_ply_file_invalid_header(self):
        """Test PLY file validation with invalid header."""
        generator = PLYGenerator()
        
        # Create an invalid PLY file
        ply_path = self.tmp_dir / "invalid.ply"
        with ply_path.open('w') as f:
            f.write("invalid\n")
            f.write("format ascii 1.0\n")
        
        is_valid, message = generator._validate_ply_file(ply_path)
        
        self.assertFalse(is_valid)
        self.assertIn("Invalid PLY header", message)
    
    def test_validate_ply_file_size_limit(self):
        """Test PLY file validation with size limit."""
        generator = PLYGenerator(max_file_size_mb=0.001)  # 1KB limit
        
        # Create a large PLY file
        ply_path = self.tmp_dir / "large.ply"
        with ply_path.open('w') as f:
            f.write("ply\n")
            f.write("format ascii 1.0\n")
            f.write("element vertex 1000\n")
            f.write("property float x\n")
            f.write("property float y\n")
            f.write("property float z\n")
            f.write("end_header\n")
            # Write many vertices to exceed size limit
            for i in range(1000):
                f.write(f"{i} {i} {i}\n")
        
        is_valid, message = generator._validate_ply_file(ply_path)
        
        self.assertFalse(is_valid)
        self.assertIn("exceeds limit", message)

    def test_generate_ply_from_colmap_success(self):
        """Test successful PLY generation from COLMAP."""
        generator = PLYGenerator()
        
        # Create mock COLMAP model directory
        model_path = self.tmp_dir / "model"
        model_path.mkdir()
        
        # Create mock cameras.bin
        cameras_path = model_path / "cameras.bin"
        with cameras_path.open('wb') as f:
            f.write(struct.pack('<Q', 1))  # 1 camera
            f.write(struct.pack('<I', 1))  # camera ID
            f.write(struct.pack('<I', 1))  # model type
            f.write(struct.pack('<Q', 1920))  # width
            f.write(struct.pack('<Q', 1080))  # height
            f.write(struct.pack('<Q', 4))  # 4 parameters
            for param in [1000.0, 500.0, 960.0, 540.0]:
                f.write(struct.pack('<d', param))
        
        # Create mock images.bin
        images_path = model_path / "images.bin"
        with images_path.open('wb') as f:
            f.write(struct.pack('<Q', 1))  # 1 image
            f.write(struct.pack('<I', 1))  # image ID
            f.write(struct.pack('<I', 1))  # camera ID
            f.write(struct.pack('<ffff', 1.0, 0.0, 0.0, 0.0))  # quaternion
            f.write(struct.pack('<fff', 0.0, 0.0, 0.0))  # translation
            name = "test.jpg"
            f.write(struct.pack('<Q', len(name)))
            f.write(name.encode())
            f.write(struct.pack('<Q', 0))  # 0 2D points
        
        # Create mock points3D.bin
        points3d_path = model_path / "points3D.bin"
        with points3d_path.open('wb') as f:
            f.write(struct.pack('<Q', 3))  # 3 points
            for i in range(3):
                f.write(struct.pack('<I', i + 1))  # point ID
                f.write(struct.pack('<ddd', float(i), float(i), float(i)))  # coordinates
                f.write(struct.pack('<BBB', 255, 128, 64))  # color
                f.write(struct.pack('<f', 0.1))  # error
                f.write(struct.pack('<Q', 0))  # 0 track elements
        
        output_path = self.tmp_dir / "output.ply"
        
        result = generator.generate_ply_from_colmap(
            colmap_model_path=model_path,
            output_path=output_path,
            format=PLYFormat.ASCII,
            quality=MeshQuality.MEDIUM
        )
        
        self.assertTrue(result.success)
        self.assertEqual(result.output_path, output_path)
        self.assertGreater(result.vertex_count, 0)
        self.assertGreater(result.face_count, 0)
        self.assertGreater(result.file_size_bytes, 0)
        self.assertGreater(result.generation_time_seconds, 0)
    
    def test_generate_ply_from_colmap_missing_files(self):
        """Test PLY generation with missing COLMAP files."""
        generator = PLYGenerator()
        
        # Create model directory without files
        model_path = self.tmp_dir / "model"
        model_path.mkdir()
        
        output_path = self.tmp_dir / "output.ply"
        
        result = generator.generate_ply_from_colmap(
            colmap_model_path=model_path,
            output_path=output_path
        )
        
        self.assertFalse(result.success)
        self.assertIn("Missing COLMAP files", result.message)
    
    def test_generate_ply_from_colmap_nonexistent_model(self):
        """Test PLY generation with non-existent model path."""
        generator = PLYGenerator()
        
        model_path = self.tmp_dir / "nonexistent"
        output_path = self.tmp_dir / "output.ply"
        
        result = generator.generate_ply_from_colmap(
            colmap_model_path=model_path,
            output_path=output_path
        )
        
        self.assertFalse(result.success)
        self.assertIn("does not exist", result.message)

    def test_generate_ply_from_colmap_function(self):
        """Test generate_ply_from_colmap function."""
        # Create mock COLMAP model directory
        model_path = self.tmp_dir / "model"
        model_path.mkdir()
        
        # Create minimal mock files
        for filename in ["cameras.bin", "images.bin", "points3D.bin"]:
            file_path = model_path / filename
            file_path.write_bytes(b"mock data")
        
        output_path = self.tmp_dir / "output.ply"
        
        # Mock the generator to avoid actual COLMAP parsing
        with mock.patch('project.ply_generation.PLYGenerator.generate_ply_from_colmap') as mock_generate:
            mock_generate.return_value = PLYGenerationResult(
                success=True,
                message="Test completed",
                output_path=output_path,
                vertex_count=10,
                face_count=5
            )
            
            result = generate_ply_from_colmap(
                colmap_model_path=model_path,
                output_path=output_path
            )
            
            self.assertTrue(result.success)
            self.assertEqual(result.vertex_count, 10)
            self.assertEqual(result.face_count, 5)
    
    def test_validate_ply_file_function(self):
        """Test validate_ply_file function."""
        # Create a valid PLY file
        ply_path = self.tmp_dir / "test.ply"
        with ply_path.open('w') as f:
            f.write("ply\n")
            f.write("format ascii 1.0\n")
            f.write("element vertex 1\n")
            f.write("property float x\n")
            f.write("property float y\n")
            f.write("property float z\n")
            f.write("end_header\n")
            f.write("0.0 0.0 0.0\n")
        
        is_valid, message = validate_ply_file(ply_path)
        
        self.assertTrue(is_valid)
        self.assertIn("Valid PLY file", message)
    
    def test_ply_generation_logging(self):
        """Test that PLY generation operations are properly logged."""
        generator = PLYGenerator()
        
        # Create mock COLMAP model directory
        model_path = self.tmp_dir / "model"
        model_path.mkdir()
        
        # Create minimal mock files
        for filename in ["cameras.bin", "images.bin", "points3D.bin"]:
            file_path = model_path / filename
            file_path.write_bytes(b"mock data")
        
        output_path = self.tmp_dir / "output.ply"
        
        # Mock the internal methods to avoid actual COLMAP parsing
        with mock.patch.object(generator, '_read_colmap_cameras', return_value={}):
            with mock.patch.object(generator, '_read_colmap_images', return_value={}):
                with mock.patch.object(generator, '_read_colmap_points3d', return_value={}):
                    with mock.patch.object(generator, '_generate_mesh_from_points', return_value=([], [])):
                        generator.generate_ply_from_colmap(
                            colmap_model_path=model_path,
                            output_path=output_path
                        )
        
        # Check that logging occurred
        logs = read_logs()
        generation_logs = [log for log in logs if log.get("event") == "ply_generation_started"]
        self.assertTrue(len(generation_logs) > 0)
    
    def test_ply_generation_result_defaults(self):
        """Test PLYGenerationResult with default values."""
        result = PLYGenerationResult(
            success=True,
            message="Test completed"
        )
        
        self.assertTrue(result.success)
        self.assertEqual(result.message, "Test completed")
        self.assertIsNone(result.output_path)
        self.assertEqual(result.vertex_count, 0)
        self.assertEqual(result.face_count, 0)
        self.assertEqual(result.file_size_bytes, 0)
        self.assertEqual(result.generation_time_seconds, 0.0)
        self.assertEqual(result.quality_metrics, {})
    
    def test_ply_vertex_defaults(self):
        """Test PLYVertex with default values."""
        vertex = PLYVertex(x=1.0, y=2.0, z=3.0)
        
        self.assertEqual(vertex.x, 1.0)
        self.assertEqual(vertex.y, 2.0)
        self.assertEqual(vertex.z, 3.0)
        self.assertEqual(vertex.r, 255)
        self.assertEqual(vertex.g, 255)
        self.assertEqual(vertex.b, 255)
        self.assertEqual(vertex.a, 255)
        self.assertEqual(vertex.nx, 0.0)
        self.assertEqual(vertex.ny, 0.0)
        self.assertEqual(vertex.nz, 0.0)
    
    def test_ply_face_defaults(self):
        """Test PLYFace with default values."""
        face = PLYFace(vertex_indices=[0, 1, 2])
        
        self.assertEqual(face.vertex_indices, [0, 1, 2])
        self.assertEqual(face.r, 255)
        self.assertEqual(face.g, 255)
        self.assertEqual(face.b, 255)
        self.assertEqual(face.a, 255)