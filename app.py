"""
app.py — Application Entry Point
Run with: python app.py
"""
from app import create_app

flask_app = create_app()

if __name__ == "__main__":
    flask_app.run(debug=True, host="0.0.0.0", port=5000)
