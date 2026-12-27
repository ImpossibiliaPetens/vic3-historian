const fs=require('fs');const el=()=>({textContent:'',innerHTML:'',clientWidth:500,addEventListener(){}});const E0={};global.document={getElementById:i=>E0[i]??=el(),addEventListener(){},querySelector:el,querySelectorAll:()=>[],body:el()};global.addEventListener=()=>{};
let s=fs.readFileSync('x6.js','utf8').trim().slice(0,-1)+`
let bad=[],n=0,br=0,hld=0;const num=x=>parseFloat(x.replace(/<[^>]+>/g,'').replace(/[,£% ]/g,''));
for(let i=0;i<4000;i++){const r=R();if(r<.5)year();else if(r<.6){const k=known;flood();/决口/.test(say)?br++:hld++}else if(r<.7)fu=R()*4|0;else if(r<.8)me=R()*3|0;else if(r<.85&&!big&&cap<100)big=1;else if(r<.9){known=1;gr*=.6;Q=D}draw();
for(const k in B){const h=B[k](k=='gd'?goods()[0][0]:k=='job'?3:k=='me'||k=='fu'?R()*3|0:0);n++;if(/NaN|undefined|Infinity/.test(h))bad.push([k,h]);if(['dike','cost','thr','emp0'].includes(k)){const j=h.indexOf('<div class="eq">'),rs=[...h.slice(0,j).matchAll(/<span class="[^"]*">(.*?)<\\/span><\\/div>/g)].map(m=>num(m[1])),e=num(h.slice(j).match(/<\\/span><span>(.*?)<\\/span>/)[1]),t=rs.reduce((a,b)=>a+b,0);if(Math.abs(t-e)>.35)bad.push([k,t,e,h])}}
if(D>cap+1e-6||D<0||Q<D-1e-6)bad.push(['dq',D,Q,cap])}
console.log(n,'坏',bad.length,JSON.stringify(bad.slice(0,3)),'决',br,'守',hld);}`;(0,eval)(s);
