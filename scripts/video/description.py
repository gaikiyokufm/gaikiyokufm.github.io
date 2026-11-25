"""The YouTube description for an episode, from its post and the audio's chapters.

Order: the summary line, the chapters (0:00 ...), the post's own text (お便り etc.),
the related links as "name URL" one per line, then the episode page. YouTube shows
URLs as they are and rejects < and >, so markdown links become "name URL" and the
angle brackets become full-width.
usage: description.py post.md audio.mp3 out.txt
"""
import json, re, subprocess, sys

post, audio, out = sys.argv[1:4]
num = int(re.search(r'(\d+)\.mp3$', audio).group(1))
front, body = open(post, encoding='utf-8').read().split('---', 2)[1:]
summary = re.search(r'^description: *(.*)$', front, re.M).group(1).strip().strip('"')
LINK = re.compile(r'\[([^\]]*)\]\(([^)\s]+)\)')

def stamp(sec):
    h, m, s = int(sec // 3600), int(sec % 3600 // 60), int(sec % 60)
    return f'{h}:{m:02}:{s:02}' if h else f'{m}:{s:02}'

chapters = json.loads(subprocess.run(['ffprobe', '-v', 'error', '-show_chapters', '-of', 'json', audio],
                                     capture_output=True, check=True, text=True).stdout)['chapters']
intro, _, links = body.partition('## 関連リンク')

parts = [summary]
if chapters:
    parts.append('\n'.join(f"{stamp(float(c['start_time']))} {c.get('tags', {}).get('title', '')}".rstrip() for c in chapters))
intro = intro.strip()
if intro:
    found = LINK.findall(intro)
    parts.append('\n'.join([LINK.sub(r'\1', intro)] + [f'{t} {u}' for t, u in found]))
related = [f'{t} {u}' for t, u in LINK.findall(links)]
if related:
    parts.append('\n'.join(['▼ 関連リンク'] + related))
parts.append(f'▼ エピソードページ\nhttps://gaikiyoku.fm/episode/{num}')

text = '\n\n'.join(parts).replace('<', '＜').replace('>', '＞')
if len(text) > 5000:
    print(f'description is {len(text)} chars, over YouTube\'s 5000', file=sys.stderr)
open(out, 'w', encoding='utf-8').write(text + '\n')
