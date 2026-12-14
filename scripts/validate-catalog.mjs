#!/usr/bin/env node
// Validation without dependencies: node scripts/validate-catalog.mjs
import {readFileSync} from 'node:fs';
const catalog=JSON.parse(readFileSync(new URL('../catalog/books.json',import.meta.url),'utf8'));
const assert=(ok,msg)=>{if(!ok)throw Error(msg)};
assert(catalog.schema_version==='1.0.0','Unknown catalog schema version');
const cats=new Set(catalog.categories.map(c=>c.id));
assert(cats.size===catalog.categories.length,'Duplicate category IDs');
const ids=new Set(),slugs=new Set();
for(const book of catalog.books){
  assert(!ids.has(book.id)&&!slugs.has(book.slug),'Duplicate book id or slug: '+book.id);
  ids.add(book.id); slugs.add(book.slug);
  assert(book.category_ids.length>0&&book.category_ids.every(c=>cats.has(c)),'Unknown category for '+book.id);
  const fmt=new Set();
  for(const edition of book.editions){
    assert(!fmt.has(edition.format),'Duplicate edition: '+book.id+' '+edition.format);fmt.add(edition.format);
    assert(edition.format.startsWith('digital_') ? edition.distribution_channel==='direct' : edition.distribution_channel==='amazon_kdp','Incorrect distribution channel: '+book.id);
    if(edition.status==='published')assert(edition.master_file_ref,'Published edition without master: '+book.id);
    if(edition.status==='approved'||edition.status==='submitted'||edition.status==='published'){
      assert(book.illustrations.length===50,'Edition cannot be ready without 50 illustrations: '+book.id);
      assert(book.illustrations.every(i=>i.asset_ref&&i.art_approved&&i.rights_verified),'Unapproved illustration: '+book.id);
      assert(book.editorial_approved_at&&book.art_approved_at&&book.rights_verified_at,'Missing book approvals: '+book.id);
    }
  }
  assert(fmt.has('digital_letter')&&fmt.has('digital_a4')&&fmt.has('paperback')&&fmt.has('hardcover'),'Missing edition: '+book.id);
}
console.log('Catalog valid:',catalog.books.length,'books,',catalog.categories.length,'categories');
