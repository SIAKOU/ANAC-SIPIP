# Script to fix indentation in camera_manager.py
with open('camera_manager.py', 'r', encoding='utf-8') as f:
    content = f.read()

# Fix the indentation issue
content = content.replace(
    '    def shutdown(self):        """Arrête proprement le gestionnaire"""',
    '    def shutdown(self):\n        """Arrête proprement le gestionnaire"""'
)

with open('camera_manager.py', 'w', encoding='utf-8') as f:
    f.write(content)

print("Fixed indentation in camera_manager.py")