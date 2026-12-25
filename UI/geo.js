'use strict';
const PI=Math.PI, AXIS=6378245.0, EE=0.00669342162296594323;
let rawGaode=false;
const bands=new Map()
for(const shape of conversionAreas)for(const ring of shape){
 for(let i=1;i<ring.length;i++){
  const [[x,y],[u,v]]=[ring[i-1],ring[i]]
  for(let k=Math.floor(Math.min(y,v)*10);k<=Math.floor(Math.max(y,v)*10);k++){
   if(!bands.has(k))bands.set(k,[])
   bands.get(k).push([x,y,u,v])
  }
 }
}
function outOfChina(lat,lng){
 if(rawGaode)return true;
 let inside=false
 for(const [x,y,u,v] of bands.get(Math.floor(lat*10))||[])
  if((y>lat)!==(v>lat)&&lng<(u-x)*(lat-y)/(v-y)+x)inside=!inside;
 return !inside
}
function tLat(x,y){let r=-100+2*x+3*y+0.2*y*y+0.1*x*y+0.2*Math.sqrt(Math.abs(x));
  r+=(20*Math.sin(6*x*PI)+20*Math.sin(2*x*PI))*2/3;
  r+=(20*Math.sin(y*PI)+40*Math.sin(y/3*PI))*2/3;
  r+=(160*Math.sin(y/12*PI)+320*Math.sin(y*PI/30))*2/3;return r;}
function tLng(x,y){let r=300+x+2*y+0.1*x*x+0.1*x*y+0.1*Math.sqrt(Math.abs(x));
  r+=(20*Math.sin(6*x*PI)+20*Math.sin(2*x*PI))*2/3;
  r+=(20*Math.sin(x*PI)+40*Math.sin(x/3*PI))*2/3;
  r+=(150*Math.sin(x/12*PI)+300*Math.sin(x/30*PI))*2/3;return r;}
function wgs2gcj(lat,lng){
  if(outOfChina(lat,lng))return [lat,lng];
  let dLat=tLat(lng-105,lat-35), dLng=tLng(lng-105,lat-35);
  const rad=lat/180*PI; let m=Math.sin(rad); m=1-EE*m*m; const sm=Math.sqrt(m);
  dLat=(dLat*180)/((AXIS*(1-EE))/(m*sm)*PI);
  dLng=(dLng*180)/(AXIS/sm*Math.cos(rad)*PI);
  return [lat+dLat,lng+dLng];
}
function gcj2wgs(lat,lng){
  if(outOfChina(lat,lng))return [lat,lng];
  let wlat=lat,wlng=lng;
  for(let i=0;i<3;i++){const g=wgs2gcj(wlat,wlng);wlat+=lat-g[0];wlng+=lng-g[1];}
  return [wlat,wlng];
}
function hav(a,b,c,d){const R=6371000,p1=a*PI/180,p2=c*PI/180;
  const dp=p2-p1,dl=(d-b)*PI/180;
  const h=Math.sin(dp/2)**2+Math.cos(p1)*Math.cos(p2)*Math.sin(dl/2)**2;
  return 2*R*Math.asin(Math.min(1,Math.sqrt(h)));}

