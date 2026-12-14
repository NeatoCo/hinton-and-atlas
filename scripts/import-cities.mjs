import {readFileSync,writeFileSync,mkdirSync} from 'node:fs';
import {resolve,dirname,relative,isAbsolute} from 'node:path';
import {fileURLToPath} from 'node:url';
export function importCityCatalog(catalogMatrix,placeMatrix,baseCatalog){
 const assert=(ok,m)=>{if(!ok)throw new Error(m)};
 const parse=(matrix,required)=>{
  assert(Array.isArray(matrix)&&matrix.length>0,"Missing matrix");
  const headers=matrix[0].map(x=>String(x??"").trim());
  assert(new Set(headers.filter(Boolean)).size===headers.filter(Boolean).length,"Duplicate source headers");
  for(const field of required)assert(headers.includes(field),"Missing header "+field);
  return matrix.slice(1).map((row,i)=>({row,i:i+2})).filter(({row})=>row.some(x=>String(x??"").trim())).map(({row,i})=>({source_row:i,...Object.fromEntries(headers.map((key,j)=>[key,String(row[j]??"").trim()]).filter(([key])=>key))}));
 };
 const cityCols=["SKU_ID","Vol_Num","City","State","Edition","Series_Name","Amazon_Title","Amazon_Subtitle","Cover_Headline","Cover_Subhead","Target_PB_Price","Target_HC_Price","Upload_Week","Places_Target","Places_Populated","Production_Status"];
 const placeCols=["Place_ID","SKU_ID","Vol_Num","City","State","Edition","Place_Num","Chapter_Num","Chapter_Title","Place_Name","Neighborhood_Area","Latitude","Longitude","Blurb_2_Sentence","Kid_Challenge_Or_Fact","Image_Prompt_Notes","Wikimedia_Query","Art_Status","QA_Status"];
 const cities=parse(catalogMatrix,cityCols),places=parse(placeMatrix,placeCols);
 const int=(v,name,min=0)=>{assert(/^\d+$/.test(String(v))&&Number(v)>=min&&Number.isSafeInteger(Number(v)),"Invalid "+name+": "+v);return Number(v)};
 const price=v=>{assert(/^\$?\d+(?:\.\d{1,2})?$/.test(v),"Invalid price: "+v);return Number(v.replace("$",""))};
 const codes=new Map(),pageIds=new Map(),orphans=[],duplicates=[];
 for(const city of cities){
  assert(city.SKU_ID&&!codes.has(city.SKU_ID),"Duplicate/missing SKU: "+city.SKU_ID);
  assert(["Adult","Junior"].includes(city.Edition),"Invalid edition: "+city.SKU_ID);
  assert(city.Amazon_Title&&city.City&&city.State,"Missing catalog metadata: "+city.SKU_ID);
  assert(/^Vol\.\s*\d+$/.test(city.Vol_Num),"Invalid volume: "+city.SKU_ID);
  codes.set(city.SKU_ID,city);
 }
 const bySku=new Map(cities.map(c=>[c.SKU_ID,[]]));
 for(const page of places){
  if(!page.Place_ID){duplicates.push({id:null,row:page.source_row,reason:"missing_place_id"});}
  else if(pageIds.has(page.Place_ID)){duplicates.push({id:page.Place_ID,row:page.source_row,first:pageIds.get(page.Place_ID),reason:"duplicate_place_id"});}
  else pageIds.set(page.Place_ID,page.source_row);
  if(!bySku.has(page.SKU_ID)){orphans.push({sku:page.SKU_ID,row:page.source_row});continue;}
  bySku.get(page.SKU_ID).push(page);
 }
 const reports=cities.map(city=>{
  const target=int(city.Places_Target,"Places_Target",1),declared=int(city.Places_Populated,"Places_Populated"),rows=bySku.get(city.SKU_ID);
  const counts=new Map(),names=new Map(),mismatches=[],missingTitle=[],invalidNumbers=[],art={},qa={};
  for(const page of rows){
   const seq=Number(page.Place_Num);
   if(!/^\d+$/.test(page.Place_Num)||seq<1||seq>target)invalidNumbers.push(page.source_row);
   else counts.set(seq,(counts.get(seq)||0)+1);
   if(!page.Place_Name)missingTitle.push(page.source_row);
   else{const name=page.Place_Name.toLowerCase().replace(/\s+/g," ");names.set(name,(names.get(name)||0)+1);}
   if(page.Edition!==city.Edition||page.City!==city.City||page.State!==city.State||page.Vol_Num!==city.Vol_Num)mismatches.push(page.source_row);
   const a=page.Art_Status||"(blank)",q=page.QA_Status||"(blank)";art[a]=(art[a]||0)+1;qa[q]=(qa[q]||0)+1;
  }
  const missing=Array.from({length:target},(_,i)=>i+1).filter(n=>!counts.has(n)),repeated=[...counts].filter(([,v])=>v>1).map(([n])=>n).sort((a,b)=>a-b);
  const duplicateNameGroups=[...names.values()].filter(n=>n>1).length;
  const clean=rows.length===target&&declared===rows.length&&!missing.length&&!repeated.length&&!invalidNumbers.length&&!mismatches.length&&!missingTitle.length&&!duplicateNameGroups&&!duplicates.some(d=>rows.some(r=>r.source_row===d.row||r.source_row===d.first));
  return {sku:city.SKU_ID,target,declared,actual:rows.length,missing_numbers:missing,duplicate_numbers:repeated,duplicate_name_groups:duplicateNameGroups,invalid_number_rows:invalidNumbers,metadata_mismatch_rows:mismatches,missing_title_rows:missingTitle,art_status:art,qa_status:qa,source_structure_ready:clean,artwork_approved_count:0};
 });
 const base=baseCatalog||{schema_version:"1.0.0",categories:[],books:[]};
 const existing=new Map(base.books.map(b=>[b.id,b]));
 const formats=["digital_letter","digital_a4","paperback","hardcover"];
 const books=cities.map((city,i)=>{
  const report=reports[i],prev=existing.get(city.SKU_ID);
  const prices={digital_letter:7.99,digital_a4:7.99,paperback:price(city.Target_PB_Price),hardcover:price(city.Target_HC_Price)};
  const metadata={audience:city.Edition,series_name:city.Series_Name,subtitle:city.Amazon_Subtitle,cover_headline:city.Cover_Headline,cover_subhead:city.Cover_Subhead,upload_week:city.Upload_Week,source_production_status:city.Production_Status,places_target:report.target};
  const planned=formats.map(format=>({format,status:"planned",list_price_usd:prices[format],master_file_ref:null,isbn:null,page_count:null,distribution_channel:format.startsWith("digital")?"direct":"amazon_kdp",marker_safe_backing:format==="paperback",print_dpi:300}));
  // This importer never silently changes approved masters or reconciles approved art against new inputs.
  if(prev&&(prev.illustrations?.length||prev.art_approved_at||prev.editorial_approved_at||prev.rights_verified_at||prev.editions?.some(e=>e.master_file_ref||e.status!=="planned")))throw Error("Existing production work requires manual reconciliation: "+city.SKU_ID);
  return {id:city.SKU_ID,title:city.Amazon_Title,slug:city.SKU_ID.toLowerCase(),series_id:city.Edition==="Adult"?"city-collection":"city-junior",volume_number:Number(city.Vol_Num.match(/\d+$/)[0]),category_ids:["places"],production_status:report.source_structure_ready&&!orphans.length&&!duplicates.length?"artwork_pending":"content_pending",location:{city:city.City,region:city.State,country:"United States"},...metadata,source_database_ref:null,cover_asset_ref:null,editorial_approved_at:null,art_approved_at:null,rights_verified_at:null,ai_disclosure_status:"unreviewed",illustrations:[],editions:planned};
 });
 const placeholders=new Set(["st-petersburg-fl","buffalo-ny","tampa-fl","sarasota-fl"]);
 const other=base.books.filter(b=>!codes.has(b.id)&&!placeholders.has(b.id));
 for(const b of base.books.filter(b=>placeholders.has(b.id)))assert(!b.illustrations?.length&&!b.art_approved_at&&!b.editorial_approved_at&&!b.rights_verified_at&&!b.editions?.some(e=>e.master_file_ref||e.status!=="planned"),"Placeholder contains production work: "+b.id);
 return {catalog:{schema_version:"1.0.0",categories:base.categories,books:[...books,...other]},report:{total_skus:cities.length,total_place_rows:places.length,duplicate_place_ids:duplicates,orphan_rows:orphans,per_sku:reports},private_source:{cities,places}};
}
if(process.argv[1]&&resolve(process.argv[1])===fileURLToPath(import.meta.url)){
 const [input,baseFile,outputDir]=process.argv.slice(2);
 if(!input||!baseFile||!outputDir)throw Error('Usage: node scripts/import-cities.mjs PRIVATE_SOURCE.json catalog/books.json PRIVATE_OUTPUT_DIR');
 const root=resolve(dirname(fileURLToPath(import.meta.url)),'..');
 const out=resolve(outputDir),rel=relative(root,out);if(!rel||(!rel.startsWith('..')&&!isAbsolute(rel)))throw Error('Write all import outputs outside the repository');
 const source=JSON.parse(readFileSync(input,'utf8'));
 const result=importCityCatalog(source.cities,source.places,JSON.parse(readFileSync(baseFile,'utf8')));
 mkdirSync(out,{recursive:true,mode:0o700});
 for(const [name,value] of Object.entries({catalog:result.catalog,qa:result.report,private_source:result.private_source}))writeFileSync(resolve(out,name+'.json'),JSON.stringify(value,null,2)+'\n',{mode:0o600});
 console.log(result.report.total_skus+' SKUs; '+result.report.total_place_rows+' page rows; review private QA before copying catalog.json to catalog/books.json.');
}
