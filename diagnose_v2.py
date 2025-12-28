import subprocess
import sys
import json
import urllib.request

print("--- DIAGNOSTIC START ---")

# 1. Test CLI
print("\n[1] Testing 'ollama list' via subprocess...")
try:
    result = subprocess.run(["ollama", "list"], capture_output=True, text=True)
    if result.returncode == 0:
        print(f"SUCCESS. Output:\n{result.stdout[:200]}...")
    else:
        print(f"FAILED. Return code: {result.returncode}. Stderr: {result.stderr}")
except Exception as e:
    print(f"EXCEPTION calling binary: {e}")

# 2. Test HTTP (127.0.0.1)
print("\n[2] Testing HTTP 127.0.0.1:11434/api/tags...")
try:
    with urllib.request.urlopen("http://127.0.0.1:11434/api/tags", timeout=2) as response:
        if response.status == 200:
            data = json.load(response)
            print(f"SUCCESS. Models found: {[m['name'] for m in data.get('models', [])]}")
        else:
            print(f"FAILED. Status: {response.status}")
except Exception as e:
    print(f"EXCEPTION connecting to HTTP: {e}")

# 3. Test Library
print("\n[3] Testing 'ollama' python library...")
try:
    import ollama
    models = ollama.list()
    print(f"SUCCESS. Models: {models}")
except ImportError:
    print("FAILED. Library not installed.")
except Exception as e:
    print(f"EXCEPTION using library: {e}")

print("\n--- DIAGNOSTIC END ---")
