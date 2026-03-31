"""
LLM-in-Sandbox Dashboard - Web-based Agent Observation & Monitoring UI
"""
from pathlib import Path


def start_dashboard(
    host: str = "0.0.0.0",
    port: int = 8501,
    output_dir: str = None,
):
    """Launch the dashboard web server.

    Args:
        host: Host to bind to (default: 0.0.0.0)
        port: Port to bind to (default: 8501)
        output_dir: Root directory containing agent output runs (default: ./output)
    """
    try:
        import uvicorn
    except ImportError:
        raise ImportError(
            "Dashboard dependencies not installed. "
            "Install with: pip install llm-in-sandbox[dashboard]"
        )

    from .app import create_app

    output_root = Path(output_dir) if output_dir else Path.cwd() / "output"
    app = create_app(output_root)

    print(f"\n  LLM-in-Sandbox Dashboard")
    print(f"  http://{host}:{port}\n")
    print(f"  Output directory: {output_root}\n")

    uvicorn.run(app, host=host, port=port, log_level="info")
