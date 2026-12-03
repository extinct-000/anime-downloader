from Downloader import download
import aria2p.client
from dataclasses import dataclass, field
from aiohttp import ClientSession
from rich.console import Console
import asyncio

console: Console = Console()

STATUS_KEYS = [
    "gid",
    "status",
    "completedLength",
    "totalLength",
    "downloadSpeed",
]

TERMINAL_STATES = {"complete", "error", "removed"}

WAITING: dict[str, str | list[list[str]]] = {
    "methodName": "aria2.tellActive",
    "params": [STATUS_KEYS],
}


@dataclass
class EpisodeJob:  # DTO class
    id: str
    gids: set[str]
    future: asyncio.Future
    pending: set[str] = field(init=False)
    completed: dict[str, int] = field(default_factory=dict)
    failed: list[str] = field(default_factory=list)
    totals: dict[str, int] = field(default_factory=dict)

    speed: int = 0

    def begin_poll(self):
        self.speed = 0
        self.failed.clear()

    def update_download(self, download):

        gid = download["gid"]

        completed = int(download.get("completedLength") or 0)
        total = int(download.get("totalLength") or 0)

        status = download.get("status")

        self.completed[gid] = completed

        if total > 0:
            self.totals[gid] = total

        if status == "active":
            self.speed += int(download.get("downloadSpeed") or 0)

        if status in TERMINAL_STATES:
            self.pending.discard(gid)

        if status != "complete":
            self.failed.append(f"{gid}: {status} {download.get('message')}")

    def __post_init__(self):
        self.pending = set(self.gids)


class Aria2cMonitor:
    def __init__(self, client: aria2p.Client, poll_interval: float = 0.02) -> None:

        self._client = client
        self.poll_interval = poll_interval
        self.jobs: dict[asyncio.Future, EpisodeJob] = {}
        self._wake: asyncio.Event = asyncio.Event()
        self._stop: asyncio.Event = asyncio.Event()

    async def wait(self, id: str, gids: list[str]) -> None:
        """Registers the gids for monitoring and waits for it's future to be resolved"""

        loop: asyncio.AbstractEventLoop = asyncio.get_running_loop()

        future: asyncio.Future = loop.create_future()

        job: EpisodeJob = EpisodeJob(id=id, gids=set(gids), future=future)

        self.jobs[future] = job

        self._wake.set()

        try:
            await future
        finally:
            self.jobs.pop(future, None)

    async def run(self) -> None:
        """query"""

        while not self._stop.is_set():
            active_jobs = list(
                filter(lambda job: not job.future.done(), self.jobs.values())
            )

            if not active_jobs:
                self._wake.clear()

                await self._wake.wait()

                continue

            try:
                await self._poll(active_jobs)

            except asyncio.CancelledError:
                pass

            except Exception as e:
                print(f"Aria2c Polling Failed: {e}")

            try:
                await asyncio.wait_for(self._stop.wait(), timeout=self.poll_interval)

            except asyncio.CancelledError:
                pass

        for job in self.jobs.values():
            if not job.future.done():
                job.future.set_exception(RuntimeError("Aria2 Monitor Stopped"))

    async def close(self) -> None:
        """Performs cleanup"""
        self._wake.set()
        self._stop.set()

    async def _multicall(self, calls):
        return await asyncio.to_thread(
            self._client.multicall,
            calls,
        )

    @staticmethod
    def _unwrap(result):
        """Unwrap one system.multicall result."""

        if isinstance(result, list) and len(result) == 1:
            return result[0]

        return result

    @staticmethod
    def _number(value):
        try:
            return int(value or 0)
        except (TypeError, ValueError):
            return 0

    async def _poll(self, jobs: list[EpisodeJob]) -> None:
        """Performs polling on aria2c daemon"""
        gid_to_job: dict[str, EpisodeJob] = {}  # = {
        #     gid: job for job in jobs for gid in job.pending
        # }

        for job in jobs:
            job.begin_poll()
            for gid in job.pending:
                gid_to_job[gid] = job

        if not gid_to_job:
            return

        calls = [
            {"methodName": "aria2.tellActive", "params": [STATUS_KEYS]},
            {
                "methodName": "aria2.tellWaiting",
                "params": [0, len(gid_to_job), STATUS_KEYS],
            },
        ]

        result = await self._multicall(calls)

        active = self._unwrap(result[0]) or []
        waiting = self._unwrap(result[1]) or []

        seen_gids = set()

        for download in (*active, *waiting):
            gid = download["gid"]
            job = gid_to_job.get(gid)

            if job is not None:
                job.update_download(download)
                seen_gids.add(gid)

        missing = gid_to_job.keys() - seen_gids

        if missing:
            calls = [
                {
                    "methodName": "aria2.tellStatus",
                    "params": [gid, STATUS_KEYS],
                }
                for gid in missing
            ]

            results = await self._multicall(calls)

            for gid, download in zip(missing, results):
                download = self._unwrap(download)

                job: EpisodeJob = gid_to_job[gid]

                if isinstance(download, dict) and "gid" in download:
                    job.update_download(download)
                else:
                    job.failed.append(f"{gid}: unable to retrieve status : {download}")
                    job.pending.discard(gid)

                pass

    pass


async def main():
    console.print("Hello")


if __name__ == "__main__":
    asyncio.run(main())
