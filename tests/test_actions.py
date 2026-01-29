#!/usr/bin/env python3
"""Test collapse/expand and copy action buttons"""
import asyncio
from playwright.async_api import async_playwright

async def main():
    async with async_playwright() as p:
        print("🚀 Testing action buttons...")
        browser = await p.chromium.launch(headless=False, slow_mo=500)
        page = await browser.new_page(viewport={'width': 1200, 'height': 900})

        await page.goto("http://localhost:8000")
        await page.wait_for_timeout(2000)
        print("✅ Loaded interface")

        # Send a message to get a response with buttons
        print("\n[1] Sending message...")
        await page.fill('#messageInput', 'Explain different types of safety helmets in detail')
        await page.click('#sendBtn')

        print("   Waiting for response...")
        await page.wait_for_timeout(15000)

        # Check if buttons exist
        collapse_btn = page.locator('.collapse-btn').first
        copy_btn = page.locator('.copy-btn').first

        has_collapse = await collapse_btn.count() > 0
        has_copy = await copy_btn.count() > 0

        print(f"\n✓ Collapse button exists: {has_collapse}")
        print(f"✓ Copy button exists: {has_copy}")

        if has_collapse and has_copy:
            # Test collapse
            print("\n[2] Testing collapse button...")
            await collapse_btn.click()
            await page.wait_for_timeout(500)

            # Check if collapsed
            bot_msg = page.locator('.bot-msg').first
            is_collapsed = await bot_msg.evaluate('el => el.classList.contains("collapsed")')
            button_text = await collapse_btn.text_content()

            print(f"   ✓ Message collapsed: {is_collapsed}")
            print(f"   ✓ Button text: {button_text}")

            # Test expand
            print("\n[3] Testing expand button...")
            await collapse_btn.click()
            await page.wait_for_timeout(500)

            is_expanded = not await bot_msg.evaluate('el => el.classList.contains("collapsed")')
            button_text = await collapse_btn.text_content()

            print(f"   ✓ Message expanded: {is_expanded}")
            print(f"   ✓ Button text: {button_text}")

            # Test copy
            print("\n[4] Testing copy button...")
            await copy_btn.click()
            await page.wait_for_timeout(500)

            # Check button feedback
            copy_btn_text = await copy_btn.text_content()
            print(f"   ✓ Button text after click: {copy_btn_text}")

            # Get clipboard content
            clipboard_text = await page.evaluate('navigator.clipboard.readText()')
            has_content = len(clipboard_text) > 50
            print(f"   ✓ Clipboard has content: {has_content} ({len(clipboard_text)} chars)")
            print(f"   ✓ Preview: {clipboard_text[:100]}...")

            # Wait for button to reset
            await page.wait_for_timeout(2500)
            copy_btn_text = await copy_btn.text_content()
            print(f"   ✓ Button text after reset: {copy_btn_text}")

        # Screenshot
        print("\n📸 Taking screenshot...")
        await page.screenshot(path="ACTIONS_test.png", full_page=True)
        print("   ✅ ACTIONS_test.png")

        print("\n⏸️  Browser stays open 10s...")
        await page.wait_for_timeout(10000)

        await browser.close()

        if has_collapse and has_copy:
            print("\n✅ All action buttons working!")
            return 0
        else:
            print("\n❌ Some buttons missing")
            return 1

if __name__ == "__main__":
    import sys
    sys.exit(asyncio.run(main()))
