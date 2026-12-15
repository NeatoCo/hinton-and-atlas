import {readFileSync,writeFileSync,mkdirSync,rmSync} from 'node:fs';
import {join} from 'node:path';
import assert from 'node:assert/strict';
const root=new URL('../',import.meta.url);
const catalog=JSON.parse(readFileSync(new URL('catalog/books.json',root),'utf8'));
const template=readFileSync(new URL('index.html',root),'utf8');
const out=new URL('dist/',root);
const esc=v=>String(v??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const safeSlug=s=>typeof s==='string'&&/^[a-z0-9]+(?:-[a-z0-9]+)*$/.test(s);
const money=n=>typeof n==='number'&&Number.isFinite(n)?'$'+n.toFixed(2):'To be announced';
const books=catalog.books;
const cats=catalog.categories;
assert(books.length>0,'Empty catalog');
assert(new Set(books.map(b=>b.slug)).size===books.length,'Duplicate URL');
assert(books.every(b=>safeSlug(b.slug)&&Array.isArray(b.category_ids)),'Invalid product route');
assert(cats.every(c=>safeSlug(c.slug)),'Invalid collection route');
const url=b=>'/books/'+b.slug+'/';
const col=c=>'/collections/'+c.slug+'/';
const title=b=>b.cover_headline||b.title;
const vol=b=>b.volume_number?('VOL. '+String(b.volume_number).padStart(2,'0')):'HINTON & ATLAS';
const subtitle=b=>b.cover_subhead||b.subtitle||'An illustrated collection';
const color=b=>b.audience==='Junior'?'junior':'adult';
const price=(b,format)=>money(b.editions.find(e=>e.format===format)?.list_price_usd);
const art=b=>'<div class="art '+color(b)+'" aria-label="Typographic concept, not final cover"><span>'+esc(b.series_name||'HINTON & ATLAS')+'</span><strong>'+esc(title(b))+'</strong><span class="cover-rule"></span><span>'+esc(subtitle(b))+'</span><span>'+esc(vol(b))+' · COVER CONCEPT</span></div>';
const item=b=>'<article class="item" data-kind="'+esc(b.category_ids.join(' '))+'" data-audience="'+esc(b.audience||'Other')+'" data-search="'+esc([b.title,b.location?.city,b.location?.region,b.audience,b.series_name].filter(Boolean).join(' ').toLowerCase())+'"><a class="book-link" href="'+url(b)+'">'+art(b)+'<small>'+esc(b.audience||'Collection')+' · '+esc(vol(b))+'</small><h3>'+esc(title(b))+'</h3><span class="book-status">Coming soon</span></a></article>';
const categoryLinks='<div class="collection-links">'+cats.map(c=>'<a href="'+col(c)+'">'+esc(c.name)+' <span>'+books.filter(b=>b.category_ids.includes(c.id)).length+' titles</span></a>').join('')+'</div>';
const filters='<div class="browse-controls"><label for="book-search">Search the library</label><input id="book-search" type="search" placeholder="City, state, or collection" autocomplete="off"><div class="filters" aria-label="Audience"><button type="button" data-audience-filter="all" aria-pressed="true">All editions</button><button type="button" data-audience-filter="Adult" aria-pressed="false">Adult</button><button type="button" data-audience-filter="Junior" aria-pressed="false">Junior</button></div><p id="result-count" role="status" aria-live="polite"></p></div>';
const listing=(list)=>filters+'<div class="grid" id="book-grid">'+list.map(item).join('')+'</div><p id="no-results" hidden>No titles match your search.</p>';
const script='<script>const search=document.getElementById("book-search");if(search){let audience="all";const cards=[...document.querySelectorAll("#book-grid .item")];const count=document.getElementById("result-count");const empty=document.getElementById("no-results");function update(){let n=0;const q=search.value.toLowerCase().trim();cards.forEach(c=>{c.hidden=!( (audience==="all"||c.dataset.audience===audience) && c.dataset.search.includes(q));if(!c.hidden)n++});count.textContent=n+" title"+(n===1?"":"s");empty.hidden=n!==0;}document.querySelectorAll("[data-audience-filter]").forEach(b=>b.addEventListener("click",()=>{audience=b.dataset.audienceFilter;document.querySelectorAll("[data-audience-filter]").forEach(x=>x.setAttribute("aria-pressed",String(x===b)));update()}));search.addEventListener("input",update);update();}</script>';
const css='<style>.book-link{display:block;text-decoration:none}.book-link:focus-visible,.collection-links a:focus-visible,.button:focus-visible{outline:3px solid #b8915c;outline-offset:4px}.book-link .art{transition:transform .16s}.book-link:hover .art{transform:translateY(-3px)}.item .art{height:auto;min-height:300px;aspect-ratio:3/4;justify-content:space-between;padding:20px 14px;border:8px solid #faf8ef;box-shadow:1px 4px 10px #263a3420}.item .art.adult,.detail .art.adult{background:#dce5d9;color:#243d39}.item .art.junior,.detail .art.junior{background:#f1dbb9;color:#493f30}.art strong{font-size:clamp(23px,2.4vw,34px);overflow-wrap:anywhere}.art span{letter-spacing:.7px}.cover-rule{display:block;width:70%;height:1px;background:currentColor;opacity:.5}.item h3{font-size:20px;margin:4px 0}.book-status{font:12px Arial,sans-serif;color:#526356}.collection-links{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:10px;margin:25px 0 40px}.collection-links a{padding:14px;border:1px solid #b8c3b8;text-decoration:none;font-size:16px}.collection-links span{display:block;font:11px Arial,sans-serif;color:#526356}.browse-controls label{display:block;font:12px Arial,sans-serif;letter-spacing:1px;text-transform:uppercase;margin-bottom:8px}.browse-controls input{width:min(100%,500px);background:#fff;color:#243d39;border:1px solid #849387;padding:14px;font:16px Arial,sans-serif}.browse-controls .filters{margin:12px 0}.browse-controls #result-count{font:13px Arial,sans-serif}.breadcrumb{font:13px Arial,sans-serif;margin:20px 0}.detail{display:grid;grid-template-columns:minmax(200px,1fr) minmax(0,1.5fr);gap:50px;align-items:start;padding:30px 0 60px}.detail .art{aspect-ratio:3/4;border:12px solid #faf8ef;display:flex;flex-direction:column;align-items:center;justify-content:space-between;padding:30px;text-align:center;max-width:420px;box-shadow:2px 6px 16px #263a3426}.detail h1{font-size:clamp(32px,5vw,57px);line-height:1.1;margin:12px 0 20px}.formats-list{border-top:1px solid #b8c3b8;margin-top:25px}.format-row{display:flex;align-items:center;justify-content:space-between;gap:12px;padding:15px 0;border-bottom:1px solid #b8c3b8}.format-row small{display:block;color:#526356}.unavailable{background:#e6e7df;color:#405146;border:1px solid #c6ccc2;padding:14px 20px;font:14px Arial,sans-serif;cursor:not-allowed;margin:20px 0}.related{margin:25px 0 50px}.related a{display:inline-block;margin:0 18px 8px 0}.empty{padding:20px;border:1px solid #b8c3b8}.item[hidden],[hidden]{display:none!important}@media(max-width:760px){.detail{grid-template-columns:1fr;gap:24px}.detail .art{width:min(100%,300px);margin:auto}.collection-links{grid-template-columns:repeat(2,minmax(0,1fr))}.item .art{min-height:240px;padding:12px 8px}.grid{gap:16px}.art span{font-size:9px}}@media(max-width:400px){.collection-links{grid-template-columns:1fr}.item .art{min-height:210px}.item h3{font-size:17px}.art strong{font-size:20px}}@media(prefers-reduced-motion:reduce){.book-link .art{transition:none}}</style>';
const base=template.replace('</head>',css+'</head>').replace('<strong>HINTON &amp; ATLAS</strong>','<a href="/" style="text-decoration:none"><strong>HINTON &amp; ATLAS</strong></a>').replace('href="#collections"','href="/#collections"').replace('href="#formats"','href="/#formats"').replace('href="#about"','href="/#about"').replace('THE CITY COLLECTION · FLORIDA</span>','THE CITY COLLECTION · COVER CONCEPT</span>');
const begin=base.indexOf('<main>'),end=base.indexOf('</main>');
assert(begin>=0&&end>begin,'Template main section missing');
const tail=base.slice(end+7).replace(/<script>[\s\S]*?<\/script>/g,'');
const head=base.slice(0,base.indexOf('<section class="hero">'));
assert(head.length>0,'Template hero missing');
const hero=base.slice(base.indexOf('<section class="hero">'),begin);
const footer=tail.slice(tail.indexOf('<footer>'));
const withTitle=(s,t)=>s.replace(/<title>[^<]*<\/title>/,'<title>'+esc(t)+' | Hinton &amp; Atlas</title>');
const page=(body,t,extra='')=>withTitle(head,t)+'<main>'+body+'</main>'+footer.replace('</body>',extra+'</body>');
const home=head+hero+'<main><section id="collections" class="section"><span class="eyebrow">The growing library</span><h2>Explore by collection</h2><p>Our city series is the first chapter of an illustrated publishing library. Browse planned titles by subject or edition.</p>'+categoryLinks+'<h2>The city collection</h2><p>Browse the forthcoming Adult and Junior series. Books are not yet available to purchase.</p>'+listing(books)+'</section></main>'+tail.replace('</body>',script+'</body>');
const save=(relative,content)=>{const path=new URL(relative,out);mkdirSync(new URL('./',path),{recursive:true});writeFileSync(path,content,'utf8');};
rmSync(out,{recursive:true,force:true});mkdirSync(out,{recursive:true});
save('index.html',home);
for(const c of cats){
 const group=books.filter(b=>b.category_ids.includes(c.id));
 save('collections/'+c.slug+'/index.html',page('<div class="breadcrumb"><a href="/#collections">All collections</a></div><h1 style="font-size:clamp(38px,6vw,66px)">'+esc(c.name)+'</h1>'+(group.length?'<p>Explore the planned titles in this collection.</p>'+listing(group):'<p class="empty">This collection is in development. No titles have been announced yet.</p>'),c.name,group.length?script:''));
}
for(const b of books){
 const sibling=books.filter(x=>x.id!==b.id&&x.location?.city&&x.location.city===b.location?.city&&x.location.region===b.location?.region);
 const formatRow=(name,detail,amount)=>'<div class="format-row"><div><strong>'+esc(name)+'</strong><small>'+esc(detail)+'</small></div><span>'+esc(amount)+'</span></div>';
 const body='<div class="breadcrumb"><a href="/#collections">All collections</a> / <a href="/collections/cities-places/">Cities &amp; Places</a> / '+esc(b.audience||'Collection')+'</div><section class="detail">'+art(b)+'<div><span class="eyebrow">'+esc(b.series_name||'Hinton & Atlas')+' · '+esc(vol(b))+'</span><h1>'+esc(b.title)+'</h1><p class="lead">'+esc(b.subtitle||subtitle(b))+'</p><p>Planned illustrated collection. Final artwork, format files and release dates are not yet approved.</p><div class="formats-list">'+formatRow('Digital download','US Letter + A4 · one purchase',price(b,'digital_letter'))+formatRow('Paperback','Planned Amazon edition',price(b,'paperback'))+formatRow('Hardcover','Planned Amazon edition',price(b,'hardcover'))+'</div><button class="unavailable" disabled>Not yet available</button><p style="font-size:13px;color:#526356">Prices are planned, not a current offer. No payment is collected.</p>'+(sibling.length?'<div class="related"><strong>Other edition:</strong> '+sibling.map(x=>'<a href="'+url(x)+'">'+esc(x.audience)+' edition</a>').join('')+'</div>':'')+'</div></section>';
 save('books/'+b.slug+'/index.html',page(body,b.title));
}
save('404.html',page('<h1 style="font-size:48px">Page not found</h1><p><a href="/#collections">Return to the library</a></p>','Page not found'));
save('robots.txt','User-agent: *\nDisallow: /\n');
assert((home.match(/class="item"/g)||[]).length===books.length,'Catalog listing count mismatch');
for(const b of books){const html=readFileSync(new URL('books/'+b.slug+'/index.html',out),'utf8');assert(html.includes('Not yet available')&&html.includes('disabled'),'Prelaunch sale guard missing');assert(home.includes('href="'+url(b)+'"'),'Missing product route');assert(!html.includes('master_file_ref')&&!html.includes('source_database_ref'),'Private fields leaked');}
console.log('Storefront checks passed: '+books.length+' product pages, '+cats.length+' collection pages; only static HTML and robots.txt emitted.');
