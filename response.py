import asyncio

class ResponseListener:
    def __init__(self, page):
        self.page = page
        self.queue = asyncio.Queue()
        self._processor = None
        self.stop_event = asyncio.Event()

    async def _handle_response(self, response):
        await self.queue.put(response)

    async def get_results(self):
        return []

    async def start(self):
        self.queue = asyncio.Queue()
        self._processor = asyncio.create_task(self._process())
        self.page.on("response", self._handle_response)

    async def stop(self):
        self.page.remove_listener("response", self._handle_response)
        await self.queue.put(None)
        await self.queue.join()
        await self._processor
        return await self.get_results()

    async def _process(self):
        while True:
            response = await self.queue.get()
            if response is None:
                self.queue.task_done()
                break
            try:
                await self.on_response(response)
            except:
                pass

            self.queue.task_done()

    async def on_response(self, response):
        pass