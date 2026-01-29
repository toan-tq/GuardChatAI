#!/bin/bash
# Test Case: Upload Image - Simple Bash Version
# Không cần Python, chỉ cần curl

API_BASE="http://localhost:8000"
ADMIN_USER="admin"
ADMIN_PASS="123"
TEST_IMAGE="tests/test_safety_sign.png"

echo "============================================================"
echo "🧪 GuardChat AI - Image Upload Test (Bash)"
echo "============================================================"

# Step 1: Tạo test image đơn giản (1x1 pixel PNG)
echo ""
echo "📸 Creating test image..."
# PNG header for 1x1 red pixel
printf '\x89\x50\x4e\x47\x0d\x0a\x1a\x0a\x00\x00\x00\x0d\x49\x48\x44\x52\x00\x00\x00\x01\x00\x00\x00\x01\x08\x02\x00\x00\x00\x90\x77\x53\xde\x00\x00\x00\x0c\x49\x44\x41\x54\x08\xd7\x63\xf8\xcf\xc0\x00\x00\x03\x01\x01\x00\x18\xdd\x8d\xb4\x00\x00\x00\x00\x49\x45\x4e\x44\xae\x42\x60\x82' > "$TEST_IMAGE"

if [ -f "$TEST_IMAGE" ]; then
    echo "✅ Test image created: $TEST_IMAGE"
    ls -lh "$TEST_IMAGE"
else
    echo "❌ Failed to create test image"
    exit 1
fi

# Step 2: Upload image
echo ""
echo "============================================================"
echo "TEST 1: Upload Image"
echo "============================================================"
echo ""
echo "📤 Uploading to /api/admin/upload..."
echo "   (This may take 30-60s for vision analysis...)"
echo ""

RESPONSE=$(curl -s -u "$ADMIN_USER:$ADMIN_PASS" \
    -F "file=@$TEST_IMAGE" \
    -F "file_type=image" \
    "$API_BASE/api/admin/upload")

echo "$RESPONSE" | python3 -m json.tool 2>/dev/null || echo "$RESPONSE"

# Check if success
if echo "$RESPONSE" | grep -q '"success": true'; then
    echo ""
    echo "✅ Upload successful!"
else
    echo ""
    echo "❌ Upload failed!"
    exit 1
fi

# Step 3: Check stats
echo ""
echo "============================================================"
echo "TEST 2: Verify Indexed in ChromaDB"
echo "============================================================"
echo ""
echo "📊 Fetching stats..."

STATS=$(curl -s -u "$ADMIN_USER:$ADMIN_PASS" \
    "$API_BASE/api/admin/stats")

echo "$STATS" | python3 -m json.tool | head -20

# Count images
IMAGE_COUNT=$(echo "$STATS" | grep -o '"file_type": "image"' | wc -l | tr -d ' ')
echo ""
echo "🖼️  Image documents indexed: $IMAGE_COUNT"

if [ "$IMAGE_COUNT" -gt 0 ]; then
    echo "✅ Images found in ChromaDB!"
else
    echo "⚠️  No images found"
fi

# Step 4: Check HTTP access
echo ""
echo "============================================================"
echo "TEST 3: Access Image via HTTP"
echo "============================================================"
echo ""

IMAGE_URL="$API_BASE/documents/images/$(basename $TEST_IMAGE)"
echo "🔗 Testing: $IMAGE_URL"

HTTP_CODE=$(curl -s -o /dev/null -w "%{http_code}" "$IMAGE_URL")

if [ "$HTTP_CODE" = "200" ]; then
    echo "✅ Image accessible (HTTP $HTTP_CODE)"
else
    echo "❌ Image not accessible (HTTP $HTTP_CODE)"
fi

# Summary
echo ""
echo "============================================================"
echo "📋 Test Complete"
echo "============================================================"
echo ""
echo "💡 Next steps:"
echo "   1. Open: $API_BASE/admin"
echo "   2. Check 'Images' tab"
echo "   3. Try searching for the image content"
echo ""
