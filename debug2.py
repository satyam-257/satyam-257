import json
from collections import Counter

d = json.load(open('data/contributions.json'))
days = d['days']

# Show days with 1 contribution
ones = [x for x in days if x['count'] == 1]
print(f'Days with exactly 1 contribution: {len(ones)}')
for x in ones[-5:]:  # last 5
    print(f'  {x["date"]}: {x["count"]} contribution(s)')

# Show the level computation
nonzero = sorted(x['count'] for x in days if x['count'] > 0)
print(f'\nNonzero contribution counts: range {min(nonzero)}-{max(nonzero)}, count: {len(nonzero)}')
print(f'Sorted nonzero (first 10): {nonzero[:10]}')
print(f'Sorted nonzero (last 5): {nonzero[-5:]}')
PYEOF