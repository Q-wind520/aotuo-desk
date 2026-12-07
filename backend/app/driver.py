class CdpPageDriver:
    def __init__(self, session) -> None:
        self.session = session

    async def navigate(self, url: str) -> None:
        await self.session.navigate(url)

    async def evaluate(self, expression: str, await_promise: bool = False):
        return await self.session.evaluate(expression, await_promise=await_promise)

    async def click(self, x: int, y: int) -> None:
        await self.session.click(x, y)

    async def type_text(self, text: str) -> None:
        await self.session.insert_text(text)

    async def press(self, key: str) -> None:
        await self.session.press(key)

    async def scroll(self, dy: int) -> None:
        await self.session.scroll(dy)

    async def back(self) -> None:
        await self.session.history("back")

    async def forward(self) -> None:
        await self.session.history("forward")

    async def screenshot(
        self,
        scale: float = 1.0,
        viewport: tuple[int, int] | None = None,
        origin: tuple[int, int] = (0, 0),
    ) -> bytes:
        return await self.session.screenshot(scale=scale, viewport=viewport, origin=origin)
