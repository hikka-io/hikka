from pyinstrument.renderers.html import HTMLRenderer
from fastapi import FastAPI, Request
from app.utils import get_settings
from pyinstrument import Profiler
from datetime import datetime
from typing import Callable
from pathlib import Path
import secrets


# https://blog.balthazar-rouberol.com/how-to-profile-a-fastapi-asynchronous-request
def register_profiling_middleware(app: FastAPI):
    settings = get_settings()

    if not settings.profiling.enabled:
        return

    if settings.profiling.trigger not in ["query", "all"]:
        return

    @app.middleware("http")
    async def profile_request(request: Request, call_next: Callable):
        """
        Profile the current request
        Taken from https://pyinstrument.readthedocs.io/en/latest/guide.html#profile-a-web-request-in-fastapi
        with small improvements.
        """

        profiling_secret = request.query_params.get("profiling_secret", "")

        # Constant time comparison doesn't reveal how much of secret matched
        secret_matches = bool(profiling_secret) and secrets.compare_digest(
            profiling_secret.encode(),
            str(settings.profiling.profiling_secret).encode(),
        )

        if (
            settings.profiling.trigger == "all"
            or settings.profiling.trigger == "query"
            and request.query_params.get("profiling_flag", False)
            and secret_matches
        ):
            with Profiler(interval=0.001, async_mode="enabled") as profiler:
                response = await call_next(request)

            base = Path(settings.profiling.path).resolve()
            path = (base / request.url.path.lstrip("/")).resolve()

            # Request has already run so we just skip saving the profile
            if not path.is_relative_to(base):
                return response

            path.mkdir(parents=True, exist_ok=True)

            timestamp = datetime.now().strftime("%Y-%m-%dT%H-%M-%S")

            with open(f"{path}/{timestamp}_profile.html", "w") as out:
                out.write(profiler.output(renderer=HTMLRenderer()))

            return response

        # Proceed without profiling
        return await call_next(request)
