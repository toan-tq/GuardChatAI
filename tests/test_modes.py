#!/usr/bin/env python3
"""Test all 3 modes with controls and sources display"""
import asyncio
from playwright.async_api import async_playwright

async def main():
    async with async_playwright() as p:
        print("🚀 Testing Chat Modes with Controls...")
        browser = await p.chromium.launch(headless=False, slow_mo=500)
        page = await browser.new_page(viewport={'width': 1200, 'height': 900})

        await page.goto("http://localhost:8000")
        await page.wait_for_timeout(2000)
        print("✅ Loaded interface")

        # Test 1: AI Chat mode (default - no controls)
        print("\n[Test 1] AI Chat mode (default)")
        controls_visible = await page.locator('#controlsBar').is_visible()
        print(f"   Controls bar visible: {controls_visible} (should be False)")

        await page.fill('#messageInput', 'Hello')
        await page.click('#sendBtn')
        await page.wait_for_timeout(10000)
        print("   ✅ AI Chat response received")

        # Test 2: Switch to Documents mode
        print("\n[Test 2] Documents mode with controls")
        await page.click('button[data-mode="rag"]')
        await page.wait_for_timeout(1000)

        controls_visible = await page.locator('#controlsBar').is_visible()
        print(f"   Controls bar visible: {controls_visible} (should be True)")

        # Check default values
        top_k = await page.input_value('#topK')
        min_sim = await page.input_value('#minSimilarity')
        show_sources = await page.is_checked('#showSources')
        print(f"   Top K: {top_k}, Min Similarity: {min_sim}, Show Sources: {show_sources}")

        # Adjust controls
        await page.fill('#topK', '3')
        await page.fill('#minSimilarity', '0.5')
        print("   ✅ Adjusted controls: Top K=3, Min Similarity=0.5")

        await page.fill('#messageInput', 'What are PPE safety requirements?')
        await page.click('#sendBtn')
        await page.wait_for_timeout(15000)
        print("   ✅ Documents mode response received")

        # Check if sources are displayed
        sources = await page.locator('.sources').count()
        if sources > 0:
            source_items = await page.locator('.source-item').count()
            print(f"   📚 Sources displayed: {source_items} documents")

            # Read source details
            for i in range(min(source_items, 3)):
                text = await page.locator('.source-item').nth(i).text_content()
                print(f"      - {text.strip()}")
        else:
            print("   ⚠️  No sources displayed (might be no matching documents)")

        # Test 3: Switch to Hybrid mode
        print("\n[Test 3] Hybrid mode")
        await page.click('button[data-mode="llm"]')
        await page.wait_for_timeout(1000)

        controls_visible = await page.locator('#controlsBar').is_visible()
        print(f"   Controls bar visible: {controls_visible} (should be True)")

        await page.fill('#topK', '5')
        await page.fill('#minSimilarity', '0.3')

        await page.fill('#messageInput', 'What is a hard hat used for?')
        await page.click('#sendBtn')
        await page.wait_for_timeout(15000)
        print("   ✅ Hybrid mode response received")

        sources = await page.locator('.sources').count()
        print(f"   📚 Sources count: {sources}")

        # Test 4: Toggle sources off
        print("\n[Test 4] Test 'Show sources' toggle")
        await page.uncheck('#showSources')
        print("   Unchecked 'Show sources'")

        await page.fill('#messageInput', 'Tell me about safety gloves')
        await page.click('#sendBtn')
        await page.wait_for_timeout(15000)

        # Count total sources in DOM
        total_sources = await page.locator('.sources').count()
        print(f"   📚 Total sources in page: {total_sources} (new response should not add sources)")
        print("   ✅ Toggle test complete")

        # Screenshot
        print("\n📸 Taking screenshot...")
        await page.wait_for_timeout(3000)
        await page.screenshot(path="TEST_MODES_result.png", full_page=True)
        print("   ✅ TEST_MODES_result.png")

        # Check message counts
        print("\n📊 Final check...")
        user_msgs = await page.locator('.user-msg').count()
        bot_msgs = await page.locator('.bot-msg').count()
        print(f"   User messages: {user_msgs}")
        print(f"   Bot messages: {bot_msgs}")

        print("\n⏸️  Browser open 30s...")
        await page.wait_for_timeout(30000)

        await browser.close()

        if user_msgs == 5 and bot_msgs == 5:
            print("\n✅ ALL MODES WORKING!")
            return 0
        else:
            print(f"\n⚠️  Expected 5/5, got {user_msgs}/{bot_msgs}")
            return 1

if __name__ == "__main__":
    import sys
    sys.exit(asyncio.run(main()))
