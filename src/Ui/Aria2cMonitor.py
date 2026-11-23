import aria2p.client
from dataclasses import dataclass, field
from aiohttp import ClientSession
from rich.console import Console
import asyncio

console: Console = Console()


@dataclass
class EpisodeJob:  # DTO class
    name: str
    pending: list[str]
    future: asyncio.Future
    completed: list[str] = field(default_factory=list)


class Aria2cMonitor:
    def __init__(self, client: aria2p.Client, poll_interval: float = 0.02):

        self.client = client
        self.poll_interval = poll_interval
        self.jobs: dict[asyncio.Future, EpisodeJob] = {}
        self._wake: asyncio.Event = asyncio.Event()
        self._stop: asyncio.Event = asyncio.Event()

    async def wait(self, gids: list[str]):
        """Registers the gids for monitoring and waits for it's future to be resolved"""

        loop: asyncio.AbstractEventLoop = asyncio.get_running_loop()

        future: asyncio.Future = loop.create_future()

        job: EpisodeJob = EpisodeJob(name="", pending=gids, future=future)

        self.jobs[future] = job

        self._wake.set()

        try:
            await future
        finally:
            self.jobs.pop(future, None)

    async def run(self):
        """query"""
        pass

    async def close(self):
        """query"""
        self._wake.set()
        self._stop.set()
        pass

    async def _poll(self):
        """query"""
        pass

    pass


async def main():
    console.print("Hello")


if __name__ == "__main__":
    asyncio.run(main())
