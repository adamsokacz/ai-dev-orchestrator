#!/usr/bin/env python3
"""
Test Ollama connection and diagnose issues.
"""

import requests
import subprocess
import sys
import time
import json

def test_ollama_installation():
    """Test if Ollama is installed."""
    try:
        result = subprocess.run(['ollama', '--version'], capture_output=True, text=True, timeout=5)
        if result.returncode == 0:
            print(f"✓ Ollama is installed: {result.stdout.strip()}")
            return True
        else:
            print("❌ Ollama is not properly installed")
            return False
    except FileNotFoundError:
        print("❌ Ollama is not installed or not in PATH")
        print("Please install Ollama from https://ollama.ai/")
        return False
    except Exception as e:
        print(f"❌ Error checking Ollama installation: {e}")
        return False

def test_ollama_server():
    """Test if Ollama server is running."""
    try:
        response = requests.get("http://localhost:11434/api/tags", timeout=5)
        if response.status_code == 200:
            print("✓ Ollama server is running")
            return True
        else:
            print(f"❌ Ollama server returned status {response.status_code}")
            return False
    except requests.exceptions.ConnectionError:
        print("❌ Ollama server is not running")
        print("Start it with: ollama serve")
        return False
    except Exception as e:
        print(f"❌ Error connecting to Ollama server: {e}")
        return False

def test_ollama_models():
    """Test available models."""
    try:
        response = requests.get("http://localhost:11434/api/tags", timeout=5)
        if response.status_code == 200:
            data = response.json()
            models = data.get('models', [])
            if models:
                print(f"✓ Found {len(models)} available models:")
                for model in models:
                    name = model.get('name', 'Unknown')
                    size = model.get('size', 0)
                    print(f"  - {name} ({size:,} bytes)")
                return True
            else:
                print("❌ No models found")
                print("Pull a model with: ollama pull gpt-oss:20b")
                return False
        else:
            print(f"❌ Failed to get models: {response.status_code}")
            return False
    except Exception as e:
        print(f"❌ Error getting models: {e}")
        return False

def test_ollama_generate():
    """Test model generation."""
    try:
        # Test with a simple prompt
        payload = {
            "model": "gpt-oss:20b",
            "prompt": "Hello, this is a test.",
            "stream": False
        }
        
        response = requests.post(
            "http://localhost:11434/api/generate",
            json=payload,
            timeout=30
        )
        
        if response.status_code == 200:
            data = response.json()
            response_text = data.get('response', '')
            print(f"✓ Model generation working")
            print(f"Response: {response_text[:100]}...")
            return True
        else:
            print(f"❌ Model generation failed: {response.status_code}")
            print(f"Response: {response.text}")
            return False
    except requests.exceptions.Timeout:
        print("❌ Model generation timed out")
        print("This might indicate the model is too large or slow")
        return False
    except Exception as e:
        print(f"❌ Error testing model generation: {e}")
        return False

def test_ollama_cors():
    """Test CORS configuration."""
    try:
        # Test if CORS is properly configured
        headers = {
            'Origin': 'http://localhost:3000',
            'Access-Control-Request-Method': 'POST',
            'Access-Control-Request-Headers': 'Content-Type'
        }
        
        response = requests.options(
            "http://localhost:11434/api/generate",
            headers=headers,
            timeout=5
        )
        
        if response.status_code == 200:
            print("✓ CORS is properly configured")
            return True
        else:
            print("⚠️  CORS might not be configured")
            print("Start Ollama with: set OLLAMA_ORIGINS=* && ollama serve")
            return False
    except Exception as e:
        print(f"❌ Error testing CORS: {e}")
        return False

def diagnose_common_issues():
    """Diagnose common issues."""
    print("\n" + "="*50)
    print("    Common Issues and Solutions")
    print("="*50)
    
    issues = [
        ("Connection refused", "Ollama server not running", "Run: ollama serve"),
        ("Model not found", "Model not pulled", "Run: ollama pull gpt-oss:20b"),
        ("CORS errors", "CORS not enabled", "Run: set OLLAMA_ORIGINS=* && ollama serve"),
        ("Port 11434 in use", "Another process using port", "Kill process using port 11434"),
        ("Firewall blocking", "Windows Firewall blocking", "Allow Ollama through Windows Firewall"),
        ("Timeout errors", "Model too large/slow", "Try a smaller model or increase timeout"),
        ("Permission denied", "Insufficient permissions", "Run as administrator"),
    ]
    
    for issue, cause, solution in issues:
        print(f"\n🔍 {issue}")
        print(f"   Cause: {cause}")
        print(f"   Solution: {solution}")

def main():
    """Main diagnostic function."""
    print("="*60)
    print("    Ollama Connection Troubleshooter")
    print("="*60)
    print()
    
    tests = [
        ("Ollama Installation", test_ollama_installation),
        ("Ollama Server", test_ollama_server),
        ("Available Models", test_ollama_models),
        ("Model Generation", test_ollama_generate),
        ("CORS Configuration", test_ollama_cors),
    ]
    
    results = []
    for test_name, test_func in tests:
        print(f"[{len(results)+1}/{len(tests)}] Testing {test_name}...")
        try:
            result = test_func()
            results.append((test_name, result))
        except Exception as e:
            print(f"❌ {test_name} test failed: {e}")
            results.append((test_name, False))
        print()
    
    # Summary
    print("="*60)
    print("    Test Results Summary")
    print("="*60)
    
    passed = 0
    for test_name, result in results:
        status = "✓ PASS" if result else "❌ FAIL"
        print(f"{status} {test_name}")
        if result:
            passed += 1
    
    print(f"\nPassed: {passed}/{len(results)} tests")
    
    if passed == len(results):
        print("\n🎉 All tests passed! Ollama connection is working correctly.")
    else:
        print(f"\n⚠️  {len(results) - passed} test(s) failed. See solutions below.")
        diagnose_common_issues()
    
    return passed == len(results)

if __name__ == "__main__":
    try:
        success = main()
        if not success:
            print("\n💡 Quick fixes to try:")
            print("1. Start Ollama: ollama serve")
            print("2. Pull model: ollama pull gpt-oss:20b")
            print("3. Enable CORS: set OLLAMA_ORIGINS=* && ollama serve")
            print("4. Run full launcher: launch_all.bat")
            sys.exit(1)
    except KeyboardInterrupt:
        print("\n✓ Troubleshooting stopped by user")
    except Exception as e:
        print(f"❌ Unexpected error: {e}")
        sys.exit(1)
