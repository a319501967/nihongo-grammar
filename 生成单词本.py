#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
单词本 · 页面生成器

读 单词本.tsv → 写 01_单词本.html

用法：
    python3 生成单词本.py

单词本.tsv 一行一个词，列（TAB 分隔）：
    单词	读音	音调	词性	意思	例句	例句读音	例句中文	备注
后面几列可以留空（带上表头即可，不记录日期）。
音调填数字（0＝平板，1＝頭高，…，拍数＝尾高），多个读法只取第一个数字画图。

不需要安装任何第三方库。
"""

import csv
import html
import re
import sys
import unicodedata
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent
TSV = ROOT / "单词本.tsv"
OUT = ROOT / "01_单词本.html"

COLUMNS = ["单词", "读音", "音调", "词性", "意思", "例句", "例句读音", "例句中文", "备注"]

# 五十音行（第一列的假名决定这个词归到哪一行）
ROWS = [
    ("あ", "あいうえお"),
    ("か", "かきくけこ"),
    ("さ", "さしすせそ"),
    ("た", "たちつてと"),
    ("な", "なにぬねの"),
    ("は", "はひふへほ"),
    ("ま", "まみむめも"),
    ("や", "やゆよ"),
    ("ら", "らりるれろ"),
    ("わ", "わをん"),
]

# 浊音 / 半浊音 → 清音，用来归属行
DAKUTEN = dict(zip(
    "がぎぐげござじずぜぞだぢづでどばびぶべぼぱぴぷぺぽ",
    "かきくけこさしすせそたちつてとはひふへほはひふへほ",
))

SMALL = set("ぁぃぅぇぉゃゅょゎァィゥェォャュョヮ")
CIRCLED = "⓪①②③④⑤⑥⑦⑧⑨⑩⑪⑫⑬⑭⑮"


def hira(ch: str) -> str:
    """片假名转平假名（只转第一个字符用）"""
    o = ord(ch)
    if 0x30A1 <= o <= 0x30F6:
        return chr(o - 0x60)
    return ch


def row_of(kana: str) -> str:
    """第一个假名属于哪一行；认不出就归到 其他"""
    if not kana:
        return "他"
    c = DAKUTEN.get(hira(kana[0]), hira(kana[0]))
    for label, chars in ROWS:
        if c in chars:
            return label
    return "他"


def to_mora(kana: str):
    """把假名切成拍：拗音小字并到前一拍，っ・ん・ー 各占一拍。
    返回 [(该拍的字符列表, 前面是否留缝)]；读音里的空格只影响显示（留一道缝），不算拍。"""
    morae = []
    gap = False
    for ch in kana:
        if ch in " 　":
            gap = True
            continue
        if ch in SMALL and morae:
            morae[-1][0].append(ch)
        else:
            morae.append([[ch], gap])
            gap = False
    return morae


def accent_num(raw: str):
    m = re.search(r"\d+", raw or "")
    return int(m.group()) if m else None


def pitch_of(morae, acc):
    """返回每拍高(1)／低(0)，以及类型文字"""
    n = len(morae)
    if n == 0 or acc is None:
        return None, ""
    a = max(0, min(acc, n))
    if a == 0:
        hi = [0] + [1] * (n - 1)
        kind = "平板（后续助词也不降）"
    elif a == 1:
        hi = [1] + [0] * (n - 1)
        kind = "頭高（第一拍高，之后降）"
    elif a == n:
        hi = [0] + [1] * (n - 1)
        kind = "尾高（最后一拍高，后续助词降）"
    else:
        hi = [0] + [1] * (a - 1) + [0] * (n - a)
        kind = f"中高（第 {a} 拍之后降）"
    return hi, kind


def accent_badge(acc):
    if acc is None:
        return ""
    if 0 <= acc < len(CIRCLED):
        return CIRCLED[acc]
    return f"[{acc}]"


def esc(s: str) -> str:
    return html.escape(s or "", quote=True)


def load():
    rows = []
    if not TSV.exists():
        return rows
    with TSV.open(encoding="utf-8", newline="") as f:
        reader = csv.reader(f, delimiter="\t")
        header = None
        for raw in reader:
            if not raw or not any(x.strip() for x in raw):
                continue
            if header is None:
                header = [c.strip() for c in raw]
                continue
            rec = {c: "" for c in COLUMNS}
            for i, val in enumerate(raw):
                val = unicodedata.normalize("NFC", val.strip())
                if i < len(header):
                    rec[header[i]] = val
                elif i < len(COLUMNS):
                    rec[COLUMNS[i]] = val
            if not rec["单词"]:
                continue
            if not rec["读音"]:
                rec["读音"] = rec["单词"]
            rows.append(rec)
    return rows


def render_entry(r):
    word = r["单词"]
    kana = r["读音"]
    acc = accent_num(r["音调"])
    morae = to_mora(kana)
    hi, kind = pitch_of(morae, acc)

    pitch_html = ""
    if hi:
        parts = []
        for (chars, gap), h in zip(morae, hi):
            for j, m in enumerate(chars):
                cls = "mo " + ("hi" if h else "lo") + (" gap" if gap and j == 0 else "")
                parts.append(
                    f'<span class="{cls}"><span class="m">{esc(m)}</span>'
                    f'<span class="t">{"高" if h else "低"}</span></span>'
                )
        cells = "".join(parts)
        tail = ""
        if acc is not None:
            tail = f'<span class="ptype">{esc(accent_badge(acc))} {esc(kind)}</span>'
        pitch_html = f'<div class="pitch">{cells}{tail}</div>'

    ex_html = ""
    if r["例句"]:
        parts = [f'<div class="jp">{esc(r["例句"])}</div>']
        if r["例句读音"]:
            parts.append(f'<div class="kna">{esc(r["例句读音"])}</div>')
        if r["例句中文"]:
            parts.append(f'<div class="zh">{esc(r["例句中文"])}</div>')
        ex_html = f'<div class="ex">{"".join(parts)}</div>'

    note_html = f'<div class="note">{esc(r["备注"])}</div>' if r["备注"] else ""

    pos_html = f'<span class="pos">{esc(r["词性"])}</span>' if r["词性"] else ""
    acc_html = f'<span class="ac">{esc(accent_badge(acc))}</span>' if acc is not None else ""

    key = " ".join(x for x in (word, kana, r["意思"], r["例句"]) if x).lower()

    return f"""<article class="entry" data-k="{esc(key)}">
  <div class="head">
    <span class="w">{esc(word)}</span>{acc_html}<span class="kna">{esc(kana)}</span>{pos_html}
  </div>
  {pitch_html}
  <div class="mean">{esc(r["意思"])}</div>
  {ex_html}
  {note_html}
</article>"""


def build_html(rows):
    groups = {}
    for r in rows:
        groups.setdefault(row_of(r["读音"]), []).append(r)
    for g in groups.values():
        g.sort(key=lambda r: (r["读音"], r["单词"]))

    order = [label for label, _ in ROWS] + ["他"]
    chips = "".join(
        f'<a href="#g-{esc(label)}">{esc(label)}</a>'
        for label in order
        if label in groups
    )

    blocks = []
    for label in order:
        if label not in groups:
            continue
        cards = "\n".join(render_entry(r) for r in groups[label])
        blocks.append(
            f'<div class="group" id="g-{esc(label)}">\n'
            f'<h2><span class="num">{esc(label)}</span>{len(groups[label])} 词</h2>\n'
            f'{cards}\n</div>'
        )
    body = (
        "\n".join(blocks)
        if blocks
        else '<div class="empty">还没有词。<br>把单词或句子发我，我记进来。</div>'
    )

    now = datetime.now().strftime("%Y-%m-%d %H:%M")
    total = len(rows)

    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>单词本 · 读音 · 音调 · 例句</title>
<style>
  :root{{
    --ink:#23201c; --ink-2:#5b544c; --ink-3:#8a8177;
    --line:#ddd7cd; --line-2:#ece7de; --bg:#f7f5f1; --card:#fffdfa;
    --accent:#2f6b63; --accent-soft:#e8f0ee;
    --gold:#8a6d2f; --gold-soft:#f5efdf;
  }}
  *{{box-sizing:border-box;}}
  body{{
    margin:0; padding:0 0 80px; background:var(--bg); color:var(--ink);
    font-family:-apple-system,BlinkMacSystemFont,"PingFang SC","Hiragino Sans","Noto Sans JP",system-ui,sans-serif;
    font-size:15px; line-height:1.78; -webkit-font-smoothing:antialiased;
  }}
  .wrap{{max-width:880px;margin:0 auto;padding:0 20px;}}
  nav{{
    position:sticky; top:0; z-index:20;
    background:rgba(247,245,241,.96); backdrop-filter:saturate(180%) blur(6px);
    border-bottom:1px solid var(--line);
  }}
  nav .inner{{
    max-width:880px;margin:0 auto;padding:9px 20px;
    display:flex; gap:14px; overflow-x:auto; font-size:13px; white-space:nowrap;
  }}
  nav a{{color:var(--ink-2);text-decoration:none;padding-bottom:1px;border-bottom:1px solid transparent;}}
  nav a:hover{{color:var(--accent);border-color:var(--accent);}}
  nav a.home{{color:var(--ink-3);}}

  header.title{{padding:26px 0 18px;border-bottom:2px solid var(--ink);margin-bottom:14px;}}
  header.title h1{{margin:0 0 6px;font-size:27px;letter-spacing:.5px;font-weight:700;}}
  header.title .sub{{color:var(--ink-3);font-size:13.5px;}}

  .tools{{margin:14px 0 4px;}}
  .tools input{{
    width:100%; padding:10px 14px; font-size:15px; color:var(--ink);
    background:var(--card); border:1px solid var(--line); border-radius:6px;
    font-family:inherit; outline:none;
  }}
  .tools input:focus{{border-color:var(--accent);}}
  .tools .hint{{font-size:12px;color:var(--ink-3);margin:6px 2px 0;}}
  .chips{{display:flex;flex-wrap:wrap;gap:6px;margin:10px 0 2px;}}
  .chips a{{
    font-size:13px;padding:1px 10px;border:1px solid var(--line);border-radius:14px;
    background:var(--card);color:var(--ink-2);text-decoration:none;
  }}
  .chips a:hover{{border-color:var(--accent);color:var(--accent);}}

  .group{{margin-top:26px;}}
  .group h2{{
    font-size:14px;margin:0 0 10px;padding-left:10px;border-left:3px solid var(--accent);
    color:var(--ink-2);font-weight:600;letter-spacing:.5px;
  }}
  .group h2 .num{{color:var(--accent);margin-right:6px;font-weight:700;}}

  .entry{{
    background:var(--card);border:1px solid var(--line);border-radius:6px;
    padding:14px 18px 13px;margin:0 0 10px;
  }}
  .entry .head{{display:flex;align-items:baseline;flex-wrap:wrap;gap:4px 10px;}}
  .entry .w{{font-size:22px;font-weight:700;letter-spacing:.5px;font-family:"Hiragino Sans","Noto Sans JP",sans-serif;}}
  .entry .ac{{font-size:16px;font-weight:700;color:var(--accent);}}
  .entry .kna{{font-size:15px;color:var(--ink-2);}}
  .entry .pos{{font-size:11.5px;background:var(--accent-soft);color:var(--accent);padding:1px 6px;border-radius:3px;font-weight:600;align-self:center;}}

  .pitch{{display:flex;flex-wrap:wrap;align-items:flex-end;gap:2px;margin:8px 0 0;}}
  .mo{{display:inline-flex;flex-direction:column;align-items:center;min-width:24px;padding:1px 3px 2px;border-radius:3px;}}
  .mo .m{{font-size:15px;line-height:1.25;}}
  .mo .t{{font-size:10px;line-height:1.25;}}
  .mo.hi{{background:var(--accent-soft);}}
  .mo.hi .m{{color:var(--accent);font-weight:700;}}
  .mo.hi .t{{color:var(--accent);}}
  .mo.lo .m{{color:var(--ink-2);}}
  .mo.lo .t{{color:var(--ink-3);}}
  .mo.gap{{margin-left:12px;}}
  .ptype{{margin-left:8px;font-size:12px;color:var(--ink-3);padding-bottom:5px;}}

  .mean{{margin-top:8px;font-size:14.5px;}}
  .ex{{margin-top:8px;padding:8px 12px;background:#f7f4ee;border-left:3px solid var(--gold);border-radius:0 4px 4px 0;}}
  .ex .jp{{font-size:15px;font-family:"Hiragino Sans","Noto Sans JP",sans-serif;}}
  .ex .kna{{font-size:12.5px;color:var(--ink-3);margin-top:2px;}}
  .ex .zh{{font-size:13px;color:var(--ink-2);margin-top:2px;}}
  .note{{margin-top:8px;font-size:13px;color:var(--ink-2);background:var(--gold-soft);padding:5px 10px;border-radius:4px;}}

  .empty{{padding:34px;text-align:center;color:var(--ink-3);background:var(--card);border:1px dashed var(--line);border-radius:6px;}}
  .none{{display:none;}}
  footer{{margin-top:38px;padding-top:16px;border-top:1px solid var(--line);color:var(--ink-3);font-size:12.5px;overflow-wrap:anywhere;}}
  .ex .jp,.ex .kna,.ex .zh,.note,.mean{{overflow-wrap:anywhere;}}
  code{{background:#f0ede6;padding:1px 5px;border-radius:3px;font-family:"SF Mono",Menlo,monospace;font-size:12.5px;}}

  @media (max-width:640px){{
    .wrap{{padding:0 14px;}}
    header.title{{padding:22px 0 14px;}}
    header.title h1{{font-size:23px;}}
    header.title .sub{{font-size:12px;word-break:break-word;}}
    .entry{{padding:12px 13px 11px;}}
    .entry .w{{font-size:20px;}}
    .mo{{min-width:21px;padding:1px 2px 2px;}}
    .ptype{{width:100%;margin-left:0;padding:2px 0 0;}}
  }}
  @media print{{
    body{{background:#fff;}}
    nav,.tools,.chips{{display:none;}}
    .entry{{break-inside:avoid;}}
  }}
</style>
</head>
<body>
<nav>
  <div class="inner">
    <a class="home" href="index.html">← 目录</a>
    <a href="00_语法地图.html">语法地图</a>
  </div>
</nav>

<div class="wrap">
<header class="title">
  <h1>单词本</h1>
  <div class="sub">给词 / 讲句子 → 记一条：读音 ＋ 音调数字 ＋ 例句 ｜ 共 {total} 词</div>
</header>

<div class="tools">
  <input id="q" type="search" placeholder="搜 汉字 / 假名 / 中文意思 / 例句…" autocomplete="off">
  <div class="hint">音调颜色：<b style="color:var(--accent)">高</b> 与 <b style="color:var(--ink-2)">低</b> 按拍标出；数字＝音调核（⓪ 平板，① 頭高，…）</div>
  <div class="chips">{chips}</div>
</div>

{body}

<footer>
  加词：把单词或句子发我 → 在 <code>单词本.tsv</code> 追加一行 → 跑 <code>python3 生成单词本.py</code>（<code>发布.sh</code> 会自动跑）。<br>
  音调数字：0＝平板（后续助词也高）；1＝頭高（第一拍高后降）；拍数＝尾高（最后一拍高，后续助词降）；其余＝中高（第 N 拍后降）。<br>
  生成于 {now}
</footer>
</div>

<script>
(function(){{
  var q=document.getElementById('q');
  var entries=[].slice.call(document.querySelectorAll('.entry'));
  var groups=[].slice.call(document.querySelectorAll('.group'));
  function norm(s){{
    return s.replace(/[\u30a1-\u30f6]/g,function(c){{return String.fromCharCode(c.charCodeAt(0)-0x60);}}).toLowerCase();
  }}
  entries.forEach(function(e){{e.setAttribute('data-k',norm(e.getAttribute('data-k')));}});
  function run(){{
    var k=norm(q.value.trim());
    var shown=0;
    entries.forEach(function(e){{
      var hit=!k||e.getAttribute('data-k').indexOf(k)>=0;
      e.classList.toggle('none',!hit);
      if(hit) shown++;
    }});
    groups.forEach(function(g){{
      g.classList.toggle('none',!g.querySelector('.entry:not(.none)'));
    }});
  }}
  q.addEventListener('input',run);
}})();
</script>
</body>
</html>
"""


def main():
    rows = load()
    new = build_html(rows)
    if OUT.exists():
        strip = lambda s: re.sub(r"生成于 [0-9: \-]+", "", s)
        if strip(OUT.read_text(encoding="utf-8")) == strip(new):
            print(f"01_单词本.html 无变化（{len(rows)} 词）")
            return 0
    OUT.write_text(new, encoding="utf-8")
    print(f"已生成 {OUT.name}（{len(rows)} 词）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
