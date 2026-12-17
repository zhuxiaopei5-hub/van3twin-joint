from stats import *
o=Path('output')
d=read(o/'pairs.csv')
z={(int(a['K']),int(a['route']),a['contrast']):a for a in read(o/'deltas.csv')}
def s(k,f,r=0,ci=False):
 x=z[k,r,f];v='%+.4f'%float(x['delta'])
 return v+(' [%+.4f, %+.4f]'%(float(x['lo']),float(x['hi'])) if ci else '')
def table(body):
 return '\n'.join('| '+' | '.join(map(str,a))+' |' for a in [body[0],['---']+['---:']*(len(body[0])-1),*body[1:]])
ks=[16,32]
a=[['相对原始 PROB 的吞吐变化（Mbps）','K=16，95% 区间','K=32，95% 区间']]
for f,lab in [('D-P','原始 DIST'),('T-P','保留 PROB 站序，换共同目标的触发时刻'),('Tfirst-P','保留 PROB 站序，换首次分流的触发时刻'),('S-P','保留原触发时刻，按 DIST 插入中间站，冲突保留原计划'),('Sfirst-P','原时刻按 DIST 依次换站，末尾补回共同终点'),('next-P','严格固定原时刻与次数，只替换下一跳，可能停在中间站'),('Dtrack-D','完整 DIST 日程用 PROB 跟踪器，相对原始 DIST')]:
 a.append([lab,*[s(k,f,ci=True) for k in ks]])
a[0][0]='实际跟踪器下的干预增量，除末行外均相对 PROB（Mbps）'
b=[['几何波束下的离线对照（Mbps）','K=16，95% 区间','K=32，95% 区间']]
for f,lab in [('opt_time-geoP','保留站序，只优化触发时刻'),('opt_target-geoP','保留触发时刻，只优化选站'),('joint-geoP','联合优化，切换数不超过 PROB'),('joint_exact-geoP','联合优化，末站与次数均固定为 PROB'),('joint_Dcap-geoP','联合优化，放宽至 DIST 的切换数'),('opt_time-geoD','保留 PROB 站序优化时机，相对几何 DIST')]:
 b.append([lab,*[s(k,f,ci=True) for k in ks]])
c=[['路线','K','DIST − PROB','共同目标时刻','首次分流时刻','插入中间站','几何最优时机','几何最优选站']]
for r in range(1,7):
 for k in ks:c.append(['R'+str(r),k,*[s(k,f,r) for f in ['D-P','T-P','Tfirst-P','S-P','opt_time-geoP','opt_target-geoP']]])
e=[['路线','K','实际插站组数','可行组平均收益','其中中断节省','其中解码节省']]
for r in [2,5,6]:
 for k in ks:
  sub=[x for x in d if int(x['K'])==k and int(x['route'])==r and not int(x['blocked'])]
  e.append([f'R{r}',k,len(sub),*['%+.4f'%((num(sub,'S'+f)-num(sub,'P'+f)).mean()*(1 if not f else -1)) if sub else '无' for f in ['','_gap','_crc']]])
print(*map(table,[a,b,c,e]),sep='\n\n')
(o/'tables.md').write_text('\n\n'.join(map(table,[a,b,c,e]))+'\n')
for k in ks:
 sel=[x for x in d if int(x['K'])==k]
 for f in ['P','D','Tfirst','geo_P','opt_time','opt_target','joint']:
  print(k,f,num(sel,f).mean())
 print('n opt same as joint',sum(abs(num(sel,'opt_time')-num(sel,'joint'))<1e-6))
 print('Tfirst-D',s(k,'Tfirst-D',ci=True))
 print('actual Tfirst-P',s(k,'Tfirst-P'),'geo',s(k,'geo_Tfirst-P'))
 print('geo T-P',s(k,'geo_T-P'))
print('done')
