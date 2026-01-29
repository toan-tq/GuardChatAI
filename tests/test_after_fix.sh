#!/bin/bash

echo "============================================================"
echo "🧪 Test Image Upload (After Timeout Fix)"
echo "============================================================"
echo ""
echo "📸 Image: pexels-chevanon-1108099.jpg (986KB)"
echo "⏱️  Timeout: 180 seconds (3 minutes)"
echo ""
echo "🔄 Uploading..."
echo ""

# Delete if exists
curl -s -u admin:123 -X DELETE \
  http://localhost:8000/api/admin/files/image/pexels-chevanon-1108099.jpg > /dev/null 2>&1

# Upload
time curl -u admin:123 \
  -F "file=@tests/pexels-chevanon-1108099.jpg" \
  -F "file_type=image" \
  http://localhost:8000/api/admin/upload \
  --max-time 200 2>&1 | python3 -m json.tool

echo ""
echo "============================================================"
echo "📊 Checking Stats"
echo "============================================================"

curl -s -u admin:123 http://localhost:8000/api/admin/stats | \
  python3 -m json.tool | grep -A 5 "pexels-chevanon"

echo ""
echo "============================================================"
echo "🔗 Testing HTTP Access"
echo "============================================================"

IMAGE_URL="http://localhost:8000/documents/images/pexels-chevanon-1108099.jpg"
echo "URL: $IMAGE_URL"
HTTP_CODE=$(curl -s -o /dev/null -w "%{http_code}" "$IMAGE_URL")
echo "Status: $HTTP_CODE"

if [ "$HTTP_CODE" = "200" ]; then
  echo "✅ Image accessible!"
else
  echo "❌ Image not accessible"
fi
