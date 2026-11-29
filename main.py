"""Entrypoint locale e serverless (Vercel importa `app` da qui)."""

from app import create_app

app = create_app()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8080, debug=app.config.get("DEBUG", False))
