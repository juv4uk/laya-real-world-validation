with open('C:\\Users\\juv4u\\AI\\Laya\\tui\\laya-tui.pas', 'rb') as f:
    content = f.read()

old = b'inherited Init;\n  BuildWorkspace;\n  RefreshBackend;'
new = b'inherited Init;\n  BuildWorkspace;\n  // RefreshBackend deferred - call via menu F2 instead\n  FLastStatus := \xd0\x98\xd0\xbd\xd1\x80\xd0\xb0\xd1\x82\xd0\xb5\xd0\xb9\xd0\xbd\xd1\x8c\xd0\xbd\xd0\xb8\xd1\x8c\xd0\xbd\xd0\xb8\xd1\x8c\xd0\xb2\xd0\xb0\xd1\x8f.\n  UpdateInfo;'

if old in content:
    new_content = content.replace(old, new)
    with open('C:\\Users\\juv4u\\AI\\Laya\\tui\\laya-tui.pas', 'wb') as f:
        f.write(new_content)
    print('File modified successfully, new size:', len(new_content))
else:
    print('Pattern not found')
    idx = content.find(b'constructor TLayaApp.Init')
    if idx > 0:
        print('Constructor at byte', idx)
        print('Context:', content[idx:idx+300])