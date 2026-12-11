with open('C:\\Users\\juv4u\\AI\\Laya\\tui\\laya-tui.pas', 'r', encoding='cp1251') as f:
    content = f.read()

# Find the line with RebuildProfileList and add the guard
# Look for the pattern in BuildWorkspace
lines = content.split('\n')
new_lines = []
for i, line in enumerate(lines):
    if i < len(lines) - 1 and 'RebuildProfileList;' in line and i > 300 and i < 310:
        # This is the RebuildProfileList call in BuildWorkspace
        # Add the guard before it
        new_lines.append('  if FProfiles.Count > 0 then RebuildProfileList;')
        # Skip the original RebuildProfileList line
        # But we need to also skip the original line
        # Actually, let me just insert the if line and keep the original
        new_lines.append(line)
    else:
        new_lines.append(line)

content = '\n'.join(new_lines)

with open('C:\\Users\\juv4u\\AI\\Laya\\tui\\laya-tui.pas', 'w', encoding='cp1251') as f:
    f.write(content)

print('Done')