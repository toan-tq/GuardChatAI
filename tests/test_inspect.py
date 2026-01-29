#!/usr/bin/env python3
"""Test modes for user to inspect - browser stays open"""
import asyncio
from playwright.async_api import async_playwright

async def main():
    async with async_playwright() as p:
        print("🚀 Opening browser for inspection...")
        browser = await p.chromium.launch(headless=False, slow_mo=300)
        page = await browser.new_page(viewport={'width': 1200, 'height': 900})

        await page.goto("http://localhost:8000")
        await page.wait_for_timeout(2000)
        print("✅ Loaded interface")

        # Test AI Chat (no controls)
        print("\n[1] AI Chat mode - no controls bar")
        await page.click('button[data-mode="direct"]')
        await page.wait_for_timeout(1000)
        controls_visible = await page.locator('#controlsBar').is_visible()
        print(f"   Controls visible: {controls_visible}")

        # Test Documents mode
        print("\n[2] Documents mode - controls bar appears")
        await page.click('button[data-mode="rag"]')
        await page.wait_for_timeout(1000)
        controls_visible = await page.locator('#controlsBar').is_visible()
        print(f"   Controls visible: {controls_visible}")

        top_k = await page.input_value('#topK')
        min_sim = await page.input_value('#minSimilarity')
        show_src = await page.is_checked('#showSources')
        print(f"   Top K: {top_k}, Min Similarity: {min_sim}, Show Sources: {show_src}")

        # Test Hybrid mode
        print("\n[3] Hybrid mode - controls bar stays")
        await page.click('button[data-mode="llm"]')
        await page.wait_for_timeout(1000)
        controls_visible = await page.locator('#controlsBar').is_visible()
        print(f"   Controls visible: {controls_visible}")

        # Send a test message in Hybrid mode
        print("\n[4] Sending test message in Hybrid mode...")
        await page.fill('#topK', '5')
        await page.fill('#minSimilarity', '0.3')
        await page.check('#showSources')

        await page.fill('#messageInput', 'What are PPE safety requirements?')
        await page.click('#sendBtn')

        print("   Waiting for response...")
        await page.wait_for_timeout(15000)

        # Check if response arrived
        bot_msgs = await page.locator('.bot-msg').count()
        print(f"   Bot messages: {bot_msgs}")

        # Check sources
        sources = await page.locator('.sources').count()
        if sources > 0:
            items = await page.locator('.source-item').count()
            print(f"   📚 Sources displayed: {items} items")
            for i in range(min(items, 3)):
                text = await page.locator('.source-item').nth(i).text_content()
                print(f"      - {text.strip()}")
        else:
            print(f"   📚 No sources (maybe no documents indexed)")

        print("\n" + "="*60)
        print("🔍 Browser stays OPEN for your inspection")
        print("   - Check controls bar visibility")
        print("   - Test switching modes")
        print("   - Adjust Top K and Min Similarity")
        print("   - Toggle Show Sources checkbox")
        print("="*60)
        print("\n⏸️  Press Ctrl+C to close when done inspecting...")

        # Keep browser open indefinitely
        try:
            while True:
                await page.wait_for_timeout(10000)
        except KeyboardInterrupt:
            print("\n👋 Closing browser...")
            await browser.close()

if __name__ == "__main__":
    asyncio.run(main())
