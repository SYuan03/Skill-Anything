"""Portable exports for sharing a :class:`~skill_anything.models.SkillPack`.

The web export is deliberately a single, dependency-free HTML file. It can be
opened from disk, attached to an email, or hosted on GitHub Pages without a
build step. The Anki export uses tab-separated UTF-8 text, which Anki imports
without an additional Python package.
"""

from __future__ import annotations

import csv
import html
import json
from datetime import datetime, timezone
from pathlib import Path

from skill_anything.models import SkillPack, slugify


class AnkiExporter:
    """Export flashcards and quiz questions as an Anki-compatible TSV file."""

    def export(self, pack: SkillPack, output_dir: str | Path) -> Path:
        out = Path(output_dir)
        out.mkdir(parents=True, exist_ok=True)
        path = out / f"{slugify(pack.title)}-anki.tsv"
        topic_tag = self._tag(slugify(pack.title))

        with path.open("w", encoding="utf-8", newline="") as handle:
            handle.write("#separator:Tab\n")
            handle.write("#html:true\n")
            handle.write("#columns:Front\tBack\tTags\n")
            handle.write("#tags column:3\n")
            writer = csv.writer(handle, delimiter="\t", lineterminator="\n")

            for card in pack.flashcards:
                tags = ["skill-anything", topic_tag, "flashcard"]
                tags.extend(self._tag(tag) for tag in card.tags)
                writer.writerow(
                    [
                        self._html(card.front),
                        self._with_citation(self._html(card.back), card.citation),
                        " ".join(dict.fromkeys(filter(None, tags))),
                    ]
                )

            for question in pack.quiz_questions:
                front = self._html(question.question)
                if question.options:
                    front += "<br><br>" + "<br>".join(
                        self._html(option) for option in question.options
                    )
                back = f"<strong>Answer:</strong> {self._html(question.answer)}"
                if question.explanation:
                    back += f"<br><br>{self._html(question.explanation)}"
                back = self._with_citation(back, question.citation)
                tags = [
                    "skill-anything",
                    topic_tag,
                    "quiz",
                    self._tag(question.difficulty.value),
                    self._tag(question.question_type.value),
                ]
                writer.writerow([front, back, " ".join(filter(None, tags))])

        return path

    @staticmethod
    def _html(value: str) -> str:
        return html.escape(str(value), quote=False).replace("\n", "<br>")

    @staticmethod
    def _tag(value: str) -> str:
        return "-".join(value.strip().lower().split()).replace("_", "-")

    @classmethod
    def _with_citation(cls, value: str, citation: object) -> str:
        if citation is None:
            return value
        label = cls._html(citation.label)
        excerpt = cls._html(citation.excerpt)
        return f"{value}<br><br><small>Source ({label}): “{excerpt}”</small>"


class WebExporter:
    """Export a study pack as a self-contained interactive learning site."""

    def export(self, pack: SkillPack, output_dir: str | Path) -> Path:
        from skill_anything import __version__

        site_dir = Path(output_dir) / f"{slugify(pack.title)}-site"
        site_dir.mkdir(parents=True, exist_ok=True)
        payload = json.dumps(pack.to_dict(), ensure_ascii=False, separators=(",", ":"))
        # Prevent source text from escaping the application/json script tag.
        payload = payload.replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")
        generated = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        page = (
            _PAGE.replace("__PACK_JSON__", payload)
            .replace("__PACK_TITLE__", html.escape(pack.title, quote=True))
            .replace("__GENERATED_DATE__", generated)
            .replace("__VERSION__", html.escape(__version__, quote=True))
        )
        index = site_dir / "index.html"
        index.write_text(page, encoding="utf-8")
        return index


_PAGE = r'''<!doctype html>
<html lang="en" data-theme="light">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width,initial-scale=1">
  <meta name="description" content="Interactive study pack for __PACK_TITLE__">
  <title>__PACK_TITLE__ · Skill-Anything</title>
  <style>
    :root{--bg:#f6f7fb;--card:#fff;--text:#172033;--muted:#687085;--line:#e5e8f0;--brand:#6557e8;--brand2:#16a6a1;--good:#138a5b;--bad:#d93848;--warn:#c27803;--code-bg:#f0f2f8;--shadow:0 12px 36px rgba(32,37,63,.08)}
    [data-theme="dark"]{--bg:#10121a;--card:#191c27;--text:#edf0f7;--muted:#9ba4b8;--line:#2d3242;--brand:#978cff;--brand2:#3bd1c9;--good:#42d397;--bad:#f87171;--warn:#fbbf24;--code-bg:#121520;--shadow:0 14px 40px rgba(0,0,0,.32)}
    *{box-sizing:border-box}html{scroll-behavior:smooth}body{margin:0;background:var(--bg);color:var(--text);font:16px/1.65 Inter,"PingFang SC","Hiragino Sans GB","Microsoft YaHei","Noto Sans CJK SC",ui-sans-serif,system-ui,-apple-system,BlinkMacSystemFont,"Segoe UI",sans-serif}button,input,textarea{font:inherit}button{cursor:pointer}
    a{color:var(--brand);text-decoration:none}a:hover{text-decoration:underline}
    .shell{width:min(1160px,calc(100% - 32px));margin:auto}.hero{padding:52px 0 22px;background:radial-gradient(circle at 10% 0,rgba(101,87,232,.16),transparent 36%),radial-gradient(circle at 88% 12%,rgba(22,166,161,.14),transparent 32%)}
    .topbar{display:flex;justify-content:space-between;gap:16px;align-items:center}.brand{font-weight:800;letter-spacing:-.02em;color:var(--text)}.brand span{color:var(--brand)}.actions{display:flex;gap:8px;flex-wrap:wrap}.icon-btn,.action{border:1px solid var(--line);background:var(--card);color:var(--text);border-radius:11px;padding:8px 13px;transition:border-color .15s,background .15s,transform .1s}.action:hover,.icon-btn:hover{border-color:var(--brand)}.action.primary{border-color:var(--brand);background:var(--brand);color:#fff}.action.good{border-color:var(--good);background:color-mix(in srgb,var(--good) 14%,var(--card));color:var(--good)}.action.bad{border-color:var(--bad);background:color-mix(in srgb,var(--bad) 12%,var(--card));color:var(--bad)}.action.small{padding:5px 10px;font-size:.84rem;border-radius:999px}.action.active-chip{border-color:var(--brand);background:color-mix(in srgb,var(--brand) 14%,var(--card));color:var(--brand);font-weight:600}
    h1{font-size:clamp(2.1rem,5.5vw,4.1rem);line-height:1.05;max-width:920px;margin:44px 0 16px;letter-spacing:-.045em}.subtitle{color:var(--muted);max-width:780px;font-size:1.05rem}.subtitle code{background:var(--code-bg);padding:1px 6px;border-radius:6px;font-size:.88em;color:var(--text)}.meta{display:flex;gap:8px;flex-wrap:wrap;margin-top:20px}.pill{background:var(--card);border:1px solid var(--line);padding:5px 11px;border-radius:999px;color:var(--muted);font-size:.85rem}
    .stats{display:grid;grid-template-columns:repeat(4,1fr);gap:12px;margin:26px 0}.stat{background:var(--card);border:1px solid var(--line);border-radius:16px;padding:16px 18px;box-shadow:var(--shadow)}.stat strong{display:block;font-size:1.6rem;line-height:1.1}.stat span{color:var(--muted);font-size:.85rem}
    .toolbar{position:sticky;top:0;z-index:5;background:color-mix(in srgb,var(--bg) 90%,transparent);backdrop-filter:blur(14px);border-bottom:1px solid var(--line);padding:11px 0}.toolbar-inner{display:flex;gap:10px;align-items:center}.tabs{display:flex;gap:6px;overflow:auto;flex:1;scrollbar-width:none}.tab{white-space:nowrap;border:0;background:transparent;color:var(--muted);padding:8px 12px;border-radius:10px;font-weight:500}.tab.active{background:var(--card);color:var(--brand);box-shadow:0 3px 12px rgba(0,0,0,.06);font-weight:700}.search-wrap{display:flex;align-items:center;gap:6px}.search{width:min(250px,30vw);border:1px solid var(--line);background:var(--card);color:var(--text);border-radius:11px;padding:8px 12px}.match-badge{font-size:.8rem;color:var(--brand);white-space:nowrap}
    main{padding:28px 0 70px}.panel{display:none}.panel.active{display:block}.card{background:var(--card);border:1px solid var(--line);border-radius:18px;padding:clamp(18px,3vw,30px);box-shadow:var(--shadow);margin-bottom:16px}.card h2,.card h3{line-height:1.25;letter-spacing:-.02em}.prose{max-width:920px}.prose h2{margin-top:1.7em;padding-bottom:6px;border-bottom:1px solid var(--line)}.prose h3{margin-top:1.3em}.prose code{background:var(--code-bg);padding:2px 6px;border-radius:6px;font-size:.88em}.prose pre.code-block{background:var(--code-bg);border:1px solid var(--line);border-radius:12px;padding:14px 16px;overflow:auto;font-size:.86rem;line-height:1.55}.prose pre.code-block code{background:transparent;padding:0}.prose blockquote.quote{margin:12px 0;padding:10px 14px;border-left:3px solid var(--brand2);background:var(--bg);color:var(--muted);border-radius:0 10px 10px 0}.table-wrap{overflow-x:auto;margin:14px 0}
    .concept-grid,.glossary-grid,.exercise-grid{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:14px}.concept{border-left:4px solid var(--brand)}.concept.flash-hi{outline:2px solid var(--brand);box-shadow:0 0 0 4px color-mix(in srgb,var(--brand) 18%,transparent)}.muted{color:var(--muted)}
    .cmap-wrap{margin:16px 0 8px;padding:14px;border:1px solid var(--line);border-radius:16px;background:color-mix(in srgb,var(--bg) 72%,var(--card));overflow-x:auto}.cmap-svg{width:100%;height:auto;display:block}.cmap-node{cursor:pointer;transition:opacity .15s}.cmap-node:hover rect{stroke:var(--brand);stroke-width:1.8}.cmap-caption{font-size:.8rem;color:var(--muted);margin-top:8px;text-align:right}
    .filter-bar{display:flex;gap:8px;flex-wrap:wrap;align-items:center;justify-content:space-between;margin-bottom:16px}.chips{display:flex;gap:6px;flex-wrap:wrap;align-items:center}
    .quiz-card{max-width:840px;margin:auto}.quiz-head{display:flex;justify-content:space-between;gap:12px;flex-wrap:wrap;color:var(--muted);font-size:.9rem}.options{display:grid;gap:10px;margin:18px 0}.option{display:flex;align-items:flex-start;gap:10px;width:100%;border:1px solid var(--line);background:var(--bg);color:var(--text);text-align:left;border-radius:12px;padding:12px 14px;transition:border-color .15s,background .15s}.option:hover:not(:disabled){border-color:var(--brand);background:color-mix(in srgb,var(--brand) 6%,var(--card))}.option:disabled{cursor:default}.option.correct{border-color:var(--good);background:color-mix(in srgb,var(--good) 14%,var(--card));color:var(--text);font-weight:600}.option.wrong{border-color:var(--bad);background:color-mix(in srgb,var(--bad) 12%,var(--card));color:var(--text)}.opt-key{display:inline-grid;place-items:center;min-width:24px;height:24px;border-radius:6px;background:var(--card);border:1px solid var(--line);font-size:.78rem;font-weight:700;color:var(--muted)}
    .open-input{width:100%;min-height:74px;border:1px solid var(--line);border-radius:12px;background:var(--bg);color:var(--text);padding:10px 12px;margin:12px 0;resize:vertical}
    .answer{display:none;border-left:4px solid var(--good);padding:14px 16px;background:color-mix(in srgb,var(--good) 9%,var(--card));border-radius:10px;margin-top:12px}.answer.show{display:block}.answer.wrong-box{border-left-color:var(--bad);background:color-mix(in srgb,var(--bad) 8%,var(--card))}.controls{display:flex;gap:8px;flex-wrap:wrap;margin-top:18px;align-items:center}.progress{height:7px;background:var(--line);border-radius:999px;overflow:hidden;margin:12px 0 20px}.progress>i{display:block;height:100%;background:linear-gradient(90deg,var(--brand),var(--brand2));transition:width .25s}.kbd-hint{font-size:.8rem;color:var(--muted);margin-top:14px}
    .flash-wrap{max-width:780px;margin:auto}.flashcard{min-height:310px;perspective:1000px;cursor:pointer}.flash-inner{min-height:310px;position:relative;transition:transform .45s;transform-style:preserve-3d}.flashcard.flipped .flash-inner{transform:rotateY(180deg)}.face{position:absolute;inset:0;display:grid;place-items:center;text-align:center;padding:32px;background:var(--card);border:1px solid var(--line);border-radius:22px;backface-visibility:hidden;box-shadow:var(--shadow);font-size:clamp(1.1rem,2.4vw,1.65rem);overflow:auto}.back{transform:rotateY(180deg);border-color:var(--brand2);font-size:clamp(1rem,1.9vw,1.25rem)}
    .tag{display:inline-block;padding:3px 9px;border-radius:999px;background:color-mix(in srgb,var(--brand) 12%,var(--card));color:var(--brand);font-size:.78rem;margin:2px}.source{display:block;margin-top:12px;padding:10px 12px;border-left:3px solid var(--brand2);background:var(--bg);color:var(--muted);font-size:.82rem;text-align:left;border-radius:0 8px 8px 0}.empty{text-align:center;color:var(--muted);padding:46px}.footer{text-align:center;color:var(--muted);padding:32px;border-top:1px solid var(--line);font-size:.9rem}table{width:100%;border-collapse:collapse}th,td{text-align:left;padding:9px 10px;border-bottom:1px solid var(--line);vertical-align:top}th{color:var(--muted);font-size:.82rem;text-transform:uppercase;background:color-mix(in srgb,var(--bg) 60%,var(--card))}
    @media(max-width:760px){.stats{grid-template-columns:repeat(2,1fr)}.concept-grid,.glossary-grid,.exercise-grid{grid-template-columns:1fr}.search{width:130px}.hero{padding-top:26px}h1{margin-top:28px}.topbar{align-items:flex-start}.hide-mobile{display:none}}
    @media print{.toolbar,.actions,.controls,.filter-bar,.kbd-hint,.footer{display:none!important}.panel{display:block!important}.card{box-shadow:none;break-inside:avoid}.hero{padding:18px 0}.flashcard,.flash-inner{min-height:auto;height:auto}.face{position:relative;min-height:110px}.back{transform:none;margin-top:8px}.flash-inner{transform:none!important}}
  </style>
</head>
<body>
  <header class="hero"><div class="shell">
    <div class="topbar">
      <a class="brand" href="https://github.com/SYuan03/Skill-Anything" target="_blank" rel="noopener noreferrer">Skill<span>Anything</span></a>
      <div class="actions">
        <button class="icon-btn" id="theme" aria-label="Toggle theme" title="Toggle light/dark theme">◐</button>
        <button class="action hide-mobile" id="download">↓ JSON</button>
        <button class="action" onclick="window.print()">Print</button>
      </div>
    </div>
    <h1 id="title"></h1><p class="subtitle" id="summary"></p><div class="meta" id="meta"></div><div class="stats" id="stats"></div>
  </div></header>
  <nav class="toolbar"><div class="shell toolbar-inner"><div class="tabs" id="tabs"></div><div class="search-wrap"><input class="search" id="search" type="search" placeholder="Search this pack…" aria-label="Search"><span class="match-badge" id="match-badge"></span></div></div></nav>
  <main class="shell">
    <section class="panel active" data-panel="overview"><div class="card prose searchable" id="overview"></div></section>
    <section class="panel" data-panel="notes"><div class="card prose searchable" id="notes"></div></section>
    <section class="panel" data-panel="concepts"><div class="concept-grid" id="concepts"></div></section>
    <section class="panel" data-panel="glossary"><div class="glossary-grid" id="glossary"></div></section>
    <section class="panel" data-panel="quiz"><div id="quiz"></div></section>
    <section class="panel" data-panel="cards"><div id="cards"></div></section>
    <section class="panel" data-panel="exercises"><div class="exercise-grid" id="exercises"></div></section>
  </main>
  <footer class="footer">Generated __GENERATED_DATE__ by <a href="https://github.com/SYuan03/Skill-Anything" target="_blank" rel="noopener noreferrer"><strong>Skill-Anything v__VERSION__</strong></a> · works 100% offline</footer>
  <script id="pack-data" type="application/json">__PACK_JSON__</script>
  <script>
  (()=>{'use strict';
    const p=JSON.parse(document.getElementById('pack-data').textContent), $=s=>document.querySelector(s);
    const store={get:(k,d)=>{try{return localStorage.getItem(k)??d}catch{return d}},set:(k,v)=>{try{localStorage.setItem(k,v)}catch{}}};
    const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
    const inline=s=>{
      let t=esc(s);
      t=t.replace(/\[([^\]]+)\]\((https?:\/\/[^)\s]+)\)/g,'<a href="$2" target="_blank" rel="noopener noreferrer">$1</a>');
      t=t.replace(/`([^`]+)`/g,'<code>$1</code>');
      t=t.replace(/\*\*(.+?)\*\*/g,'<strong>$1</strong>');
      t=t.replace(/(^|[^*])\*([^*]+)\*(?!\*)/g,'$1<em>$2</em>');
      return t;
    };
    const cite=s=>s&&s.excerpt?`<small class="source">Source: ${esc(s.section)}${s.locator?' · '+esc(s.locator):''}<br>“${esc(s.excerpt)}”</small>`:'';
    function splitTableRow(line){
      const cells=[];let cur='',bs=false;
      const trimmed=line.trim().replace(/^\|/,'').replace(/\|$/,'');
      for(const ch of trimmed){if(bs){cur+=ch;bs=false}else if(ch==='\\'){bs=true}else if(ch==='|'){cells.push(cur.trim());cur=''}else{cur+=ch}}
      cells.push(cur.trim());return cells;
    }
    function md(src){
      const lines=String(src||'').split('\n');let out='',listType='',inCode=false,codeLines=[];
      const closeList=()=>{if(listType){out+=`</${listType}>`;listType=''}};
      for(let i=0;i<lines.length;i++){
        const raw=lines[i],line=raw.trimEnd(),tr=line.trim();
        if(tr.startsWith('```')){
          closeList();
          if(!inCode){inCode=true;codeLines=[]}else{out+=`<pre class="code-block"><code>${esc(codeLines.join('\n'))}</code></pre>`;inCode=false}
          continue;
        }
        if(inCode){codeLines.push(raw);continue}
        if(!tr){closeList();continue}
        if(/^\|.+\|$/.test(tr)&&i+1<lines.length&&/^\|[\s:|-]+\|$/.test(lines[i+1].trim())){
          closeList();
          const headers=splitTableRow(tr);i+=2;
          let rows='';
          while(i<lines.length&&/^\|.+\|$/.test(lines[i].trim())){
            const cols=splitTableRow(lines[i]);
            rows+='<tr>'+cols.map(c=>`<td>${inline(c)}</td>`).join('')+'</tr>';
            i++;
          }
          i--;
          out+=`<div class="table-wrap"><table><thead><tr>${headers.map(h=>`<th>${inline(h)}</th>`).join('')}</tr></thead><tbody>${rows}</tbody></table></div>`;
          continue;
        }
        if(/^#{1,4} /.test(tr)){closeList();const n=tr.match(/^#+/)[0].length;out+=`<h${n}>${inline(tr.slice(n+1))}</h${n}>`;continue}
        if(/^> ?/.test(tr)){closeList();out+=`<blockquote class="quote">${inline(tr.replace(/^> ?/,''))}</blockquote>`;continue}
        if(/^[-*] /.test(tr)){if(listType!=='ul'){closeList();out+='<ul>';listType='ul'}out+=`<li>${inline(tr.slice(2))}</li>`;continue}
        if(/^\d+\. /.test(tr)){if(listType!=='ol'){closeList();out+='<ol>';listType='ol'}out+=`<li>${inline(tr.replace(/^\d+\. /,''))}</li>`;continue}
        closeList();out+=`<p>${inline(tr)}</p>`;
      }
      if(inCode){out+=`<pre class="code-block"><code>${esc(codeLines.join('\n'))}</code></pre>`}
      closeList();return out;
    }

    document.title=p.title+' · Skill-Anything';
    $('#title').textContent=p.title;
    $('#summary').innerHTML=inline((p.summary||'A portable interactive study pack.').split(/\n\s*\n/)[0]);
    const counts=[['Concepts',(p.key_concepts||[]).length],['Questions',(p.quiz_questions||[]).length],['Flashcards',(p.flashcards||[]).length],['Exercises',(p.practice_exercises||[]).length]];
    $('#stats').innerHTML=counts.map(([k,v])=>`<div class="stat"><strong>${v}</strong><span>${k}</span></div>`).join('');
    const grounding=(p.metadata&&p.metadata.grounding)||{};
    const metaPills=[p.source_type,p.source_ref];
    const allInteractive=[...(p.quiz_questions||[]),...(p.flashcards||[]),...(p.practice_exercises||[])];
    const citedItems=grounding.interactive_items?grounding.cited_interactive_items:allInteractive.filter(x=>x&&x.source&&x.source.excerpt).length;
    const totalItems=grounding.interactive_items||allInteractive.length;
    if(citedItems){metaPills.push(`Verified citations: ${citedItems}/${totalItems}`)}
    $('#meta').innerHTML=metaPills.filter(Boolean).map(x=>`<span class="pill">${esc(x)}</span>`).join('');

    const tabs=[['overview','Overview'],['notes','Notes'],['concepts','Concepts'],['glossary','Glossary'],['quiz','Quiz'],['cards','Flashcards'],['exercises','Exercises']];
    $('#tabs').innerHTML=tabs.map((t,i)=>`<button class="tab ${i?'':'active'}" data-tab="${t[0]}">${t[1]}</button>`).join('');

    function clipLabel(str,maxUnits){
      let u=0,out='';
      for(const ch of String(str||'')){const w=/[\u3000-\u9fff\uac00-\ud7af]/.test(ch)?1.8:1;if(u+w>maxUnits)return out.trimEnd()+'…';out+=ch;u+=w}
      return out;
    }
    function conceptMapSvg(pack){
      const raw=(pack.key_concepts||[]).slice(0,8);
      if(raw.length<2)return '';
      const labels=raw.map((c,i)=>({idx:i,text:clipLabel(String(c).split(/[:：]/)[0].replace(/^\*+|\*+$/g,'').trim()||c,22)}));
      const left=labels.filter((_,i)=>i%2===0), right=labels.filter((_,i)=>i%2===1);
      const rows=Math.max(left.length,right.length), rowH=58, padY=28, H=Math.max(200,rows*rowH+padY*2), W=880;
      const cx=W/2, cy=H/2, rootW=216, rootH=56, nodeW=230, nodeH=42, lx=24, rx=W-24-nodeW;
      const yFor=(idx,count)=>padY+((H-padY*2)/(count+1))*(idx+1);
      let paths='', nodes='';
      left.forEach((item,i)=>{
        const ny=yFor(i,left.length), x1=cx-rootW/2, x2=lx+nodeW, mx=(x1+x2)/2;
        paths+=`<path d="M ${x1} ${cy} C ${mx} ${cy}, ${mx} ${ny}, ${x2} ${ny}" fill="none" stroke="var(--brand)" stroke-opacity=".38" stroke-width="2"/>`;
        nodes+=`<g class="cmap-node" data-jump-concept="${item.idx}"><rect x="${lx}" y="${ny-nodeH/2}" width="${nodeW}" height="${nodeH}" rx="11" fill="var(--card)" stroke="var(--line)" stroke-width="1.2"/><text x="${lx+14}" y="${ny+5}" fill="var(--text)" font-size="13" font-weight="600">${esc(item.text)}</text></g>`;
      });
      right.forEach((item,i)=>{
        const ny=yFor(i,right.length), x1=cx+rootW/2, x2=rx, mx=(x1+x2)/2;
        paths+=`<path d="M ${x1} ${cy} C ${mx} ${cy}, ${mx} ${ny}, ${x2} ${ny}" fill="none" stroke="var(--brand2)" stroke-opacity=".42" stroke-width="2"/>`;
        nodes+=`<g class="cmap-node" data-jump-concept="${item.idx}"><rect x="${rx}" y="${ny-nodeH/2}" width="${nodeW}" height="${nodeH}" rx="11" fill="var(--card)" stroke="var(--line)" stroke-width="1.2"/><text x="${rx+14}" y="${ny+5}" fill="var(--text)" font-size="13" font-weight="600">${esc(item.text)}</text></g>`;
      });
      const rootLabel=clipLabel(pack.title||'Study Pack',20);
      const rootNode=`<g><rect x="${cx-rootW/2}" y="${cy-rootH/2}" width="${rootW}" height="${rootH}" rx="15" fill="var(--brand)"/><text x="${cx}" y="${cy+5}" text-anchor="middle" fill="#fff" font-size="14" font-weight="700">${esc(rootLabel)}</text></g>`;
      return `<h2>Concept Map</h2><div class="cmap-wrap"><svg class="cmap-svg" viewBox="0 0 ${W} ${H}" role="img" aria-label="Concept map for ${esc(pack.title)}">${paths}${nodes}${rootNode}</svg><div class="cmap-caption">Click any concept node to jump to its explanation · 100% offline SVG</div></div>`;
    }
    const outline=(p.timeline||[]).length?'<h2>Outline</h2><div class="table-wrap"><table><thead><tr><th>Position</th><th>Topic</th><th>Summary</th></tr></thead><tbody>'+p.timeline.map(x=>`<tr><td><code>${esc(x.position)}</code></td><td><strong>${esc(x.title)}</strong></td><td>${inline(x.summary)}</td></tr>`).join('')+'</tbody></table></div>':'';
    const pathLabels={prerequisites:'Prerequisites',next_steps:'Next Steps',resources:'Resources'};
    const learning=Object.entries(p.learning_path||{}).filter(([,v])=>v&&v.length).map(([k,v])=>`<h3>${esc(pathLabels[k]||k)}</h3><ul>${v.map(x=>`<li>${inline(x)}</li>`).join('')}</ul>`).join('');
    $('#overview').innerHTML=`<h2>Overview</h2>${md(p.summary)}${conceptMapSvg(p)}${outline}${p.cheat_sheet?'<h2>Cheat Sheet</h2>'+md(p.cheat_sheet):''}${(p.takeaways||[]).length?'<h2>Takeaways</h2><ul>'+p.takeaways.map(x=>`<li>${inline(x)}</li>`).join('')+'</ul>':''}${learning?'<h2>Learning Path</h2>'+learning:''}`;
    $('#notes').innerHTML=`<h2>Detailed Notes</h2>${md(p.detailed_notes)||'<p class="muted">No detailed notes in this pack.</p>'}`;
    const empty=t=>`<div class="card empty">No ${t} in this pack.</div>`;
    $('#concepts').innerHTML=(p.key_concepts||[]).map((x,i)=>`<article class="card concept searchable" data-concept-idx="${i}"><span class="muted">${String(i+1).padStart(2,'0')}</span><p>${inline(x)}</p></article>`).join('')||empty('concepts');
    $('#glossary').innerHTML=(p.glossary||[]).map(g=>`<article class="card searchable"><h3>${esc(g.term)}</h3><p>${inline(g.definition)}</p>${(g.related_terms||[]).map(t=>`<span class="tag">${esc(t)}</span>`).join('')}</article>`).join('')||empty('glossary entries');
    $('#exercises').innerHTML=(p.practice_exercises||[]).map((e,i)=>`<article class="card searchable"><div class="muted">Exercise ${i+1} · ${esc(e.difficulty||'')} · ${esc(e.type||'')}</div><h3>${esc(e.title)}</h3>${md(e.description)}${(e.hints||[]).length?'<details><summary>Hints</summary><ul>'+e.hints.map(x=>`<li>${inline(x)}</li>`).join('')+'</ul></details>':''}${e.solution?`<details><summary>Solution</summary>${md(e.solution)}</details>`:''}${cite(e.source)}</article>`).join('')||empty('exercises');

    // Interactive Quiz with clickable grading, difficulty filter, missed-only retry, keyboard shortcuts
    const quizKey='sa:v2:'+p.title+':quiz';
    let qState={answers:{},missed:[]};
    try{const saved=JSON.parse(store.get(quizKey,'{}'));if(saved&&typeof saved==='object'){qState={answers:saved.answers||{},missed:saved.missed||[]}}}catch{}
    const saveQ=()=>store.set(quizKey,JSON.stringify(qState));
    let qDiff='all',qMissedOnly=false,qi=0;
    const allQ=(p.quiz_questions||[]).map((q,idx)=>Object.assign({},q,{_idx:idx}));

    function optionMatchesAnswer(opt,ans){
      const o=String(opt||'').trim().toLowerCase(), a=String(ans||'').trim().toLowerCase();
      if(!o||!a)return false;
      if(o===a)return true;
      const oLetter=o.match(/^([a-d])(?:[.)]|\s)/), aLetter=a.match(/^([a-d])(?:[.)]|\s*$)/);
      if(oLetter&&aLetter&&oLetter[1]===aLetter[1])return true;
      if(o.replace(/^[a-d][.)]\s*/,'')===a.replace(/^[a-d][.)]\s*/,''))return true;
      return false;
    }

    function filteredQuestions(){
      return allQ.filter(q=>{
        if(qDiff!=='all'&&String(q.difficulty||'').toLowerCase()!==qDiff)return false;
        if(qMissedOnly&&!qState.missed.includes(q._idx))return false;
        return true;
      });
    }

    function renderQuiz(){
      if(!allQ.length){$('#quiz').innerHTML=empty('quiz questions');return}
      const list=filteredQuestions();
      const answeredIds=Object.keys(qState.answers);
      const correctCount=answeredIds.filter(id=>qState.answers[id]&&qState.answers[id].correct).length;
      const pctScore=answeredIds.length?Math.round(correctCount/answeredIds.length*100):0;

      const filterHtml=`<div class="quiz-card"><div class="filter-bar"><div class="chips">${['all','easy','medium','hard'].map(d=>`<button class="action small ${qDiff===d?'active-chip':''}" data-qdiff="${d}">${d==='all'?'All':d[0].toUpperCase()+d.slice(1)}</button>`).join('')}<button class="action small ${qMissedOnly?'active-chip':''}" id="q-missed-btn">Missed (${qState.missed.length})</button></div><div class="chips"><span class="pill">Score: ${correctCount}/${answeredIds.length} (${pctScore}%)</span><button class="action small" id="q-reset">Reset</button></div></div>`;

      if(!list.length){
        $('#quiz').innerHTML=filterHtml+`<div class="card empty">No questions match this filter.${qMissedOnly?' Great job — no missed questions!':''}</div></div>`;
        bindQuizFilters();return;
      }

      qi=((qi%list.length)+list.length)%list.length;
      const q=list[qi], prev=qState.answers[q._idx];
      const opts=(q.options&&q.options.length)?q.options:(q.type==='true_false'?['A. True','B. False']:[]);
      const hasOpts=opts.length>0;
      const progPct=Math.round((answeredIds.length/allQ.length)*100);

      let bodyHtml='';
      if(hasOpts){
        bodyHtml=`<div class="options">${opts.map((o,idx)=>{
          let cls='option';
          if(prev){
            if(optionMatchesAnswer(o,q.answer))cls+=' correct';
            else if(prev.picked===idx&&!prev.correct)cls+=' wrong';
          }
          return `<button class="${cls}" data-opt="${idx}" ${prev?'disabled':''}><span class="opt-key">${idx+1}</span><span>${inline(o)}</span></button>`;
        }).join('')}</div>`;
      }else{
        bodyHtml=`<textarea class="open-input" id="open-ans" placeholder="Type your answer here before revealing the reference answer…">${prev&&prev.text?esc(prev.text):''}</textarea>`;
      }

      const showAns=Boolean(prev);
      const ansCls=showAns?`answer show ${prev&&prev.correct===false?'wrong-box':''}`:'answer';
      const statusLabel=prev?(prev.correct?'✓ Correct':'✗ Needs review'):'Reference Answer';

      $('#quiz').innerHTML=filterHtml+`<div class="card">
        <div class="quiz-head"><span>Question ${qi+1} / ${list.length}</span><span>${esc(q.difficulty)} · ${esc(q.type)}</span></div>
        <div class="progress"><i style="width:${progPct}%"></i></div>
        <h2>${inline(q.question)}</h2>
        ${bodyHtml}
        <div class="${ansCls}" id="answer"><strong>${statusLabel}:</strong> ${inline(q.answer)}<p>${inline(q.explanation||'')}</p>${cite(q.source)}</div>
        <div class="controls">
          <button class="action" id="qprev">← Prev</button>
          ${!hasOpts&&!prev?'<button class="action primary" id="reveal">Reveal Answer</button>':''}
          ${!hasOpts?'<button class="action good" id="mark-ok">I got it right</button><button class="action bad" id="mark-miss">Need review</button>':''}
          <button class="action primary" id="qnext">Next →</button>
        </div>
        <div class="kbd-hint">Shortcuts: ${hasOpts?'1–'+opts.length+' answer · ':''}← / → navigate</div>
      </div></div>`;

      bindQuizFilters();
      document.querySelectorAll('[data-opt]').forEach(btn=>{
        btn.onclick=()=>{
          const idx=Number(btn.dataset.opt), pickedOpt=opts[idx];
          const ok=optionMatchesAnswer(pickedOpt,q.answer);
          qState.answers[q._idx]={picked:idx,correct:ok};
          if(ok){qState.missed=qState.missed.filter(x=>x!==q._idx)}
          else if(!qState.missed.includes(q._idx)){qState.missed.push(q._idx)}
          saveQ();renderQuiz();
        };
      });
      const rev=$('#reveal');if(rev)rev.onclick=()=>$('#answer').classList.add('show');
      const okBtn=$('#mark-ok');if(okBtn)okBtn.onclick=()=>{const txt=($('#open-ans')&&$('#open-ans').value)||'';qState.answers[q._idx]={text:txt,correct:true};qState.missed=qState.missed.filter(x=>x!==q._idx);saveQ();qi++;renderQuiz()};
      const missBtn=$('#mark-miss');if(missBtn)missBtn.onclick=()=>{const txt=($('#open-ans')&&$('#open-ans').value)||'';qState.answers[q._idx]={text:txt,correct:false};if(!qState.missed.includes(q._idx))qState.missed.push(q._idx);saveQ();renderQuiz()};
      $('#qprev').onclick=()=>{qi--;renderQuiz()};
      $('#qnext').onclick=()=>{qi++;renderQuiz()};
    }

    function bindQuizFilters(){
      document.querySelectorAll('[data-qdiff]').forEach(b=>b.onclick=()=>{qDiff=b.dataset.qdiff;qi=0;renderQuiz()});
      const mBtn=$('#q-missed-btn');if(mBtn)mBtn.onclick=()=>{qMissedOnly=!qMissedOnly;qi=0;renderQuiz()};
      const rBtn=$('#q-reset');if(rBtn)rBtn.onclick=()=>{qState={answers:{},missed:[]};qMissedOnly=false;qi=0;saveQ();renderQuiz()};
    }
    renderQuiz();

    // Flashcards with tag filters, confidence ratings, unmastered filter, shuffle, keyboard shortcuts
    const cardKey='sa:v2:'+p.title+':cards';
    let cRatings={};
    try{const saved=JSON.parse(store.get(cardKey,'{}'));if(saved&&typeof saved==='object')cRatings=saved}catch{}
    const saveC=()=>store.set(cardKey,JSON.stringify(cRatings));
    const allCards=(p.flashcards||[]).map((c,idx)=>Object.assign({},c,{_idx:idx}));
    const allTags=[...new Set(allCards.flatMap(c=>c.tags||[]))].slice(0,10);
    let cTag='all',cDueOnly=false,ci=0,cardOrder=allCards.map(c=>c._idx);

    function filteredCards(){
      return cardOrder.map(id=>allCards[id]).filter(c=>{
        if(cTag!=='all'&&!(c.tags||[]).includes(cTag))return false;
        if(cDueOnly&&cRatings[c._idx]==='mastered')return false;
        return true;
      });
    }

    function renderCards(){
      if(!allCards.length){$('#cards').innerHTML=empty('flashcards');return}
      const list=filteredCards();
      const masteredCount=allCards.filter(c=>cRatings[c._idx]==='mastered').length;
      const pct=Math.round((masteredCount/allCards.length)*100);
      const headerHtml=`<div class="flash-wrap"><div class="filter-bar"><div class="chips"><button class="action small ${cTag==='all'?'active-chip':''}" data-ctag="all">All (${allCards.length})</button>${allTags.map(t=>`<button class="action small ${cTag===t?'active-chip':''}" data-ctag="${esc(t)}">#${esc(t)}</button>`).join('')}</div><div class="chips"><button class="action small ${cDueOnly?'active-chip':''}" id="c-due-btn">Due (${allCards.length-masteredCount})</button><button class="action small" id="c-shuffle">Shuffle</button></div></div>`;

      if(!list.length){
        $('#cards').innerHTML=headerHtml+`<div class="card empty">All cards in this filter are mastered!</div></div>`;
        bindCardFilters();return;
      }

      ci=((ci%list.length)+list.length)%list.length;
      const c=list[ci], rating=cRatings[c._idx]||'';
      $('#cards').innerHTML=headerHtml+`
        <div class="quiz-head"><span>Card ${ci+1} / ${list.length}</span><span>${masteredCount}/${allCards.length} mastered (${pct}%)</span></div>
        <div class="progress"><i style="width:${pct}%"></i></div>
        <div class="flashcard" id="flash"><div class="flash-inner">
          <div class="face front"><div><div class="muted" style="font-size:.82rem;margin-bottom:10px">Click or press Space to flip</div>${inline(c.front)}</div></div>
          <div class="face back"><div>${inline(c.back)}${cite(c.source)}</div></div>
        </div></div>
        <div class="controls">
          <button class="action" id="prev">← Prev</button>
          <button class="action primary" id="flip">Flip</button>
          <button class="action bad ${rating==='again'?'active-chip':''}" data-rate="again">1 · Again</button>
          <button class="action ${rating==='good'?'active-chip':''}" data-rate="good">2 · Good</button>
          <button class="action good ${rating==='mastered'?'active-chip':''}" data-rate="mastered">3 · Mastered</button>
          <button class="action" id="next">Next →</button>
        </div>
        <div style="margin-top:10px">${(c.tags||[]).map(t=>`<span class="tag">#${esc(t)}</span>`).join('')}</div>
        <div class="kbd-hint">Shortcuts: Space flip · 1/2/3 rate · ← / → navigate</div>
      </div>`;

      bindCardFilters();
      const flip=()=>$('#flash').classList.toggle('flipped');
      $('#flash').onclick=flip;$('#flip').onclick=flip;
      $('#prev').onclick=()=>{ci--;renderCards()};
      $('#next').onclick=()=>{ci++;renderCards()};
      document.querySelectorAll('[data-rate]').forEach(b=>b.onclick=()=>{
        cRatings[c._idx]=b.dataset.rate;saveC();ci++;renderCards();
      });
    }

    function bindCardFilters(){
      document.querySelectorAll('[data-ctag]').forEach(b=>b.onclick=()=>{cTag=b.dataset.ctag;ci=0;renderCards()});
      const dBtn=$('#c-due-btn');if(dBtn)dBtn.onclick=()=>{cDueOnly=!cDueOnly;ci=0;renderCards()};
      const sBtn=$('#c-shuffle');if(sBtn)sBtn.onclick=()=>{for(let i=cardOrder.length-1;i>0;i--){const j=Math.floor(Math.random()*(i+1));[cardOrder[i],cardOrder[j]]=[cardOrder[j],cardOrder[i]]}ci=0;renderCards()};
    }
    renderCards();

    // Tabs, Concept Map Jump, Search, Theme, Keyboard Shortcuts, JSON Download
    let activeTab='overview';
    function openTab(tabName){
      activeTab=tabName;
      document.querySelectorAll('.tab,.panel').forEach(x=>x.classList.remove('active'));
      const btn=document.querySelector(`[data-tab="${tabName}"]`);if(btn)btn.classList.add('active');
      const panel=$(`[data-panel="${tabName}"]`);if(panel)panel.classList.add('active');
    }
    document.addEventListener('click',e=>{
      const jump=e.target.closest('[data-jump-concept]');
      if(jump){
        openTab('concepts');
        const target=document.querySelector(`[data-concept-idx="${jump.dataset.jumpConcept}"]`);
        if(target){target.scrollIntoView({behavior:'smooth',block:'center'});target.classList.add('flash-hi');setTimeout(()=>target.classList.remove('flash-hi'),1400)}
        return;
      }
      const b=e.target.closest('[data-tab]');if(!b)return;
      openTab(b.dataset.tab);
    });
    document.addEventListener('keydown',e=>{
      if(['INPUT','TEXTAREA'].includes(document.activeElement.tagName))return;
      if(activeTab==='quiz'){
        if(e.key==='ArrowRight'){qi++;renderQuiz()}
        else if(e.key==='ArrowLeft'){qi--;renderQuiz()}
        else if(/^[1-4]$/.test(e.key)){const opt=document.querySelector(`[data-opt="${Number(e.key)-1}"]`);if(opt&&!opt.disabled)opt.click()}
      }else if(activeTab==='cards'){
        if(e.code==='Space'){e.preventDefault();const fl=$('#flash');if(fl)fl.classList.toggle('flipped')}
        else if(e.key==='ArrowRight'){ci++;renderCards()}
        else if(e.key==='ArrowLeft'){ci--;renderCards()}
        else if(e.key==='1'){const b=document.querySelector('[data-rate="again"]');if(b)b.click()}
        else if(e.key==='2'){const b=document.querySelector('[data-rate="good"]');if(b)b.click()}
        else if(e.key==='3'){const b=document.querySelector('[data-rate="mastered"]');if(b)b.click()}
      }
    });
    $('#search').addEventListener('input',e=>{
      const q=e.target.value.trim().toLowerCase();let shown=0,total=0;
      document.querySelectorAll('.searchable').forEach(x=>{
        total++;const ok=!q||x.textContent.toLowerCase().includes(q);
        x.style.display=ok?'':'none';if(ok)shown++;
      });
      $('#match-badge').textContent=q?`${shown}/${total} matched`:'';
    });
    const saved=store.get('sa-theme','');if(saved)document.documentElement.dataset.theme=saved;
    $('#theme').onclick=()=>{const v=document.documentElement.dataset.theme==='dark'?'light':'dark';document.documentElement.dataset.theme=v;store.set('sa-theme',v)};
    $('#download').onclick=()=>{const b=new Blob([JSON.stringify(p,null,2)],{type:'application/json'}),a=document.createElement('a');a.href=URL.createObjectURL(b);a.download=(p.title||'study-pack').toLowerCase().replace(/[^a-z0-9]+/g,'-')+'.json';a.click();URL.revokeObjectURL(a.href)};
  })();
  </script>
</body>
</html>'''
