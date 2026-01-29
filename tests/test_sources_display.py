#!/usr/bin/env python3
"""Test sources display with similarity scores"""
import asyncio
from playwright.async_api import async_playwright

async def main():
    async with async_playwright() as p:
        print("🚀 Testing Sources Display...")
        browser = await p.chromium.launch(headless=False, slow_mo=500)
        page = await browser.new_page(viewport={'width': 1200, 'height': 900})

        await page.goto("http://localhost:8000")
        await page.wait_for_timeout(2000)

        # Switch to Hybrid mode
        print("\n📌 Switching to Hybrid mode...")
        await page.click('button[data-mode="llm"]')
        await page.wait_for_timeout(1000)

        # Ensure show sources is checked
        await page.check('#showSources')

        # Set Top K to get more sources
        await page.fill('#topK', '5')
        await page.fill('#minSimilarity', '0.2')
        print("   Top K: 5, Min Similarity: 0.2, Show Sources: ON")

        # Ask a question that should match documents
        print("\n❓ Asking about safety...")
        await page.fill('#messageInput', 'What are the PPE requirements for working with chemicals?')
        await page.click('#sendBtn')
        await page.wait_for_timeout(15000)

        # Check sources
        sources_count = await page.locator('.sources').count()
        print(f"\n📚 Sources blocks: {sources_count}")

        if sources_count > 0:
            # Get source items
            items_count = await page.locator('.source-item').count()
            print(f"📄 Source items: {items_count}")

            for i in range(items_count):
                text = await page.locator('.source-item').nth(i).text_content()
                print(f"   {i+1}. {text.strip()}")

            # Check similarity badges
            high_sim = await page.locator('.similarity.high').count()
            medium_sim = await page.locator('.similarity.medium').count()
            low_sim = await page.locator('.similarity.low').count()
            print(f"\n🎯 Similarity distribution:")
            print(f"   🟢 High (≥70%): {high_sim}")
            print(f"   🟡 Medium (50-69%): {medium_sim}")
            print(f"   🔴 Low (<50%): {low_sim}")

        # Screenshot at current position
        print("\n📸 Taking screenshots...")
        await page.screenshot(path="SOURCES_view.png")
        print("   ✅ SOURCES_view.png")

        # Scroll to show sources better
        await page.evaluate("document.querySelector('.messages').scrollTop = document.querySelector('.messages').scrollHeight")
        await page.wait_for_timeout(1000)
        await page.screenshot(path="SOURCES_bottom.png")
        print("   ✅ SOURCES_bottom.png")

        # Ask another question
        print("\n❓ Second question...")
        await page.fill('#messageInput', 'Tell me about hard hats and head protection')
        await page.click('#sendBtn')
        await page.wait_for_timeout(15000)

        # Check total sources now
        total_sources = await page.locator('.sources').count()
        print(f"📚 Total source blocks in page: {total_sources}")

        # Final screenshot
        await page.wait_for_timeout(2000)
        await page.screenshot(path="SOURCES_final.png", full_page=True)
        print("   ✅ SOURCES_final.png")

        print("\n⏸️  Browser open 30s to inspect...")
        await page.wait_for_timeout(30000)

        await browser.close()
        print("\n✅ Sources display test complete!")

if __name__ == "__main__":
    asyncio.run(main())
