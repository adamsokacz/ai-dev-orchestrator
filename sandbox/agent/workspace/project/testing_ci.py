"""Testing and CI system for the video-to-PLY processing pipeline."""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Any, Union
import xml.etree.ElementTree as ET

from .logging_util import log_event


class TestStatus(Enum):
    """Test execution status."""
    PASSED = "passed"
    FAILED = "failed"
    SKIPPED = "skipped"
    ERROR = "error"


class CoverageLevel(Enum):
    """Code coverage levels."""
    LOW = "low"      # < 50%
    MEDIUM = "medium"  # 50-80%
    HIGH = "high"    # 80-95%
    EXCELLENT = "excellent"  # > 95%


@dataclass
class TestResult:
    """Result of a single test."""
    test_name: str
    status: TestStatus
    duration_seconds: float
    message: Optional[str] = None
    output: Optional[str] = None
    error: Optional[str] = None


@dataclass
class CoverageResult:
    """Code coverage result."""
    total_lines: int
    covered_lines: int
    coverage_percentage: float
    missing_lines: List[int] = field(default_factory=list)
    branch_coverage: Optional[float] = None


@dataclass
class TestSuiteResult:
    """Result of a test suite execution."""
    suite_name: str
    total_tests: int
    passed_tests: int
    failed_tests: int
    skipped_tests: int
    error_tests: int
    duration_seconds: float
    coverage: Optional[CoverageResult] = None
    test_results: List[TestResult] = field(default_factory=list)


@dataclass
class CIResult:
    """CI pipeline result."""
    success: bool
    message: str
    test_suites: List[TestSuiteResult] = field(default_factory=list)
    overall_coverage: Optional[CoverageResult] = None
    total_duration_seconds: float = 0.0
    artifacts: List[Path] = field(default_factory=list)


class TestRunner:
    """Test runner for the video-to-PLY pipeline."""
    
    def __init__(self, test_dir: Path, coverage_threshold: float = 80.0):
        self.test_dir = test_dir
        self.coverage_threshold = coverage_threshold
        self.python_executable = sys.executable
    
    def _run_command(self, command: List[str], cwd: Optional[Path] = None) -> Tuple[int, str, str]:
        """Run a command and return exit code, stdout, stderr."""
        try:
            result = subprocess.run(
                command,
                cwd=cwd or self.test_dir,
                capture_output=True,
                text=True,
                timeout=300  # 5 minute timeout
            )
            return result.returncode, result.stdout, result.stderr
        except subprocess.TimeoutExpired:
            return -1, "", "Command timed out"
        except Exception as e:
            return -1, "", str(e)
    
    def _parse_unittest_output(self, output: str) -> List[TestResult]:
        """Parse unittest output to extract test results."""
        results = []
        lines = output.split('\n')
        
        for line in lines:
            if 'test_' in line and ('ok' in line or 'FAIL' in line or 'ERROR' in line or 'SKIP' in line):
                # Extract test name and status
                parts = line.split()
                if len(parts) >= 2:
                    test_name = parts[0]
                    status_str = parts[1]
                    
                    if 'ok' in status_str:
                        status = TestStatus.PASSED
                    elif 'FAIL' in status_str:
                        status = TestStatus.FAILED
                    elif 'ERROR' in status_str:
                        status = TestStatus.ERROR
                    elif 'SKIP' in status_str:
                        status = TestStatus.SKIPPED
                    else:
                        status = TestStatus.PASSED
                    
                    results.append(TestResult(
                        test_name=test_name,
                        status=status,
                        duration_seconds=0.0
                    ))
        
        return results
    
    def _parse_coverage_xml(self, xml_path: Path) -> Optional[CoverageResult]:
        """Parse coverage XML file to extract coverage information."""
        try:
            tree = ET.parse(xml_path)
            root = tree.getroot()
            
            # Find the overall coverage information
            for package in root.findall('packages/package'):
                total_lines = int(package.get('lines-valid', 0))
                covered_lines = int(package.get('lines-covered', 0))
                coverage_percentage = (covered_lines / total_lines * 100) if total_lines > 0 else 0
                
                # Extract missing lines
                missing_lines = []
                for line in package.findall('classes/class/lines/line'):
                    if line.get('hits') == '0':
                        missing_lines.append(int(line.get('number', 0)))
                
                return CoverageResult(
                    total_lines=total_lines,
                    covered_lines=covered_lines,
                    coverage_percentage=coverage_percentage,
                    missing_lines=missing_lines
                )
        except Exception as e:
            log_event("coverage_parse_error", {
                "xml_path": str(xml_path),
                "error": str(e)
            })
            return None
    
    def run_tests(self, test_pattern: str = "*", verbose: bool = True) -> TestSuiteResult:
        """Run tests with the specified pattern."""
        start_time = time.time()
        
        log_event("test_suite_started", {
            "test_pattern": test_pattern,
            "test_dir": str(self.test_dir)
        })
        
        # Build unittest command
        command = [
            self.python_executable, "-m", "unittest", "discover",
            "-s", str(self.test_dir),
            "-p", test_pattern,
            "-v" if verbose else ""
        ]
        command = [c for c in command if c]  # Remove empty strings
        
        # Run tests
        exit_code, stdout, stderr = self._run_command(command)
        
        # Parse results
        test_results = self._parse_unittest_output(stdout)
        
        # Count results by status
        passed_tests = len([r for r in test_results if r.status == TestStatus.PASSED])
        failed_tests = len([r for r in test_results if r.status == TestStatus.FAILED])
        skipped_tests = len([r for r in test_results if r.status == TestStatus.SKIPPED])
        error_tests = len([r for r in test_results if r.status == TestStatus.ERROR])
        
        duration = time.time() - start_time
        
        result = TestSuiteResult(
            suite_name=f"tests_{test_pattern}",
            total_tests=len(test_results),
            passed_tests=passed_tests,
            failed_tests=failed_tests,
            skipped_tests=skipped_tests,
            error_tests=error_tests,
            duration_seconds=duration,
            test_results=test_results
        )
        
        log_event("test_suite_completed", {
            "suite_name": result.suite_name,
            "total_tests": result.total_tests,
            "passed_tests": result.passed_tests,
            "failed_tests": result.failed_tests,
            "duration_seconds": duration
        })
        
        return result
    
    def run_tests_with_coverage(self, test_pattern: str = "*", coverage_file: Optional[Path] = None) -> Tuple[TestSuiteResult, Optional[CoverageResult]]:
        """Run tests with coverage analysis."""
        start_time = time.time()
        
        if coverage_file is None:
            coverage_file = self.test_dir / "coverage.xml"
        
        log_event("coverage_test_started", {
            "test_pattern": test_pattern,
            "coverage_file": str(coverage_file)
        })
        
        # Build coverage command
        command = [
            self.python_executable, "-m", "coverage", "run",
            "--source=.", "--omit=*/tests/*",
            "-m", "unittest", "discover",
            "-s", str(self.test_dir),
            "-p", test_pattern
        ]
        
        # Run tests with coverage
        exit_code, stdout, stderr = self._run_command(command)
        
        # Generate coverage report
        if exit_code == 0:
            report_command = [
                self.python_executable, "-m", "coverage", "xml",
                "-o", str(coverage_file)
            ]
            self._run_command(report_command)
        
        # Parse test results
        test_results = self._parse_unittest_output(stdout)
        
        # Count results by status
        passed_tests = len([r for r in test_results if r.status == TestStatus.PASSED])
        failed_tests = len([r for r in test_results if r.status == TestStatus.FAILED])
        skipped_tests = len([r for r in test_results if r.status == TestStatus.SKIPPED])
        error_tests = len([r for r in test_results if r.status == TestStatus.ERROR])
        
        duration = time.time() - start_time
        
        test_suite = TestSuiteResult(
            suite_name=f"coverage_tests_{test_pattern}",
            total_tests=len(test_results),
            passed_tests=passed_tests,
            failed_tests=failed_tests,
            skipped_tests=skipped_tests,
            error_tests=error_tests,
            duration_seconds=duration,
            test_results=test_results
        )
        
        # Parse coverage results
        coverage_result = None
        if coverage_file.exists():
            coverage_result = self._parse_coverage_xml(coverage_file)
            if coverage_result:
                test_suite.coverage = coverage_result
        
        log_event("coverage_test_completed", {
            "suite_name": test_suite.suite_name,
            "total_tests": test_suite.total_tests,
            "passed_tests": test_suite.passed_tests,
            "coverage_percentage": coverage_result.coverage_percentage if coverage_result else 0,
            "duration_seconds": duration
        })
        
        return test_suite, coverage_result
    
    def run_smoke_tests(self) -> TestSuiteResult:
        """Run smoke tests for basic functionality."""
        return self.run_tests("test_*", verbose=False)
    
    def run_all_tests(self) -> TestSuiteResult:
        """Run all tests in the test directory."""
        return self.run_tests("*", verbose=True)
    
    def run_tests_by_module(self, module_name: str) -> TestSuiteResult:
        """Run tests for a specific module."""
        return self.run_tests(f"test_{module_name}*", verbose=True)


class CIManager:
    """CI pipeline manager."""
    
    def __init__(self, test_dir: Path, coverage_threshold: float = 80.0):
        self.test_dir = test_dir
        self.coverage_threshold = coverage_threshold
        self.test_runner = TestRunner(test_dir, coverage_threshold)
    
    def run_ci_pipeline(self, include_coverage: bool = True) -> CIResult:
        """Run the complete CI pipeline."""
        start_time = time.time()
        
        log_event("ci_pipeline_started", {
            "test_dir": str(self.test_dir),
            "coverage_threshold": self.coverage_threshold,
            "include_coverage": include_coverage
        })
        
        test_suites = []
        overall_coverage = None
        
        try:
            # Run smoke tests first
            smoke_suite = self.test_runner.run_smoke_tests()
            test_suites.append(smoke_suite)
            
            if smoke_suite.failed_tests > 0:
                return CIResult(
                    success=False,
                    message="Smoke tests failed - stopping CI pipeline",
                    test_suites=test_suites,
                    total_duration_seconds=time.time() - start_time
                )
            
            # Run full test suite
            if include_coverage:
                full_suite, coverage = self.test_runner.run_tests_with_coverage()
                test_suites.append(full_suite)
                overall_coverage = coverage
            else:
                full_suite = self.test_runner.run_all_tests()
                test_suites.append(full_suite)
            
            # Check coverage threshold
            if overall_coverage and overall_coverage.coverage_percentage < self.coverage_threshold:
                return CIResult(
                    success=False,
                    message=f"Coverage {overall_coverage.coverage_percentage:.1f}% below threshold {self.coverage_threshold}%",
                    test_suites=test_suites,
                    overall_coverage=overall_coverage,
                    total_duration_seconds=time.time() - start_time
                )
            
            # Check if any tests failed
            total_failed = sum(suite.failed_tests for suite in test_suites)
            total_errors = sum(suite.error_tests for suite in test_suites)
            
            if total_failed > 0 or total_errors > 0:
                return CIResult(
                    success=False,
                    message=f"CI pipeline failed: {total_failed} failed tests, {total_errors} errors",
                    test_suites=test_suites,
                    overall_coverage=overall_coverage,
                    total_duration_seconds=time.time() - start_time
                )
            
            # Success
            total_tests = sum(suite.total_tests for suite in test_suites)
            total_passed = sum(suite.passed_tests for suite in test_suites)
            
            log_event("ci_pipeline_completed", {
                "success": True,
                "total_tests": total_tests,
                "total_passed": total_passed,
                "coverage_percentage": overall_coverage.coverage_percentage if overall_coverage else 0,
                "total_duration_seconds": time.time() - start_time
            })
            
            return CIResult(
                success=True,
                message=f"CI pipeline passed: {total_passed}/{total_tests} tests, coverage {overall_coverage.coverage_percentage:.1f}%" if overall_coverage else f"CI pipeline passed: {total_passed}/{total_tests} tests",
                test_suites=test_suites,
                overall_coverage=overall_coverage,
                total_duration_seconds=time.time() - start_time
            )
            
        except Exception as e:
            log_event("ci_pipeline_error", {
                "error": str(e),
                "duration_seconds": time.time() - start_time
            })
            
            return CIResult(
                success=False,
                message=f"CI pipeline error: {str(e)}",
                test_suites=test_suites,
                overall_coverage=overall_coverage,
                total_duration_seconds=time.time() - start_time
            )
    
    def run_smoke_test_pipeline(self) -> CIResult:
        """Run smoke test pipeline for quick validation."""
        start_time = time.time()
        
        log_event("smoke_test_pipeline_started", {
            "test_dir": str(self.test_dir)
        })
        
        try:
            # Run only smoke tests
            smoke_suite = self.test_runner.run_smoke_tests()
            
            success = smoke_suite.failed_tests == 0 and smoke_suite.error_tests == 0
            
            log_event("smoke_test_pipeline_completed", {
                "success": success,
                "total_tests": smoke_suite.total_tests,
                "passed_tests": smoke_suite.passed_tests,
                "failed_tests": smoke_suite.failed_tests,
                "duration_seconds": time.time() - start_time
            })
            
            return CIResult(
                success=success,
                message=f"Smoke test pipeline {'passed' if success else 'failed'}: {smoke_suite.passed_tests}/{smoke_suite.total_tests} tests",
                test_suites=[smoke_suite],
                total_duration_seconds=time.time() - start_time
            )
            
        except Exception as e:
            log_event("smoke_test_pipeline_error", {
                "error": str(e),
                "duration_seconds": time.time() - start_time
            })
            
            return CIResult(
                success=False,
                message=f"Smoke test pipeline error: {str(e)}",
                total_duration_seconds=time.time() - start_time
            )


def run_tests(
    test_dir: Path,
    test_pattern: str = "*",
    verbose: bool = True
) -> TestSuiteResult:
    """Run tests in the specified directory."""
    runner = TestRunner(test_dir)
    return runner.run_tests(test_pattern, verbose)


def run_tests_with_coverage(
    test_dir: Path,
    test_pattern: str = "*",
    coverage_file: Optional[Path] = None
) -> Tuple[TestSuiteResult, Optional[CoverageResult]]:
    """Run tests with coverage analysis."""
    runner = TestRunner(test_dir)
    return runner.run_tests_with_coverage(test_pattern, coverage_file)


def run_ci_pipeline(
    test_dir: Path,
    coverage_threshold: float = 80.0,
    include_coverage: bool = True
) -> CIResult:
    """Run the complete CI pipeline."""
    manager = CIManager(test_dir, coverage_threshold)
    return manager.run_ci_pipeline(include_coverage)


def run_smoke_tests(test_dir: Path) -> CIResult:
    """Run smoke tests for quick validation."""
    manager = CIManager(test_dir)
    return manager.run_smoke_test_pipeline()


def get_coverage_level(coverage_percentage: float) -> CoverageLevel:
    """Get coverage level based on percentage."""
    if coverage_percentage < 50:
        return CoverageLevel.LOW
    elif coverage_percentage < 80:
        return CoverageLevel.MEDIUM
    elif coverage_percentage < 95:
        return CoverageLevel.HIGH
    else:
        return CoverageLevel.EXCELLENT
