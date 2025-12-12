# Script to fix syntax error in parking_supervisor.py
with open('parking_supervisor.py', 'r', encoding='utf-8') as f:
    content = f.read()

# Fix the syntax error by replacing the problematic line
content = content.replace(
    'occupancy_config = OccupancyConfig(**occupancy_dict)            else:',
    'occupancy_config = OccupancyConfig(**occupancy_dict)\n            else:'
)

with open('parking_supervisor.py', 'w', encoding='utf-8') as f:
    f.write(content)

print("Fixed syntax error in parking_supervisor.py")