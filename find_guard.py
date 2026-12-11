#!/usr/bin/env python
with open('C:\\Users\\juv4u\\AI\\Laya\\tui\\laya-tui.pas', 'rb') as f:
    content = f.read()

# The exact pattern we need to replace
# In BuildWorkspace, after the status text and before RebuildProfileList
old = b"""  FMainWindow^.Insert(New(PStaticText, Init(R,
    '\\xd0\x9f\xd0\xbe\xd1\x87\xd0\xba\xd0\xbe\xd0\xb2\xd0\xb5 \xd0\xbf\xd1\x96\xd0\xb4\xd0\xba\xd0\xbb\xd1\x8e\xd1\x87\xd0\xb5\xd0\xbd\xd0\xbd\xd1\x8f \xd0\xb4\xd0\xbe \xd0\xbb\xd0\xbe\xd0\xba\xd0\xb0\xd0\xbb\xd1\x8c\xd0\xbd\xd0\xbe\xd0\xb3\xd0\xbe backend...'));
  RebuildProfileList;
end;"""

# Simpler: just find RebuildProfileList and add guard before it
# Actually, the structure is: BuildWorkspace has RebuildProfileList called at the end
# We want to add: if FProfiles.Count > 0 then RebuildProfileList;

# Let me find the exact bytes
idx = content.find(b'RebuildProfileList')
print('RebuildProfileList at byte:', idx)

# Show context
start = max(0, idx - 100)
end = min(len(content), idx + 100)
print('Context:')
print(content[start:end].decode('cp1251', errors='replace'))