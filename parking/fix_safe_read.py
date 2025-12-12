# Script to fix safe_read issue in parking_supervisor.py
with open('parking_supervisor.py', 'r', encoding='utf-8') as f:
    content = f.read()

# Replace the problematic safe_read call with a safer version
content = content.replace(
    '                data = safe_read(data_file, default={})',
    '''                # Try to read with default parameter first, fallback to manual handling
                try:
                    data = safe_read(data_file, default={})
                except TypeError:
                    # Fallback if safe_read doesn't accept default parameter
                    data = safe_read(data_file)
                    if data is None:
                        data = {}'''
)

with open('parking_supervisor.py', 'w', encoding='utf-8') as f:
    f.write(content)

print("Fixed safe_read issue in parking_supervisor.py")