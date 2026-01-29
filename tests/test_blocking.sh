#!/bin/bash
# Test blocking mechanism - try chat while uploading image

echo "============================================================"
echo "🧪 Test Blocking Mechanism"
echo "============================================================"
echo ""
echo "This test demonstrates chat blocking during image analysis:"
echo "1. Upload large image (takes 60+ seconds)"
echo "2. Try to chat DURING analysis"
echo "3. Expect HTTP 503 (blocked)"
echo ""
read -p "Press Enter to start test..."

# Colors
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

API_BASE="http://localhost:8000"
IMAGE_FILE="tests/pexels-chevanon-1108099.jpg"

if [ ! -f "$IMAGE_FILE" ]; then
    echo "❌ Test image not found: $IMAGE_FILE"
    echo "Please ensure image exists"
    exit 1
fi

echo ""
echo "============================================================"
echo "Step 1: Delete existing image (if any)"
echo "============================================================"
curl -s -u admin:123 -X DELETE \
  "$API_BASE/api/admin/files/image/pexels-chevanon-1108099.jpg" > /dev/null 2>&1
echo "✓ Cleaned up"

echo ""
echo "============================================================"
echo "Step 2: Upload image in background (this takes 60-180s)"
echo "============================================================"
echo "Starting upload..."

# Upload in background
(
    curl -u admin:123 \
      -F "file=@$IMAGE_FILE" \
      -F "file_type=image" \
      "$API_BASE/api/admin/upload" \
      --max-time 200 > /tmp/upload_result.txt 2>&1
    echo "Upload completed" > /tmp/upload_done
) &

UPLOAD_PID=$!
echo "Upload started (PID: $UPLOAD_PID)"
echo "⏳ Waiting 5 seconds for analysis to start..."
sleep 5

echo ""
echo "============================================================"
echo "Step 3: Try to CHAT while analyzing"
echo "============================================================"
echo "Sending chat request..."
echo ""

CHAT_RESULT=$(curl -s -w "\nHTTP_CODE:%{http_code}" -X POST "$API_BASE/api/ask" \
  -H "Content-Type: application/json" \
  -d '{
    "question": "What is PPE?",
    "mode": "direct",
    "stream": false
  }')

HTTP_CODE=$(echo "$CHAT_RESULT" | grep "HTTP_CODE:" | cut -d: -f2)
RESPONSE=$(echo "$CHAT_RESULT" | grep -v "HTTP_CODE:")

echo "Response:"
echo "$RESPONSE" | python3 -m json.tool 2>/dev/null || echo "$RESPONSE"
echo ""
echo "HTTP Status Code: $HTTP_CODE"
echo ""

if [ "$HTTP_CODE" = "503" ]; then
    echo -e "${GREEN}✅ TEST PASSED${NC}"
    echo "   Chat was blocked during image analysis (HTTP 503)"
    echo "   This is expected behavior!"
else
    echo -e "${RED}❌ TEST FAILED${NC}"
    echo "   Expected HTTP 503, got HTTP $HTTP_CODE"
    echo "   Chat should be blocked during analysis!"
fi

echo ""
echo "============================================================"
echo "Step 4: Wait for upload to complete"
echo "============================================================"
echo "Waiting for image analysis to finish..."

# Wait for upload to complete (max 3 minutes)
WAIT_COUNT=0
while [ ! -f /tmp/upload_done ] && [ $WAIT_COUNT -lt 36 ]; do
    echo -n "."
    sleep 5
    WAIT_COUNT=$((WAIT_COUNT + 1))
done
echo ""

if [ -f /tmp/upload_done ]; then
    echo "✓ Upload completed"
    cat /tmp/upload_result.txt | python3 -m json.tool 2>/dev/null || cat /tmp/upload_result.txt
else
    echo "⚠️  Upload still running or timeout"
fi

echo ""
echo "============================================================"
echo "Step 5: Try chat AFTER analysis completes"
echo "============================================================"
echo "Waiting 2 seconds for system to unlock..."
sleep 2
echo "Sending chat request..."
echo ""

CHAT_RESULT2=$(curl -s -w "\nHTTP_CODE:%{http_code}" -X POST "$API_BASE/api/ask" \
  -H "Content-Type: application/json" \
  -d '{
    "question": "What is PPE?",
    "mode": "direct",
    "stream": false
  }')

HTTP_CODE2=$(echo "$CHAT_RESULT2" | grep "HTTP_CODE:" | cut -d: -f2)
RESPONSE2=$(echo "$CHAT_RESULT2" | grep -v "HTTP_CODE:")

echo "HTTP Status Code: $HTTP_CODE2"
echo ""

if [ "$HTTP_CODE2" = "200" ]; then
    echo -e "${GREEN}✅ TEST PASSED${NC}"
    echo "   Chat works after image analysis (HTTP 200)"
    echo "   System successfully unlocked!"
else
    echo -e "${RED}❌ TEST FAILED${NC}"
    echo "   Expected HTTP 200, got HTTP $HTTP_CODE2"
    echo "   System should be unlocked after analysis!"
fi

# Cleanup
rm -f /tmp/upload_result.txt /tmp/upload_done

echo ""
echo "============================================================"
echo "📋 Test Summary"
echo "============================================================"
echo "Test 1 (Chat during analysis): HTTP $HTTP_CODE"
[ "$HTTP_CODE" = "503" ] && echo -e "   ${GREEN}✅ PASS${NC}" || echo -e "   ${RED}❌ FAIL${NC}"
echo ""
echo "Test 2 (Chat after analysis):  HTTP $HTTP_CODE2"
[ "$HTTP_CODE2" = "200" ] && echo -e "   ${GREEN}✅ PASS${NC}" || echo -e "   ${RED}❌ FAIL${NC}"
echo ""
echo "============================================================"
