import aria2p.client
from dataclasses import dataclass, field
from aiohttp import ClientSession
from rich.console import Console
import asyncio

console: Console = Console()


@dataclass
class EpisodeJob:  # DTO class
    id: str
    pending: list[str]
    future: asyncio.Future
    completed: list[str] = field(default_factory=list)


class Aria2cMonitor:
    def __init__(self, client: aria2p.Client, poll_interval: float = 0.02) -> None:

        self.client = client
        self.poll_interval = poll_interval
        self.jobs: dict[asyncio.Future, EpisodeJob] = {}
        self._wake: asyncio.Event = asyncio.Event()
        self._stop: asyncio.Event = asyncio.Event()

    async def wait(self, id: str, gids: list[str]) -> None:
        """Registers the gids for monitoring and waits for it's future to be resolved"""

        loop: asyncio.AbstractEventLoop = asyncio.get_running_loop()

        future: asyncio.Future = loop.create_future()

        job: EpisodeJob = EpisodeJob(id=id, pending=gids, future=future)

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

                try:
                    await self._wake.wait()

                except Exception as e:
                    print(f"Exception Name: {e}")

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
        pass

    async def _poll(self, gids: list[EpisodeJob]) -> None:
        """query"""
        pass

    pass


async def main():
    console.print("Hello")


if __name__ == "__main__":
    asyncio.run(main())
