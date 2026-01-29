#!/usr/bin/env python3
"""
Test Case: Upload Image with Vision Analysis
Test việc upload ảnh, analyze bằng Qwen3-VL, và index vào ChromaDB
"""

import requests
import base64
from pathlib import Path

# Configuration
API_BASE = "http://localhost:8000"
ADMIN_USER = "admin"
ADMIN_PASS = "123"

# Test image - tạo một ảnh đơn giản để test
TEST_IMAGE_PATH = Path(__file__).parent / "test_safety_sign.png"


def create_test_image():
    """Tạo một ảnh test đơn giản với PIL"""
    try:
        from PIL import Image, ImageDraw, ImageFont

        # Tạo ảnh 400x400 màu vàng (warning sign)
        img = Image.new('RGB', (400, 400), color='yellow')
        draw = ImageDraw.Draw(img)

        # Vẽ tam giác cảnh báo (đỏ)
        triangle = [(200, 50), (100, 350), (300, 350)]
        draw.polygon(triangle, fill='red', outline='black')

        # Vẽ dấu chấm than (!)
        draw.ellipse([180, 120, 220, 180], fill='white')  # Chấm
        draw.rectangle([185, 190, 215, 300], fill='white')  # Gạch dọc

        # Lưu ảnh
        img.save(TEST_IMAGE_PATH)
        print(f"✅ Created test image: {TEST_IMAGE_PATH}")
        return True
    except ImportError:
        print("⚠️  Pillow not installed. Please create a test image manually.")
        print(f"   Expected path: {TEST_IMAGE_PATH}")
        return False


def test_upload_image(use_custom_prompt=False):
    """
    Test upload image qua admin API

    Args:
        use_custom_prompt: Nếu True, dùng custom prompt; nếu False, dùng default
    """
    print("\n" + "="*60)
    print("TEST: Upload Image to GuardChat AI")
    print("="*60)

    # Step 1: Check if test image exists
    if not TEST_IMAGE_PATH.exists():
        print(f"\n❌ Test image not found: {TEST_IMAGE_PATH}")
        print("Creating test image...")
        if not create_test_image():
            print("\n💡 Alternative: Use any image file")
            print(f"   Place image at: {TEST_IMAGE_PATH}")
            return False

    print(f"\n📸 Test Image: {TEST_IMAGE_PATH.name}")
    print(f"   Size: {TEST_IMAGE_PATH.stat().st_size} bytes")

    # Step 2: Prepare upload request
    print("\n📤 Uploading to /api/admin/upload...")

    url = f"{API_BASE}/api/admin/upload"
    auth = (ADMIN_USER, ADMIN_PASS)

    # Open file
    with open(TEST_IMAGE_PATH, 'rb') as f:
        files = {
            'file': (TEST_IMAGE_PATH.name, f, 'image/png')
        }

        data = {
            'file_type': 'image'
        }

        # Add custom prompt if requested
        if use_custom_prompt:
            custom_prompt = "Describe this safety warning sign. What type of warning is it? What colors and symbols are visible?"
            data['vision_prompt'] = custom_prompt
            print(f"   Using custom prompt: '{custom_prompt[:50]}...'")
        else:
            print("   Using default vision prompt")

        # Step 3: Send request
        try:
            response = requests.post(url, files=files, data=data, auth=auth, timeout=120)

            print(f"\n📡 Response Status: {response.status_code}")

            if response.status_code == 200:
                result = response.json()
                print("\n✅ Upload Successful!")
                print(f"   Filename: {result.get('filename')}")
                print(f"   Size: {result.get('size')} bytes")
                print(f"   Type: {result.get('type')}")
                print(f"   Chunks Indexed: {result.get('chunks_indexed')}")
                print(f"   Message: {result.get('message')}")
                return True
            else:
                print(f"\n❌ Upload Failed!")
                print(f"   Error: {response.text}")
                return False

        except requests.exceptions.Timeout:
            print("\n⏱️  Request Timeout (120s)")
            print("   Vision model analysis may take time...")
            print("   Check server logs for progress")
            return False
        except Exception as e:
            print(f"\n❌ Error: {e}")
            return False


def test_check_indexed():
    """Kiểm tra xem image đã được index vào ChromaDB chưa"""
    print("\n" + "="*60)
    print("TEST: Verify Image Indexed in ChromaDB")
    print("="*60)

    url = f"{API_BASE}/api/admin/stats"
    auth = (ADMIN_USER, ADMIN_PASS)

    try:
        response = requests.get(url, auth=auth, timeout=10)

        if response.status_code == 200:
            stats = response.json()

            print(f"\n📊 ChromaDB Statistics:")
            print(f"   Total Documents: {stats.get('total_documents')}")
            print(f"   Total Chunks: {stats.get('total_chunks')}")

            # Find image documents
            images = [d for d in stats.get('documents', []) if d.get('file_type') == 'image']

            print(f"\n🖼️  Image Documents: {len(images)}")
            for img in images:
                print(f"   - {img.get('file_name')}: {img.get('chunks_count')} chunks")

            # Check if our test image is there
            test_image_found = any(d.get('file_name') == TEST_IMAGE_PATH.name for d in images)

            if test_image_found:
                print(f"\n✅ Test image '{TEST_IMAGE_PATH.name}' is indexed!")
                return True
            else:
                print(f"\n⚠️  Test image '{TEST_IMAGE_PATH.name}' not found in index")
                return False
        else:
            print(f"\n❌ Failed to get stats: {response.status_code}")
            return False

    except Exception as e:
        print(f"\n❌ Error: {e}")
        return False


def test_access_image():
    """Test xem có access được ảnh qua HTTP không"""
    print("\n" + "="*60)
    print("TEST: Access Image via HTTP")
    print("="*60)

    image_url = f"{API_BASE}/documents/images/{TEST_IMAGE_PATH.name}"

    print(f"\n🔗 Image URL: {image_url}")

    try:
        response = requests.get(image_url, timeout=10)

        if response.status_code == 200:
            print(f"✅ Image accessible!")
            print(f"   Content-Type: {response.headers.get('content-type')}")
            print(f"   Content-Length: {len(response.content)} bytes")
            return True
        else:
            print(f"❌ Image not accessible: {response.status_code}")
            return False

    except Exception as e:
        print(f"❌ Error: {e}")
        return False


def main():
    """Run all tests"""
    print("\n" + "="*60)
    print("🧪 GuardChat AI - Image Upload Test Suite")
    print("="*60)

    print("\n⚙️  Configuration:")
    print(f"   API: {API_BASE}")
    print(f"   Auth: {ADMIN_USER} / {'*' * len(ADMIN_PASS)}")
    print(f"   Test Image: {TEST_IMAGE_PATH.name}")

    # Test 1: Upload with default prompt
    print("\n\n" + "🔵 "*20)
    success1 = test_upload_image(use_custom_prompt=False)

    if success1:
        # Test 2: Verify indexed
        success2 = test_check_indexed()

        # Test 3: Access via HTTP
        success3 = test_access_image()

        # Summary
        print("\n\n" + "="*60)
        print("📋 Test Summary")
        print("="*60)
        print(f"   Upload Image: {'✅ PASS' if success1 else '❌ FAIL'}")
        print(f"   Verify Indexed: {'✅ PASS' if success2 else '❌ FAIL'}")
        print(f"   HTTP Access: {'✅ PASS' if success3 else '❌ FAIL'}")

        if success1 and success2 and success3:
            print("\n🎉 All tests passed!")
            print("\n💡 Next Steps:")
            print(f"   1. Open browser: {API_BASE}/admin")
            print(f"   2. Check 'Images' tab")
            print(f"   3. Try searching for image content in chat")
        else:
            print("\n⚠️  Some tests failed. Check logs above.")
    else:
        print("\n❌ Upload failed. Cannot proceed with other tests.")

    print("\n" + "="*60)


if __name__ == "__main__":
    main()
