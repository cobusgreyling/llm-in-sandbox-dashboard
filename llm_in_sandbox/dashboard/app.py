"""
FastAPI application for the LLM-in-Sandbox Dashboard.
"""
import asyncio
import json
import os
import threading
import datetime
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import HTMLResponse, FileResponse, JSONResponse
from fastapi.templating import Jinja2Templates

from .services import (
    discover_trajectories,
    load_trajectory,
    list_containers,
    discover_output_files,
    get_file_path,
)
from .ws_manager import manager


def create_app(output_root: Path) -> FastAPI:
    app = FastAPI(title="LLM-in-Sandbox Dashboard")
    templates_dir = Path(__file__).parent / "templates"
    templates = Jinja2Templates(directory=str(templates_dir))

    # Track active runs: run_id -> {"thread": Thread, "cancel": Event}
    active_runs = {}

    @app.on_event("startup")
    async def startup():
        manager.set_loop(asyncio.get_event_loop())

    # ── Pages ──────────────────────────────────────────────────────

    @app.get("/", response_class=HTMLResponse)
    async def index(request: Request):
        trajectories = discover_trajectories(output_root)
        containers = list_containers()
        return templates.TemplateResponse("index.html", {
            "request": request,
            "trajectories": trajectories[:10],
            "total_trajectories": len(trajectories),
            "containers": containers,
            "active_runs": list(active_runs.keys()),
        })

    @app.get("/trajectories", response_class=HTMLResponse)
    async def trajectories_page(request: Request):
        trajectories = discover_trajectories(output_root)
        return templates.TemplateResponse("trajectories.html", {
            "request": request,
            "trajectories": trajectories,
        })

    @app.get("/trajectories/{run_id}", response_class=HTMLResponse)
    async def trajectory_detail_page(request: Request, run_id: str):
        data = load_trajectory(output_root, run_id)
        if data is None:
            return HTMLResponse("<h1>Trajectory not found</h1>", status_code=404)
        return templates.TemplateResponse("trajectory_detail.html", {
            "request": request,
            "run_id": run_id,
            "trajectory": data,
        })

    @app.get("/live", response_class=HTMLResponse)
    async def live_page(request: Request):
        return templates.TemplateResponse("live.html", {
            "request": request,
            "active_runs": list(active_runs.keys()),
        })

    @app.get("/launch", response_class=HTMLResponse)
    async def launch_page(request: Request):
        return templates.TemplateResponse("launch.html", {
            "request": request,
        })

    @app.get("/containers", response_class=HTMLResponse)
    async def containers_page(request: Request):
        containers = list_containers()
        return templates.TemplateResponse("containers.html", {
            "request": request,
            "containers": containers,
        })

    @app.get("/gallery", response_class=HTMLResponse)
    async def gallery_page(request: Request):
        trajectories = discover_trajectories(output_root)
        gallery = []
        for t in trajectories:
            files = discover_output_files(output_root, t["run_id"])
            if files:
                gallery.append({"run_id": t["run_id"], "problem": t["problem_statement"], "files": files})
        return templates.TemplateResponse("gallery.html", {
            "request": request,
            "gallery": gallery,
        })

    # ── API endpoints ─────────────────────────────────────────────

    @app.get("/api/trajectories")
    async def api_trajectories():
        return discover_trajectories(output_root)

    @app.get("/api/trajectories/{run_id}")
    async def api_trajectory(run_id: str):
        data = load_trajectory(output_root, run_id)
        if data is None:
            return JSONResponse({"error": "not found"}, status_code=404)
        return data

    @app.get("/api/containers")
    async def api_containers():
        return list_containers()

    @app.get("/api/gallery/{run_id}")
    async def api_gallery(run_id: str):
        return discover_output_files(output_root, run_id)

    @app.get("/api/files/{run_id}/{file_path:path}")
    async def serve_file(run_id: str, file_path: str):
        resolved = get_file_path(output_root, run_id, file_path)
        if resolved is None:
            return JSONResponse({"error": "not found"}, status_code=404)
        return FileResponse(str(resolved))

    @app.post("/api/launch")
    async def api_launch(request: Request):
        """Launch an agent run. Returns a run_id for WebSocket monitoring."""
        try:
            body = await request.json()
        except Exception:
            return JSONResponse({"error": "invalid JSON"}, status_code=400)

        query = body.get("query", "").strip()
        if not query:
            return JSONResponse({"error": "query is required"}, status_code=400)

        llm_name = body.get("llm_name", "")
        if not llm_name:
            return JSONResponse({"error": "llm_name is required"}, status_code=400)

        # Generate run_id
        timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        run_id = timestamp

        cancel_event = threading.Event()
        active_runs[run_id] = {"cancel": cancel_event}

        def _run_agent():
            try:
                _launch_agent_in_thread(
                    run_id=run_id,
                    query=query,
                    llm_name=llm_name,
                    docker_image=body.get("docker_image", "cdx123/llm-in-sandbox:v0.1"),
                    max_steps=int(body.get("max_steps", 100)),
                    temperature=float(body.get("temperature", 1.0)),
                    max_token_limit=int(body.get("max_token_limit", 64000)),
                    input_dir=body.get("input_dir"),
                    output_root=output_root,
                    llm_base_url=body.get("llm_base_url"),
                    api_key=body.get("api_key"),
                    prompt_config=body.get("prompt_config"),
                    cancel_event=cancel_event,
                )
            except Exception as e:
                manager.broadcast_from_thread(run_id, {
                    "type": "error",
                    "message": str(e),
                })
            finally:
                manager.broadcast_from_thread(run_id, {"type": "done"})
                active_runs.pop(run_id, None)

        t = threading.Thread(target=_run_agent, daemon=True)
        t.start()
        active_runs[run_id]["thread"] = t

        return {"run_id": run_id}

    @app.post("/api/cancel/{run_id}")
    async def api_cancel(run_id: str):
        if run_id in active_runs:
            active_runs[run_id]["cancel"].set()
            return {"status": "cancelled"}
        return JSONResponse({"error": "run not found"}, status_code=404)

    # ── WebSocket ─────────────────────────────────────────────────

    @app.websocket("/ws/live/{run_id}")
    async def ws_live(websocket: WebSocket, run_id: str):
        await manager.connect(websocket, run_id)
        try:
            while True:
                await websocket.receive_text()
        except WebSocketDisconnect:
            await manager.disconnect(websocket, run_id)

    @app.websocket("/ws/containers")
    async def ws_containers(websocket: WebSocket):
        await manager.connect(websocket, "__containers__")
        try:
            while True:
                containers = list_containers()
                await websocket.send_json(containers)
                await asyncio.sleep(3)
        except WebSocketDisconnect:
            await manager.disconnect(websocket, "__containers__")

    return app


def _launch_agent_in_thread(
    run_id: str,
    query: str,
    llm_name: str,
    docker_image: str,
    max_steps: int,
    temperature: float,
    max_token_limit: int,
    input_dir: Optional[str],
    output_root: Path,
    llm_base_url: Optional[str],
    api_key: Optional[str],
    prompt_config: Optional[str],
    cancel_event: threading.Event,
):
    """Run the agent synchronously in a thread, broadcasting steps via WebSocket."""
    from ..agent import Agent, AgentArgs
    from ..docker_runtime import DockerRuntime
    from ..cli import get_default_config_path, load_prompt_config

    # Set API keys
    if api_key:
        os.environ["OPENAI_API_KEY"] = str(api_key)
        os.environ["ANTHROPIC_API_KEY"] = str(api_key)
    if llm_base_url:
        os.environ["LLM_BASE_URL"] = llm_base_url

    # Load prompt config
    config_path = prompt_config if prompt_config else str(get_default_config_path())
    config = load_prompt_config(config_path)
    system_prompt = config.get("system_prompt", "")
    instance_prompt = config.get("instance_prompt", "")

    # Auto-add prefix
    if not llm_name.startswith(("openai/", "anthropic/", "azure/", "hosted_vllm/")):
        llm_name = f"openai/{llm_name}"

    # Output directory
    out_dir = output_root / run_id
    out_dir.mkdir(parents=True, exist_ok=True)

    # Docker runtime
    runtime = DockerRuntime(docker_image=docker_image, repo_path="/testbed")
    runtime.run("mkdir -p /testbed/input /testbed/output")

    if input_dir and os.path.isdir(input_dir):
        runtime.copy_dir_to_container(input_dir, "/testbed/input")

    def on_step(step_record, step_count):
        """Callback invoked after each agent step."""
        manager.broadcast_from_thread(run_id, {
            "type": "step",
            "step": step_record.to_dict(),
            "step_number": step_count,
        })

    try:
        agent_args = AgentArgs(
            system_prompt=system_prompt,
            instance_prompt=instance_prompt,
            llm_name=llm_name,
            llm_base_url=llm_base_url or os.environ.get("LLM_BASE_URL"),
            output_dir=str(out_dir),
        )
        agent = Agent(args=agent_args)

        trajectory = agent.run(
            runtime=runtime,
            problem_statement=query,
            max_steps=max_steps,
            temperature=temperature,
            max_token_limit=max_token_limit,
            on_step=on_step,
            cancel_event=cancel_event,
        )

        # Copy output files
        files_dir = out_dir / "files"
        files_dir.mkdir(parents=True, exist_ok=True)
        try:
            runtime.copy_from_container("/testbed/output", str(files_dir))
        except Exception:
            pass

        # Save trajectory
        import json
        with open(out_dir / "trajectory.json", "w") as f:
            json.dump(trajectory.to_dict(), f, indent=2, ensure_ascii=False)

    finally:
        runtime.close()
