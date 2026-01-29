#!/usr/bin/env python3
"""Test Chat v2 - Simple clean interface"""
import asyncio
from playwright.async_api import async_playwright

async def main():
    async with async_playwright() as p:
        print("🚀 Testing Chat v2...")
        browser = await p.chromium.launch(headless=False, slow_mo=500)
        page = await browser.new_page(viewport={'width': 1200, 'height': 900})

        await page.goto("http://localhost:8000/v2")
        await page.wait_for_timeout(2000)

        print("✅ Loaded v2 interface")

        # Send 5 messages
        questions = [
            "Hello",
            "What is Vietnam?",
            "Tell me about Hanoi",
            "What is the population?",
            "Tell me about Vietnamese food"
        ]

        for i, q in enumerate(questions, 1):
            print(f"\n[{i}/5] Sending: {q}")

            await page.fill('#messageInput', q)
            await page.click('#sendBtn')

            # Wait for response
            await page.wait_for_timeout(15000)
            print(f"   ✅ Response received")

        # Check messages
        print("\n📊 Checking messages...")
        user_msgs = await page.locator('.user-msg').count()
        bot_msgs = await page.locator('.bot-msg').count()

        print(f"  User messages: {user_msgs}")
        print(f"  Bot messages: {bot_msgs}")

        # Get bot message texts
        for i in range(min(bot_msgs, 5)):
            text = await page.locator('.bot-msg').nth(i).text_content()
            print(f"  Bot {i+1}: {len(text)} chars - '{text[:50]}...'")

        # Screenshot
        print("\n📸 Taking screenshot...")
        await page.wait_for_timeout(3000)
        await page.screenshot(path="CHAT_V2_result.png", full_page=True)
        print("   ✅ CHAT_V2_result.png")

        print("\n⏸️  Browser open 30s...")
        await page.wait_for_timeout(30000)

        await browser.close()

        if user_msgs == 5 and bot_msgs == 5:
            print("\n✅ ALL 5 MESSAGES WORKING!")
            return 0
        else:
            print(f"\n❌ Expected 5/5, got {user_msgs}/{bot_msgs}")
            return 1

if __name__ == "__main__":
    import sys
    sys.exit(asyncio.run(main()))
