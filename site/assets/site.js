'use strict';
const dialog=document.getElementById('image-dialog');let opener;
if(dialog){document.querySelectorAll('[data-image]').forEach(button=>button.addEventListener('click',()=>{opener=button;document.getElementById('dialog-image').src=button.dataset.image;document.getElementById('dialog-image').alt=button.querySelector('img').alt;document.getElementById('dialog-title').textContent=button.dataset.title;dialog.showModal();document.getElementById('close-dialog').focus();}));document.getElementById('close-dialog').addEventListener('click',()=>dialog.close());dialog.addEventListener('close',()=>opener?.focus());}
// The mobile site menu and article contents are independent disclosures.
const menuButton=document.getElementById('site-menu-toggle');
const siteNav=document.getElementById('publication-nav');
const header=document.querySelector('header');
const mobileMenu=matchMedia('(max-width:767px)');
function syncHeaderHeight(){if(header)document.documentElement.style.setProperty('--header-height',header.getBoundingClientRect().height+'px');}
function closeContents(restoreFocus=false){const c=document.querySelector('.toc');if(!c)return;c.classList.remove('is-open');const b=c.querySelector('.toc-toggle');b.setAttribute('aria-expanded','false');if(restoreFocus)b.focus();}
function setMenu(open,restoreFocus=false){
 if(!menuButton||!siteNav)return;
 const expanded=mobileMenu.matches&&open;
 menuButton.setAttribute('aria-expanded',String(expanded));
 siteNav.classList.toggle('is-open',expanded);
 siteNav.hidden=mobileMenu.matches&&!expanded;
 syncHeaderHeight();
 if(restoreFocus)menuButton.focus();
}
if(menuButton&&siteNav){
 menuButton.addEventListener('click',()=>{closeContents();setMenu(menuButton.getAttribute('aria-expanded')!=='true');});
 siteNav.addEventListener('click',event=>{if(event.target.closest('a'))setMenu(false);});
 header.addEventListener('keydown',event=>{if(event.key==='Escape'&&menuButton.getAttribute('aria-expanded')==='true'){event.preventDefault();setMenu(false,true);}});
 header.addEventListener('focusout',event=>{if(event.relatedTarget&&!header.contains(event.relatedTarget))setMenu(false);});
 document.addEventListener('click',event=>{if(!header.contains(event.target))setMenu(false);});
 mobileMenu.addEventListener('change',()=>{const wasInside=siteNav.contains(document.activeElement);setMenu(false);if(mobileMenu.matches&&wasInside)menuButton.focus();else if(!mobileMenu.matches&&document.activeElement===menuButton)header.querySelector('.brand').focus();});
 setMenu(false);
}
// Heading-driven contents and scroll position; native fragments preserve history.
const toc=document.querySelector('.toc');
if(toc){
 const toggle=toc.querySelector('.toc-toggle');
 toggle.addEventListener('click',()=>{setMenu(false);const open=toggle.getAttribute('aria-expanded')!=='true';toggle.setAttribute('aria-expanded',String(open));toc.classList.toggle('is-open',open);});
 toc.addEventListener('keydown',event=>{if(event.key==='Escape'&&toc.classList.contains('is-open')){event.preventDefault();closeContents(true);}});
 const links=[...toc.querySelectorAll('[data-toc]')];
 const targets=links.map(a=>document.getElementById(a.dataset.toc));
 let queued=false;
 function update(){queued=false;let active=0;const headerHeight=document.querySelector('header').getBoundingClientRect().height;const line=headerHeight+(innerWidth<1100?85:38);targets.forEach((el,i)=>{if(el&&el.getBoundingClientRect().top<=line)active=i;});const anchored=targets.findIndex(el=>el?.id===decodeURIComponent(location.hash.slice(1)));if(anchored>=0){const top=targets[anchored].getBoundingClientRect().top;if(top>=0&&top<=line&&Math.abs(top-targets[active].getBoundingClientRect().top)<3)active=anchored;}links.forEach((a,i)=>{a.classList.toggle('active',i===active);if(i===active)a.setAttribute('aria-current','location');else a.removeAttribute('aria-current');});}
 function request(){if(!queued){queued=true;requestAnimationFrame(update);}}
 addEventListener('scroll',request,{passive:true});addEventListener('resize',request);addEventListener('hashchange',request);addEventListener('pageshow',request);addEventListener('popstate',request);
 links.forEach(a=>a.addEventListener('click',()=>{toc.classList.remove('is-open');toggle.setAttribute('aria-expanded','false');if(innerWidth<1100){const target=document.getElementById(a.dataset.toc);setTimeout(()=>{target.tabIndex=-1;target.focus({preventScroll:true});},0);}request();}));update();
}
const publicationHeader=document.querySelector('header');
if(publicationHeader){const resizeHeader=()=>document.documentElement.style.setProperty('--header-height',publicationHeader.getBoundingClientRect().height+'px');new ResizeObserver(resizeHeader).observe(publicationHeader);resizeHeader();}
// Read-only review instrumentation: font readiness is observable without page overlays.
if(document.fonts){document.fonts.ready.then(()=>{const text='Retail Purchasing & Promotion Analytics';const canvas=document.createElement('canvas');const ctx=canvas.getContext('2d');ctx.font='18px "Source Sans 3"';const intended=ctx.measureText(text).width;ctx.font='18px Arial';const fallback=ctx.measureText(text).width;document.documentElement.dataset.fontVerification=JSON.stringify({family:getComputedStyle(document.body).fontFamily,loaded:document.fonts.check('400 18px "Source Sans 3"'),faces:[...document.fonts].map(f=>({family:f.family,status:f.status})),intendedTextWidth:intended,arialTextWidth:fallback});});}
