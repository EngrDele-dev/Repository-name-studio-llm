import asyncio
from typing import AsyncGenerator
from playwright.async_api import async_playwright
from .config import get_settings

settings = get_settings()

async def ask_studio(prompt: str) -> AsyncGenerator[str, None]:
    for attempt in range(settings.MAX_RETRIES):
        try:
            async with async_playwright() as p:
                browser = await p.chromium.launch(headless=settings.HEADLESS)
                page = await (await browser.new_context()).new_page()
                await page.goto(settings.STUDIO_URL, wait_until="networkidle", timeout=30000)
                await page.fill(settings.INPUT_SELECTOR, prompt)
                await page.click(settings.SUBMIT_SELECTOR)

                last_text = ""
                start_time = asyncio.get_event_loop().time()
                while asyncio.get_event_loop().time() - start_time < settings.TIMEOUT_SEC:
                    try:
                        await page.wait_for_selector(settings.RESPONSE_SELECTOR, timeout=1000)
                        text = (await page.text_content(settings.RESPONSE_SELECTOR)).strip()
                        if text and text != last_text and len(text) > len(last_text):
                            chunk = text[len(last_text):]
                            last_text = text
                            yield chunk
                    except:
                        await asyncio.sleep(0.8)
                await browser.close()
                return
        except Exception as e:
            if attempt == settings.MAX_RETRIES - 1:
                raise e
            await asyncio.sleep(2 ** attempt)
