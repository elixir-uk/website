// Page: about (_about.scss). "How the Node works": as the reader scrolls past five steps, the picture beside them
// changes – photos of people gather into the member map, the members link up, flow through a funnel of communities and
// projects into services and knowledge, and join ELIXIR across Europe, with arrows travelling out and back.
// Also: the opening photos drift at different speeds and the vision's photo strip slides sideways.
// Everything that moves is a transform or an opacity, updated only when the page scrolls; nothing moves for people who
// ask for reduced motion. Measurements are divided by the large-screen zoom (_global.scss).
const fn = document.querySelector("[data-story]");
const still = matchMedia("(prefers-reduced-motion: reduce)").matches;
if (fn) {
 const stage = fn.querySelector(".fn__stage"), net = fn.querySelector(".fn__l3 svg");
 const Z=()=>parseFloat(getComputedStyle(document.documentElement).zoom)||1;
 const NS="http://www.w3.org/2000/svg", SR=()=>{const r=stage.getBoundingClientRect(),z=Z();return {left:r.left,top:r.top,width:r.width/z,height:r.height/z}};
 // photo collapse targets
 const st0=SR(); fn.querySelectorAll(".fn-ph").forEach(f=>{const r=f.getBoundingClientRect();f.style.setProperty("--tx",(st0.left+st0.width/2-(r.left+r.width/2))+"px");f.style.setProperty("--ty",(st0.top+st0.height/2-(r.top+r.height/2))+"px")});
 // map: positions of members, and a mesh to the nearest neighbours (distributed, not centralised)
 const map=fn.querySelector(".fn-uk"), mdots=[...map.querySelectorAll(".ukmap__dot")], par=mdots[0].parentNode, inv=par.getScreenCTM().inverse();
 const pts=mdots.map(d=>{const r=d.getBoundingClientRect();const p=new DOMPoint(r.left+r.width/2,r.top+r.height/2);const c=d.querySelector("circle")||d;return {sx:p.x-st0.left,sy:p.y-st0.top,m:{x:+c.getAttribute("cx"),y:+c.getAttribute("cy")}}});
 const mesh=document.createElementNS(NS,"g");mesh.setAttribute("class","fn-mesh");
 const P=pts.map(p=>p.m), D=(i,j)=>Math.hypot(P[i].x-P[j].x,P[i].y-P[j].y), E=new Set(), add=(i,j)=>E.add(i<j?i+"-"+j:j+"-"+i);
 P.forEach((_,i)=>P.map((_,j)=>j).filter(j=>j!==i).sort((x,y)=>D(i,x)-D(i,y)).slice(0,3).forEach(j=>add(i,j)));
 const inT=new Set([0]); while(inT.size<P.length){let best=null;inT.forEach(i=>P.forEach((_,j)=>{if(!inT.has(j)&&(!best||D(i,j)<best[2]))best=[i,j,D(i,j)]}));add(best[0],best[1]);inT.add(best[1])}
 [...E].forEach((k,n)=>{const [i,j]=k.split("-").map(Number),A=P[i],B=P[j];const l=document.createElementNS(NS,"line");l.setAttribute("x1",A.x);l.setAttribute("y1",A.y);l.setAttribute("x2",B.x);l.setAttribute("y2",B.y);l.style.setProperty("--len",Math.ceil(D(i,j)));l.style.setProperty("--d",n);mesh.append(l)});
 par.insertBefore(mesh,mdots[0]);
 // matrix: an organic funnel, members -> communities and projects -> services and knowledge
 const l2=fn.querySelector(".fn__l2"), l2r=l2.getBoundingClientRect(), z0=Z(), ox=(l2r.left-st0.left)/z0, oy=(l2r.top-st0.top)/z0, W=l2r.width/z0, H=l2r.height/z0; let seed=7; const rnd=()=>{seed=(seed*16807)%2147483647;return seed/2147483647};
 const mx=pts.map((p,i)=>{const t=i/(pts.length-1);const x=W*(0.08+0.84*t+ (rnd()-.5)*0.05);const spread=H*(0.62-0.38*t);return {x,y:H*0.55+(rnd()-.5)*spread,z:t<.34?0:t<.67?1:2}});
 const mxs=fn.querySelector(".fn-mx"); mx.forEach((a,i)=>{const nb=mx.map((b,j)=>[j,b]).filter(([j,b])=>b.x>a.x).sort((p,q)=>Math.hypot(p[1].x-a.x,p[1].y-a.y)-Math.hypot(q[1].x-a.x,q[1].y-a.y)).slice(0,2);nb.forEach(([j,b])=>{const pa=document.createElementNS(NS,"path");const cx=(a.x+b.x)/2;pa.setAttribute("d",`M${a.x},${a.y} C${cx},${a.y} ${cx},${b.y} ${b.x},${b.y}`);mxs.append(pa)})});
 // where the UK Node sits in the European network (measured without the layer's zoom)
 const l3=fn.querySelector(".fn__l3"); l3.style.transform="none"; const uk=net.querySelector(".d-node.uk").getBoundingClientRect(); l3.style.transform=""; const ukx=(uk.left+uk.width/2-st0.left)/Z(), uky=(uk.top+uk.height/2-st0.top)/Z();
 // the dots that travel between stages
 const box=fn.querySelector(".fn-dots"); const dots=pts.map((p,i)=>{const d=document.createElement("span");d.className="fn-dot z"+mx[i].z;d.style.setProperty("--d",i);box.append(d);return d});
 const live=()=>{const sr=SR();return mdots.map(d=>{const c=d.querySelector("circle")||d;const r=c.getBoundingClientRect();const z=Z();return [(r.left+r.width/2-sr.left)/z,(r.top+r.height/2-sr.top)/z]})};
 const place=s=>{const lp=live(); dots.forEach((d,i)=>{let x=lp[i][0],y=lp[i][1],op=s>=1?1:0,sc=1;
   if(s===2){x=ox+mx[i].x;y=oy+mx[i].y}
   if(s>=3){x=ukx;y=uky;op=0;sc=.2}
   d.style.setProperty("--x",x+"px");d.style.setProperty("--y",y+"px");d.style.setProperty("--op",op);d.style.setProperty("--sc",sc)})};
 place(0); addEventListener("resize",()=>place(last));
 // arrows that travel along the network, outwards and back
 const ag=document.createElementNS(NS,"g");ag.setAttribute("class","fn-arrows");
 [...net.querySelectorAll(".d-coord, .d-uk-link")].forEach((l,i)=>{const x1=l.getAttribute("x1"),y1=l.getAttribute("y1"),x2=l.getAttribute("x2"),y2=l.getAttribute("y2");
   [["",`M${x2},${y2} L${x1},${y1}`],["back",`M${x1},${y1} L${x2},${y2}`]].forEach(([c,path],k)=>{const a=document.createElementNS(NS,"path");a.setAttribute("d","M-4,-3 L4,0 L-4,3 Z");a.setAttribute("class","fn-arrow "+c);const m=document.createElementNS(NS,"animateMotion");m.setAttribute("dur",(2.4+(i%5)*.3)+"s");m.setAttribute("repeatCount","indefinite");m.setAttribute("rotate","auto");m.setAttribute("path",path);m.setAttribute("begin",(-(i*.37+k*1.2))+"s");a.append(m);ag.append(a)})});
 net.append(ag);
 // scroll
 const steps=[...fn.querySelectorAll(".fn__step")], rail=[...fn.querySelectorAll(".fn__rail li")]; const done=new Set(); let last=-1;
 const sp=[...document.querySelectorAll("[data-speed]")],strip=document.querySelector("[data-strip]");
 const t=()=>{const vh=innerHeight;
  if(!still){sp.forEach(e=>{e.style.transform=`translate3d(0,${-scrollY*e.dataset.speed}px,0)`});
  if(strip){const r=strip.getBoundingClientRect();strip.style.transform=`translate3d(${-(vh-r.top)*0.4+120}px,0,0)`}}
  fn.classList.toggle("is-in",steps[0].getBoundingClientRect().top<vh*0.8);
  let cur=steps[0];steps.forEach(x=>{if(x.getBoundingClientRect().top<vh*0.55)cur=x});
  steps.forEach((x,i)=>{x.classList.toggle("on",x===cur);rail[i]?.classList.toggle("on",x===cur)});
  const s=+cur.dataset.s; if(s!==last){last=s;fn.dataset.s=s;place(s)}
  if(!still&&!done.has(cur)){done.add(cur);cur.querySelectorAll("[data-n]").forEach(b=>{const N=+b.dataset.n;let k=0;const f=()=>{k=Math.min(N,k+Math.ceil(N/28));b.textContent=k;if(k<N)requestAnimationFrame(f)};f()})}
  };
 let queued=false; const tick=()=>{if(queued)return;queued=true;requestAnimationFrame(()=>{queued=false;t()})};
 addEventListener("scroll",tick,{passive:true}); addEventListener("resize",tick); t();

}
