#!/usr/bin/env python3
"""Test light theme UI"""
import asyncio
from playwright.async_api import async_playwright

async def main():
    async with async_playwright() as p:
        print("🎨 Testing Light Theme...")
        browser = await p.chromium.launch(headless=False, slow_mo=500)
        page = await browser.new_page(viewport={'width': 1200, 'height': 900})

        await page.goto("http://localhost:8000")
        await page.wait_for_timeout(2000)
        print("✅ Loaded interface")

        # Send a message to see light theme
        print("\n[1] Testing AI Chat in light theme...")
        await page.fill('#messageInput', 'Explain different types of safety gloves with examples')
        await page.click('#sendBtn')
        await page.wait_for_timeout(15000)

        # Check background colors
        bg_color = await page.evaluate('window.getComputedStyle(document.body).backgroundColor')
        container_bg = await page.evaluate('window.getComputedStyle(document.querySelector(".container")).backgroundColor')

        print(f"\n🎨 Theme Colors:")
        print(f"   Body background: {bg_color}")
        print(f"   Container background: {container_bg}")

        # Screenshot
        await page.screenshot(path="THEME_LIGHT.png", full_page=True)
        print("\n✅ THEME_LIGHT.png")

        # Test mode switching in light theme
        print("\n[2] Testing Documents mode...")
        await page.click('button[data-mode="rag"]')
        await page.wait_for_timeout(1000)
        await page.screenshot(path="THEME_LIGHT_docs_mode.png")
        print("✅ THEME_LIGHT_docs_mode.png")

        # Test collapsed state
        print("\n[3] Testing collapse in light theme...")
        collapse_btn = page.locator('.collapse-btn').first
        if await collapse_btn.count() > 0:
            await collapse_btn.click()
            await page.wait_for_timeout(500)
            await page.screenshot(path="THEME_LIGHT_collapsed.png")
            print("✅ THEME_LIGHT_collapsed.png")

        print("\n⏸️  Browser open 10s to inspect theme...")
        await page.wait_for_timeout(10000)

        await browser.close()
        print("\n✅ Light theme test complete!")

if __name__ == "__main__":
    asyncio.run(main())
