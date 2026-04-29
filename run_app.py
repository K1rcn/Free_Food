#!/usr/bin/env python
"""Test runner for LANGAR app"""
import sys
import os

# Add app directory to path
sys.path.insert(0, 'd:\\LANGAR')

try:
    from app import app
    print("✓ App imported successfully")
    print("✓ Flask configured")
    print("\n🚀 Starting LANGAR Food Distribution App...")
    print("📍 Navigate to: http://localhost:5000")
    print("Press Ctrl+C to stop\n")
    app.run(debug=True, port=5000, use_reloader=False)
except Exception as e:
    print(f"✗ Error: {e}")
    import traceback
    traceback.print_exc()
    sys.exit(1)
