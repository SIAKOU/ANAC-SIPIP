# Script to fix safe_write issue in parking_supervisor.py
with open('parking_supervisor.py', 'r', encoding='utf-8') as f:
    content = f.read()

# Replace the problematic safe_write call with a safer version that converts dict to JSON
content = content.replace(
    '            safe_write(data_dir / "data.json", data)',
    '''            # Convert dictionary to JSON string for safe_write
            import json
            data_json = json.dumps(data, indent=2, ensure_ascii=False)
            safe_write(data_dir / "data.json", data_json)'''
)

with open('parking_supervisor.py', 'w', encoding='utf-8') as f:
    f.write(content)

print("Fixed safe_write issue in parking_supervisor.py")