from contextlib import AsyncExitStack

from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from pipecat.runner.run import app as runner_app
from pipecat.runner.types import RunnerArguments
from pipecat.runner.utils import create_transport
from pipecat.transports.base_transport import TransportParams
from pipecat.workers.runner import WorkerRunner

from app.mcp_client import open_mcp_tools
from app.pipeline import build_worker

runner_app.mount("/static", StaticFiles(directory="app/static"), name="static")


@runner_app.get("/")
async def index():
    return FileResponse("app/static/index.html")


async def bot(runner_args: RunnerArguments) -> None:
    """Entry point discovered by Pipecat's dev runner (pipecat.runner.run.main)."""
    transport_params = {
        "webrtc": lambda: TransportParams(
            audio_in_enabled=True,
            audio_out_enabled=True,
        ),
    }
    transport = await create_transport(runner_args, transport_params)

    async with AsyncExitStack() as stack:
        mcp_tools = await open_mcp_tools(stack)
        worker = await build_worker(transport, mcp_tools)

        runner = WorkerRunner(handle_sigint=False)
        await runner.add_workers(worker)
        await runner.run()


if __name__ == "__main__":
    from pipecat.runner.run import main

    main()
