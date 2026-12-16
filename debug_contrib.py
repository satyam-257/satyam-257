import json
from datetime import date, timedelta

d = json.load(open('data/contributions.json'))
days = d['days']

today = date.today()
yesterday = today - timedelta(days=1)

print('=== Contribution Data ===')
today_str = today.isoformat()
yesterday_str = yesterday.isoformat()

today_entries = [x for x in days if x['date'] == today_str]
yesterday_entries = [x for x in days if x['date'] == yesterday_str]

if today_entries:
    print(f'Today ({today_str}): {today_entries[0]["count"]} contributions')
else:
    print(f'Today ({today_str}): no data')

if yesterday_entries:
    print(f'Yesterday ({yesterday_str}): {yesterday_entries[0]["count"]} contributions')
else:
    print(f'Yesterday ({yesterday_str}): no data')

# Show last 7 days
print()
print('Last 7 days:')
for x in reversed(days[-7:]):
    print(f'  {x["date"]}: {x["count"]} contributions (level {x.get("level", "N/A")})')

# Check levels
print()
print('Level computation:')
nonzero = sorted(d['count'] for d in days if d['count'] > 0)
print(f'Days with >0 contributions: {len(nonzero)} out of {len(days)}')
if nonzero:
    print(f'Nonzero counts range: {min(nonzero)} - {max(nonzero)}')
    sorted_nonzero = sorted(nonzero)
    print(f'Q1 (25th percentile): {sorted_nonzero[len(nonzero)//4]}')
    print(f'Q2 (50th percentile): {sorted_nonzero[len(nonzero)//2]}')
    print(f'Q3 (75th percentile): {sorted_nonzero[3*len(nonzero)//4]}')