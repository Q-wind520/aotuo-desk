class CdpPageDriver:
    def __init__(self, session) -> None:
        self.session = session

    async def navigate(self, url: str) -> None:
        await self.session.navigate(url)

    async def evaluate(self, expression: str):
        return await self.session.evaluate(expression)

    async def click(self, x: int, y: int) -> None:
        await self.session.click(x, y)

    async def type_text(self, text: str) -> None:
        await self.session.insert_text(text)

    async def press(self, key: str) -> None:
        await self.session.press(key)

    async def screenshot(self) -> bytes:
        return await self.session.screenshot()
