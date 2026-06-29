# -*- coding: utf-8 -*-
"""Full pipeline integration test script."""
import requests, json, time, sys

# Force UTF-8 output
sys.stdout.reconfigure(encoding='utf-8')

base = 'http://localhost:8000'

# 1. Test preset URL scraping (should be instant)
print('=== Step 1: Preset URL Scrape ===')
r1 = requests.post(base + '/api/scrape', json={
    'mode': 'url',
    'url': 'https://smartstore.naver.com/aetheris/products/quantum-buds-pro',
    'text': ''
})
print('Status:', r1.status_code)
scrape_data = r1.json()
print(json.dumps(scrape_data, ensure_ascii=False, indent=2))

# 2. Register product via campaign/start (correct field names!)
print('\n=== Step 2: Register Product & Start Campaign ===')
r2 = requests.post(base + '/api/campaign/start', json={
    'name': scrape_data.get('name', '에테리스 양자 버즈 프로'),
    'category': scrape_data.get('category', '전자기기'),
    'price': scrape_data.get('price', 129000),
    'description': scrape_data.get('description', '초경량 무선 노이즈캔슬링 양자 무선 이어폰'),
    'keywords': scrape_data.get('keywords', ['초경량', '무선', '노이즈캔슬링']),
    'gmail': 'test-recipient@gmail.com'
})
print('Status:', r2.status_code)
campaign_data = r2.json()
print(json.dumps(campaign_data, ensure_ascii=False, indent=2))

# 3. Check products list
print('\n=== Step 3: Product List ===')
r3 = requests.get(base + '/api/products')
prods = r3.json()
prod_list = prods.get('products', [])
print('Total products:', len(prod_list))
for p in prod_list:
    print('  -', p.get('id', '?'), ':', p.get('name', '?'))

# 4. Wait for pipeline to run in background
print('\n=== Step 4: Waiting 90s for async pipeline... ===')
for i in range(9):
    time.sleep(10)
    elapsed = (i+1)*10
    print('  ...', elapsed, 'seconds elapsed')
    # Check server logs indirectly via products
    if elapsed % 30 == 0:
        r_check = requests.get(base + '/api/products')
        prods_check = r_check.json().get('products', [])
        for p in prods_check:
            print('    Product:', p.get('name', '?'), '| Status:', p.get('status', 'N/A'))

# 5. Final state
print('\n=== Step 5: Final Product List ===')
r5 = requests.get(base + '/api/products')
prods_final = r5.json()
for p in prods_final.get('products', []):
    print('  -', p.get('id', '?'), ':', p.get('name', '?'), '[status=' + str(p.get('status', 'N/A')) + ']')

# 6. Check if report file was generated
print('\n=== Step 6: Check Reports ===')
import os, glob
report_dirs = [
    'c:/안티그래비티 자동 수익화 에이전트/ollama-test/reports',
    'c:/안티그래비티 자동 수익화 에이전트/ollama-test/marketing-ai-mvp/data/reports'
]
for d in report_dirs:
    if os.path.exists(d):
        files = glob.glob(os.path.join(d, '*.md'))
        print('  Report dir:', d, '| Files:', len(files))
        for f in files[-3:]:
            print('    -', os.path.basename(f))
    else:
        print('  Report dir not found:', d)

print('\n=== ALL TESTS COMPLETE ===')
