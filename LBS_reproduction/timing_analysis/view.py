from stats import *
import json
o=Path('output')
sweep=read(o/'sweep.csv')
rates=read(o/'summary.csv')
delta={(int(x['K']),int(x['route']),x['contrast']):float(x['delta']) for x in read(o/'deltas.csv')}
db={}
for k in (16,32):
 db[k]=[]
 for r in range(1,7):
  item=[a for a in rates if int(a['K'])==k and int(a['route'])==r][0]
  def gain(f):return delta[k,r,f]
  z=[round(float(a['gain']),6) for a in sweep if int(a['K'])==k and int(a['route'])==r]
  db[k].append(dict(shift=z,row=[round(v,6) for v in [-gain('D-P'),gain('T-P'),gain('S-P'),gain('Tfirst-P'),gain('Sfirst-P'),gain('opt_time-geoP'),gain('opt_target-geoP'),gain('joint-geoP')]]))
html="""<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>宝安六路线｜切换时机与选站</title>
<style>
*{box-sizing:border-box}body{max-width:1050px;margin:auto;padding:22px;color:#18334b;font:16px/1.6 system-ui,sans-serif;background:#f8fafb}
h1{font-size:26px;margin:6px 0}h2{font-size:19px;margin:0} small,p{color:#50667a}p{margin:7px 0 13px}
section{margin:18px 0;padding:18px;background:white;border:1px solid #d7e1e5;border-radius:10px}button,select{font:inherit;background:#edf3f5;color:#19334c;border:0;border-radius:5px;padding:4px 14px;cursor:pointer}
button[aria-pressed=true]{color:white;background:#00766d}table{border-collapse:collapse;width:100%;font-variant-numeric:tabular-nums;white-space:nowrap}th,td{padding:7px;text-align:center;border-bottom:1px solid #dbe5eb}th{font-size:14px}td{font-size:15px}tr.active{background:#e8f5f4}td.good{color:#00665b}td.bad{color:#aa421f}input{width:100%;accent-color:#00766d}b{color:#00766d}svg{display:block;width:100%;font:14px system-ui,sans-serif}
</style><small>LBS　/　深圳宝安　/　每路 20 组配对　/　Mbps</small>
<h1>保留同一站序，改变切换时刻会怎样？</h1>
<div>确认门槛　<button id="a" onclick="setK(16)">K = 16</button> <button id="b" onclick="setK(32)">K = 32</button></div>
<section><h2>六路线对照</h2><p>首列是原始吞吐差。其余各列为相对 PROB 的增量，绿色表示改善。选择路线查看下方曲线。</p>
<div style="overflow-x:auto"><table><thead><tr><th>路线</th><th>P − D</th><th>共同站时刻</th><th>插中间站</th><th>首次分流时刻</th><th>补终点</th><th>最优时刻</th><th>最优选站</th><th>联合最优</th></tr></thead><tbody id="rows"></tbody></table></div>
<p><small>共同站时刻取 DIST 接入同一目标站的触发时刻。插中间站只加 DIST 额外的一跳，发生冲突时保持原计划。首次分流时刻取 DIST 的前 N 次触发，N 为 PROB 的切换数。补终点在原时刻依序换成 DIST 目标，再按 DIST 末次时刻切至终点。</small></p>
<small>最右三列在共同几何波束下使用未来信道。分别限制为原站序、原时刻、切换数不多于 PROB。它们是离线分析值。</small></section>
<section><h2 id="label"></h2><p id="caption"></p>
<svg id="plot" viewBox="0 0 920 286"></svg>
<input aria-label="移动最后一次切换" type="range" min="-150" max="150" value="0" oninput="redraw()" id="move">
<div style="display:flex;justify-content:space-between"><small>提前 3 秒</small><button onclick="el('move').value=0;redraw()">恢复原时刻</button><small>延后 3 秒</small></div>
<p>每次移动 20 ms，显示 20 组的平均增量。原站序、其余切换、开销抽样均不变，收发波束采用几何方向。各路线纵轴随数据变化。仅用于诊断，未验证在线收益。</p></section>
<script>
const db=__DATA__,el=id=>document.getElementById(id),fmt=v=>(v>0?'+':'')+v.toFixed(4);
let k=16,r=4;
function setK(n){k=n;el('a').setAttribute('aria-pressed',k==16);el('b').setAttribute('aria-pressed',k==32);redraw()}
function redraw(){
 el('rows').innerHTML=db[k].map((a,i)=>'<tr class="'+(r==i?'active':'')+'"><td><button onclick="r='+i+';redraw()">R'+(1+i)+'</button></td>'+a.row.map(v=>'<td class="'+(v>0?'good':v<0?'bad':'')+'">'+fmt(v)+'</td>').join('')+'</tr>').join('');
 const s=db[k][r].shift,j=150+Number(el('move').value),top=Math.max(.05,...s),bot=Math.min(-.05,...s),X=i=>80+800*i/300,Y=v=>20+222*(top-v)/(top-bot);
 el('label').textContent='R'+(1+r)+'　最后一次切换的时机扫描';
 el('caption').innerHTML='相对原时刻移动 <b>'+((j-150)*.02).toFixed(2)+' 秒</b>，相对原计划的吞吐变化为 <b>'+fmt(s[j])+' Mbps</b>。';
 let m='';
 for(let v of [top,0,bot])m+='<path d="M80 '+Y(v)+'H880" stroke="'+(v==0?'#889ca8':'#dae4ea')+'"/><text x="70" y="'+(Y(v)+4)+'" text-anchor="end">'+v.toFixed(3)+'</text>';
 for(let i=0;i<=300;i+=50)m+='<text x="'+X(i)+'" y="270" text-anchor="middle">'+((i-150)/50)+' s</text>';
 m+='<path d="M480 20V242" stroke="#91a4b1" stroke-dasharray="5 4"/><polyline points="'+s.map((v,i)=>X(i)+','+Y(v)).join(' ')+'" fill="none" stroke="#00766d" stroke-width="2.2"/><path d="M'+X(j)+' 20V242" stroke="#b45124"/><circle cx="'+X(j)+'" cy="'+Y(s[j])+'" r="5" fill="#b45124"/>';
 el('plot').innerHTML=m;
}
setK(16);
</script></html>"""
(o/'routes.html').write_text(html.replace('__DATA__',json.dumps(db)))
