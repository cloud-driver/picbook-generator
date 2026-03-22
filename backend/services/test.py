import asyncio
import sys
sys.path.insert(0, '.')
from backend.services.image_service import generate_image
result = asyncio.run(generate_image('a cute rabbit in a forest'))
print(result[:100])