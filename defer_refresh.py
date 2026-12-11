#!/usr/bin/env python
with open('C:\\Users\\juv4u\\AI\\Laya\\tui\\laya-tui.pas', 'rb') as f:
    content = f.read()

# Replace the RefreshBackend call in the Init constructor
# Old: inherited Init;\r\n  BuildWorkspace;\r\n  RefreshBackend;\r\nend;
# New: inherited Init;\r\n  BuildWorkspace;\n  // RefreshBackend deferred - call via menu F2 instead\n  // (FProfiles will be populated when F2 is pressed)\n  UpdateInfo;\r\nend;

old = b'inherited Init;\r\n  BuildWorkspace;\r\n  RefreshBackend;\r\nend;'
new = b'inherited Init;\r\n  BuildWorkspace;\r\n  // RefreshBackend deferred - call via menu F2 instead\r\n  // (FProfiles populated when F2 pressed)\r\n  UpdateInfo;\r\nend;'

if old in content:
    new_content = content.replace(old, new)
    with open('C:\\Users\\juv4u\\AI\\Laya\\tui\\laya-tui.pas', 'wb') as f:
        f.write(new_content)
    print('File modified successfully, new size:', len(new_content))
else:
    print('Pattern not found')
    # Show what's around byte 5466
    print('Context around constructor:')
    print(content[5460:5500])