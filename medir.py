import glob, gzip, json, re, sys
out, txt = {}, {}
for f in sorted(glob.glob('/tmp/pg/*.tsv')):
    n = int(re.search(r'p-0*(\d+)\.pgm', f)[1]); ws = []; W = H = 1
    for l in open(f, encoding='utf-8').read().split('\n')[1:]:
        c = l.split('\t')
        if c[0] == '1': W, H = int(c[8]) or 1, int(c[9]) or 1
        if c[0] == '5' and len(c) > 11 and c[11].strip():
            x, y, w, h = map(int, c[6:10])
            ws.append([c[11], round(float(c[10])), round(1000*x/W), round(1000*y/H), round(1000*w/W), round(1000*h/H), f'{c[2]}.{c[3]}.{c[4]}'])
    out[n] = ws
json.dump(out, gzip.open(sys.argv[1], 'wt', encoding='utf-8'), ensure_ascii=False, separators=(',', ':'))
print(len(out), 'páginas')
