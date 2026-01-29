#!/usr/bin/env python3
"""Test markdown rendering in chat interface"""
import asyncio
from playwright.async_api import async_playwright

async def main():
    async with async_playwright() as p:
        print("🚀 Testing Markdown Rendering...")
        browser = await p.chromium.launch(headless=False, slow_mo=300)
        page = await browser.new_page(viewport={'width': 1200, 'height': 900})

        await page.goto("http://localhost:8000")
        await page.wait_for_timeout(2000)
        print("✅ Loaded interface")

        # Test 1: AI Chat with markdown
        print("\n[Test 1] AI Chat - asking for formatted response")
        await page.click('button[data-mode="direct"]')
        await page.wait_for_timeout(1000)

        await page.fill('#messageInput', 'List 3 types of safety equipment with descriptions. Use bullet points and bold for names.')
        await page.click('#sendBtn')
        print("   Waiting for response...")
        await page.wait_for_timeout(15000)

        # Check if markdown was rendered (look for bold tags)
        bot_msg_html = await page.locator('.bot-msg').first.inner_html()
        has_strong = '<strong>' in bot_msg_html or '<b>' in bot_msg_html
        has_list = '<ul>' in bot_msg_html or '<ol>' in bot_msg_html
        print(f"   ✓ Has bold elements: {has_strong}")
        print(f"   ✓ Has list elements: {has_list}")

        # Test 2: Hybrid mode with markdown
        print("\n[Test 2] Hybrid mode - formatted safety info")
        await page.click('button[data-mode="llm"]')
        await page.wait_for_timeout(1000)

        await page.fill('#messageInput', 'Explain PPE requirements in a structured format with headings')
        await page.click('#sendBtn')
        print("   Waiting for response...")
        await page.wait_for_timeout(15000)

        # Check markdown elements
        all_html = await page.locator('.bot-msg').nth(1).inner_html()
        has_heading = '<h3>' in all_html or '<h2>' in all_html or '<h1>' in all_html
        has_paragraph = '<p>' in all_html
        print(f"   ✓ Has headings: {has_heading}")
        print(f"   ✓ Has paragraphs: {has_paragraph}")

        # Test 3: Code formatting
        print("\n[Test 3] Testing code formatting")
        await page.fill('#messageInput', 'Show me an example of a safety checklist in code format')
        await page.click('#sendBtn')
        print("   Waiting for response...")
        await page.wait_for_timeout(15000)

        code_html = await page.locator('.bot-msg').nth(2).inner_html()
        has_code = '<code>' in code_html
        has_pre = '<pre>' in code_html
        print(f"   ✓ Has code elements: {has_code}")
        print(f"   ✓ Has pre blocks: {has_pre}")

        # Screenshot
        print("\n📸 Taking screenshot...")
        await page.screenshot(path="MARKDOWN_test.png", full_page=True)
        print("   ✅ MARKDOWN_test.png")

        print("\n" + "="*60)
        print("✅ Markdown rendering test complete")
        print("   Check screenshot to verify formatting")
        print("="*60)
        print("\n⏸️  Browser stays open for 30s...")
        await page.wait_for_timeout(30000)

        await browser.close()
        print("\n✅ Test complete!")

if __name__ == "__main__":
    asyncio.run(main())
