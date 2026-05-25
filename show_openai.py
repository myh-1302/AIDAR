import json
items = json.load(open('data/radar/processed/2026-05-24/blogs.json'))
openai = [i for i in items if i['source_slug']=='openai']
good = [i for i in openai if len(i.get('summary',''))>20 and '400' not in i.get('summary','') and 'br' not in i.get('summary','')]
bad = [i for i in openai if 'br' in i.get('summary','') or '400' in i.get('summary','') or 'decode' in i.get('summary','')]
print(f'OpenAI: {len(openai)} total, {len(good)} good, {len(bad)} bad')
for i in good[:5]:
    print(f'  [{i["score"]:.1f}] {i["title"][:70]}')
    print(f'    {i["summary"][:150]}')
    print(f'    tags: {i["tags"]}')
    print()
