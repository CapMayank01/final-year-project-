import pathlib  
t=pathlib.Path('dataset/team_review/personal_template.html').read_text(encoding='utf-8')  
print('MARKER_FOUND:', '/*__EMBEDDED_DATA__*/' in t)  
print('LINE_COUNT:', t.count(chr(10)))  
print('SIZE_BYTES:', len(t.encode('utf-8')))  
