#!/usr/bin/env node
import {readFileSync} from 'node:fs';
const catalog=JSON.parse(readFileSync(new URL('../catalog/books.json',import.meta.url),'utf8'));
const assert=(ok,msg)=>{if(!ok)throw Error(msg)};
assert(catalog.schema_version==='1.0.0','Unknown catalog schema version');
const cats=new Set(catalog.categories.map(c=>c.id));
assert(cats.size===catalog.categories.length,'Duplicate category IDs');
const ids=new Set(),slugs=new Set(),cityAudiences=new Set();
for(const book of catalog.books){
  assert(!ids.has(book.id)&&!slugs.has(book.slug),'Duplicate book id or slug: '+book.id);
  ids.add(book.id); slugs.add(book.slug);
  assert(book.category_ids.length>0&&book.category_ids.every(c=>cats.has(c)),'Unknown category for '+book.id);
  if(book.audience){
    assert(['Adult','Junior'].includes(book.audience),'Unknown audience '+book.id);
    assert(book.location?.city&&book.location?.region,'City SKU without location '+book.id);
    const key=[book.location.city,book.location.region,book.audience].join('|');
    assert(!cityAudiences.has(key),'Duplicate city audience '+key);cityAudiences.add(key);
    assert(Number.isInteger(book.places_target)&&book.places_target>0,'Invalid city page target '+book.id);
  }
  const fmt=new Set();
  for(const edition of book.editions){
    assert(!fmt.has(edition.format),'Duplicate edition: '+book.id+' '+edition.format);fmt.add(edition.format);
    assert(edition.format.startsWith('digital_') ? edition.distribution_channel==='direct' : edition.distribution_channel==='amazon_kdp','Incorrect distribution channel: '+book.id);
    if(['approved','submitted','published'].includes(edition.status)){
      const target=book.places_target??50;
      assert(edition.master_file_ref&&Number.isInteger(edition.page_count)&&edition.page_count>0,'Missing master/page count: '+book.id);
      assert(book.cover_asset_ref,'Missing approved cover: '+book.id);
      assert(book.illustrations.length===target,'Edition cannot be ready without '+target+' illustrations: '+book.id);
      assert(new Set(book.illustrations.map(i=>i.id)).size===target,'Duplicate illustration IDs: '+book.id);
      assert(book.illustrations.map(i=>i.sequence).sort((a,b)=>a-b).every((n,i)=>n===i+1),'Missing or duplicate illustration sequence: '+book.id);
      assert(book.illustrations.every(i=>i.asset_ref&&i.art_approved&&i.rights_verified),'Unapproved illustration: '+book.id);
      assert(book.editorial_approved_at&&book.art_approved_at&&book.rights_verified_at,'Missing book approvals: '+book.id);
      assert(book.ai_disclosure_status&&book.ai_disclosure_status!=='unreviewed','Unreviewed AI disclosure: '+book.id);
      if(edition.format==='paperback')assert(edition.marker_safe_backing&&edition.page_count>=target*2,'Missing marker-safe backing pages: '+book.id);
    }
  }
  assert(fmt.has('digital_letter')&&fmt.has('digital_a4')&&fmt.has('paperback')&&fmt.has('hardcover'),'Missing edition: '+book.id);
}
console.log('Catalog valid:',catalog.books.length,'books,',catalog.categories.length,'categories');
