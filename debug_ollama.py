import sys
print("Python executable:", sys.executable)
try:
    import ollama
    print("Ollama module imported.")
except ImportError:
    print("Failed to import ollama module.")
    sys.exit(1)

import requests
try:
    print("Checking localhost:11434...")
    r = requests.get("http://localhost:11434")
    print(f"Ollama server status: {r.status_code} - {r.text}")
except Exception as e:
    print(f"Could not connect to Ollama server: {e}")

try:
    print("Listing models via library...")
    models = ollama.list()
    print(f"Models: {models}")
except Exception as e:
    print(f"Library list failed: {e}")
