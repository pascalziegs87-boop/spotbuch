(function(){
 const chain=o=>new Proxy(o,{get(t,k){if(k in t)return t[k];return ()=>p}});let p;
 function layer(){const l={_on:{},addTo(m){(m._layers||(m._layers=[])).push(l);return l},on(e,f){l._on[e]=f;return l},setLatLng(){return l},clearLayers(){l._layers=[];return l},_layers:[]};return l}
 window.L={map(){const m={_layers:[],_on:{},c:{lat:51.2,lng:7.6},z:12,setView(c,z){m.c={lat:c[0],lng:c[1]};m.z=z;return m},attributionControl:{setPrefix(){return{setPosition(){}}}},on(e,f){m._on[e]=f;return m},getCenter(){return m.c},getZoom(){return m.z},flyTo(c){m.c={lat:c[0],lng:c[1]}},panTo(){},panBy(){},latLngToContainerPoint(){return{x:100,y:500}},fitBounds(){},removeLayer(){},getContainer(){return document.getElementById("map")}};window.__map=m;return m},
  imageOverlay(){const l=layer();l.setOpacity=()=>l;l.once=()=>l;return l},
  tileLayer:Object.assign(function(){return layer()},{wms(){const l=layer();l.setOpacity=()=>l;return l}}),layerGroup(){const g=layer();window.__groups=(window.__groups||[]);window.__groups.push(g);g.addLayer=x=>g._layers.push(x);return g},
  marker(ll,o){const l=layer();l.ll=ll;l.o=o;const add=l.addTo;l.addTo=g=>{(g._layers||(g._layers=[])).push(l);return l};return l},divIcon(o){return o},circleMarker(ll,o){const l=layer();l.addTo=g=>{g._layers.push(l);return l};return l},polyline(pts,o){const l=layer();l.pts=pts;l.o=o;l.addTo=g=>{g._layers.push(l);return l};return l}};
})();
