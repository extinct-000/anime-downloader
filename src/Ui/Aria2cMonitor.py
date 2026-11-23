        """Registers the gids for monitoring and waits for it's future to be resolved"""

        loop: asyncio.AbstractEventLoop = asyncio.get_running_loop()

        future: asyncio.Future = loop.create_future()

        job: EpisodeJob = EpisodeJob(name="", pending=gids)

        self.jobs[future] = job

        self._wake.set()
