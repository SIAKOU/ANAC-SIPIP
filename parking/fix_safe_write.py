# Script to fix safe_write issue in occupancy_tracker.py
with open('occupancy_tracker.py', 'r', encoding='utf-8') as f:
    content = f.read()

# Replace the problematic safe_write call with a safer version that converts dict to JSON
content = content.replace(
    '            safe_write(history_file, history_data)',
    '''            # Convert dictionary to JSON string for safe_write
            import json
            history_json = json.dumps(history_data, indent=2, ensure_ascii=False)
            safe_write(history_file, history_json)'''
)

with open('occupancy_tracker.py', 'w', encoding='utf-8') as f:
    f.write(content)

print("Fixed safe_write issue in occupancy_tracker.py")