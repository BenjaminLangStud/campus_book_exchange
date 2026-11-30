"""Command-line entry point for running the application."""

from .app import create_app


def main() -> None:
    """Run the Flask development server."""
    create_app().run()


if __name__ == "__main__":
    main()
