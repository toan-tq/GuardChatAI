# GuardChat AI - Automated Tests

This directory contains automated UI tests using Playwright.

## Prerequisites

```bash
# Activate virtual environment
source ~/cv_env/bin/activate

# Ensure Playwright is installed
pip install playwright
playwright install chromium
```

## Test Files

### 1. `test_v2.py` - Full Interface Test
**Purpose:** Complete end-to-end test of chat v2 interface

**What it tests:**
- Page loading and interface rendering
- Sending 5 consecutive messages
- Receiving all 5 bot responses
- Message counting (user and bot)
- Screenshot capture for verification

**Usage:**
```bash
python tests/test_v2.py
```

**Expected output:** 5 user messages, 5 bot responses
**Screenshot:** `CHAT_V2_result.png`

---

### 2. `test_modes.py` - Mode Switching & Controls
**Purpose:** Test all 3 chat modes and controls bar functionality

**What it tests:**
- AI Chat mode (controls hidden)
- Documents mode (controls visible, Top K, Min Similarity)
- Hybrid mode (controls visible)
- Show sources toggle
- Mode switching functionality

**Usage:**
```bash
python tests/test_modes.py
```

**Expected output:** 4 messages across different modes
**Screenshot:** `TEST_MODES_result.png`

---

### 3. `test_sources_display.py` - Sources Display Test
**Purpose:** Test RAG sources display with similarity scores

**What it tests:**
- Sources display after RAG responses
- Similarity score badges
- Source metadata (file name, page/line number)
- Multiple sources per response

**Usage:**
```bash
python tests/test_sources_display.py
```

**Expected output:** Sources with similarity percentages
**Screenshots:** `SOURCES_view.png`, `SOURCES_bottom.png`, `SOURCES_final.png`

---

### 4. `test_markdown.py` - Markdown Rendering Test
**Purpose:** Test markdown formatting in bot responses

**What it tests:**
- Bold text rendering (`**bold**` → **bold**)
- List rendering (bullet and numbered)
- Heading rendering (h1, h2, h3)
- Code blocks and inline code
- Paragraph formatting

**Usage:**
```bash
python tests/test_markdown.py
```

**Expected output:** HTML with `<strong>`, `<ul>`, `<h3>` tags
**Screenshot:** `MARKDOWN_test.png`

---

### 5. `test_actions.py` - Action Buttons Test
**Purpose:** Test collapse/expand and copy buttons

**What it tests:**
- Collapse button (🔼 → 🔽)
- Expand button (🔽 → 🔼)
- Copy button (📋 → ✅ Copied!)
- Clipboard functionality
- Button visibility and positioning

**Usage:**
```bash
python tests/test_actions.py
```

**Expected output:** Buttons working, clipboard has content
**Screenshot:** `ACTIONS_test.png`

---

### 6. `test_inspect.py` - Manual Inspection Helper
**Purpose:** Opens browser and keeps it open for manual inspection

**What it tests:**
- Browser stays open indefinitely
- Allows manual testing and inspection
- Useful for debugging UI issues

**Usage:**
```bash
python tests/test_inspect.py
```

**Note:** Press Ctrl+C to close when done inspecting

---

## Running All Tests

To run all tests sequentially:

```bash
cd /Users/tqt/projects/GuardChatAI

# Run each test
python tests/test_v2.py
python tests/test_modes.py
python tests/test_markdown.py
python tests/test_actions.py
```

## Test Results

All test screenshots are saved to the project root directory:
- `CHAT_V2_result.png`
- `TEST_MODES_result.png`
- `MARKDOWN_result.png`
- `ACTIONS_test.png`
- `SOURCES_*.png`
- etc.

## Common Issues

**Issue:** `playwright._impl._errors.Error: Browser closed`
**Solution:** Increase timeout values in tests

**Issue:** Tests pass but screenshots show nothing
**Solution:** Add longer `wait_for_timeout()` after actions

**Issue:** Buttons not visible
**Solution:** Scroll to top of messages before checking buttons

## Notes

- All tests use `headless=False` to show browser window
- Default `slow_mo=500` for easier visual tracking
- Tests are designed to be independent and can run in any order
- Server must be running at `http://localhost:8000` before running tests
