"""
ATRA SAAS LAUNCHER
Run this file to start the platform.
"""

import sys
from pathlib import Path

# Add 'src' to the system path so imports work correctly
project_root = Path(__file__).resolve().parent
sys.path.append(str(project_root / "src"))

try:
    from src.app import app

    print("=" * 60)
    print("🚀 ATRA SaaS v1 Starting...")
    print("🔗 Open your browser: http://localhost:8050")
    print("=" * 60)

    # Run in debug mode for development
    app.run_server(debug=True, port=8050)

except ImportError as e:
    print("❌ Error: Could not import source files.")
    print(f"Details: {e}")
    print("Make sure you are running this from the 'Atra_SaaS_v1' folder.")
