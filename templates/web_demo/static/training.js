// Only the dual-version server advertises this manifest. V2 and V3-only servers
// continue to use the same paths and don't probe additional endpoints.
const marker=globalThis.document?.querySelector('meta[name=shelf-versions]');
const info=marker ? await fetch(marker.content,{cache:'no-store'}).then(r=>r.ok?r.json():null).catch(()=>null) : null;
export const dual=!!info?.versions?.includes('v31');
const wanted=new URLSearchParams(globalThis.location?.search).get('training');
export let version=dual && (wanted==='v31'||(wanted!=='v3' && info.default==='v31'))?'v31':'v3';
export const label=()=>version==='v31'?'V3.1':'V3';
export const api=(path,v=version)=>(v==='v31'?'/v31':'')+path;

export function chooseVersion(change,onError) {
  if(!dual)return;
  const tray=document.getElementById('versions');
  tray.hidden=false;
  document.documentElement.classList.add('versions-ready');
  const buttons=[...tray.querySelectorAll('button')];
  function reflect(){
    for(const button of buttons)button.setAttribute('aria-pressed',String(button.dataset.version===version));
  }
  reflect();
  for(const btn of buttons)btn.onclick=async()=>{
    const next=btn.dataset.version;
    if(next===version)return;
    tray.setAttribute('aria-busy','true');
    buttons.forEach(b=>b.disabled=true);
    try{
      const res=await fetch(api('/api/model',next),{cache:'no-store'});
      if(!res.ok)throw new Error();
      const conf=await res.json();
      if(conf.dataset!=='policenta_void_3class_v3'||(next==='v31')!==(conf.training_version==='V3.1'))throw new Error();
      const u=new URL(location.href);
      u.searchParams.set('training',next);
      version=next;
      history.replaceState(history.state,'',u);
      reflect();
      change(conf);
    }catch{
      onError('Chưa thể mở phiên bản này. Kiểm tra kết nối và thử lại.');
    }finally{
      tray.removeAttribute('aria-busy');
      buttons.forEach(b=>b.disabled=false);
    }
  };
}
