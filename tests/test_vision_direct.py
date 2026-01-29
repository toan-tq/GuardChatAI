#!/usr/bin/env python3
"""Test Qwen3-VL vision model directly"""

import sys
import base64
import json

# Add parent to path
sys.path.insert(0, '/Users/tqt/projects/GuardChatAI')

from backend.services.vision import get_vision_service

# Test image
image_path = 'tests/pexels-chevanon-1108099.jpg'

print("="*60)
print("Testing Qwen3-VL Vision Model Directly")
print("="*60)
print(f"\n📸 Image: {image_path}")
print("🔄 Analyzing with Qwen3-VL...")
print("   (This may take 30-60 seconds...)\n")

vision_service = get_vision_service()
result = vision_service.analyze_image(image_path)

print("="*60)
print("Result:")
print("="*60)
print(json.dumps(result, indent=2))

if result['success']:
    print(f"\n✅ Success!")
    print(f"\n📝 Description ({len(result['description'])} chars):")
    print("-"*60)
    print(result['description'])
    print("-"*60)
else:
    print(f"\n❌ Failed: {result.get('error')}")
