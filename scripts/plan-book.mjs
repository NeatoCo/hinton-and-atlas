import {readFileSync,writeFileSync,mkdirSync,realpathSync,existsSync} from 'node:fs';
import {resolve,relative,dirname,isAbsolute,sep} from 'node:path';
import {fileURLToPath} from 'node:url';

const assert=(ok,msg)=>{if(!ok)throw Error(msg)};
const inRepo=(root,path)=>{const rel=relative(root,path);return rel===''||(!rel.startsWith('..'+sep)&&rel!=='..'&&!isAbsolute(rel));};
export const LETTER={width_pt:612,height_pt:792,margin_pt:27,art_rect_pt:{x:27,y:27,width:558,height:594},license_baseline_pt:14};
export const A4={width_pt:595.276,height_pt:841.89,margin_pt:27,art_rect_pt:{x:27,y:27,width:541.276,height:594},license_baseline_pt:14};
export const BACKING_REMINDER='MARKER-SAFE BACKING PAGE • PLACE A SCRAP SHEET BEHIND YOUR DRAWING BEFORE COLORING';
const unique=(arr)=>new Set(arr).size===arr.length;

export function planBook(catalog,source,sku,ledger={}){
 const book=catalog.books.find(b=>b.id===sku);
 assert(book,'Unknown SKU');
 const target=book.places_target;
 assert(Number.isInteger(target)&&target>0,'Missing page target');
 const rows=source.places.filter(p=>p.SKU_ID===sku).sort((a,b)=>Number(a.Place_Num)-Number(b.Place_Num));
 assert(rows.length===target,'Structural source row count conflict: '+sku);
 assert(unique(rows.map(r=>r.Place_ID))&&rows.every((r,i)=>Number(r.Place_Num)===i+1),'Duplicate/missing place sequence: '+sku);
 assert(rows.every(r=>r.Edition===book.audience&&r.City===book.location.city&&r.State===book.location.region&&r.Place_Name),'Source SKU metadata mismatch');
 const assets=ledger.entries??[];
 assert(unique(assets.map(a=>a.place_id)),'Duplicate ledger place ID');
 assert(assets.every(a=>rows.some(r=>r.Place_ID===a.place_id)),'Artwork ledger contains a different SKU');
 const entries=rows.map((r,i)=>{
   const a=assets.find(x=>x.place_id===r.Place_ID)??{};
   // Visual acceptance is not technical, rights, factual or final approval.
   const checks={editorial_verified:a.editorial_verified===true,composition_accepted:a.composition_accepted===true,
    rights_verified:a.rights_verified===true,binary_300dpi_verified:a.binary_300dpi_verified===true,
    line_width_verified:a.line_width_verified===true,closed_cells_verified:a.closed_cells_verified===true,
    source_fidelity_verified:a.source_fidelity_verified===true,final_art_locked:a.final_art_locked===true};
   const minLine=book.audience==='Junior'?2.5:0.75;
   const approvalReady=Object.values(checks).every(Boolean)&&typeof a.asset_path==='string'&&a.asset_path.length>0&&
      /^[a-f0-9]{64}$/i.test(a.asset_sha256??'')&&typeof a.approval_evidence==='string'&&a.approval_evidence.length>0;
   const n=i+1;
   return {place_id:r.Place_ID,sequence:n,source_row:r.source_row,chapter:r.Chapter_Title,title:r.Place_Name,location:r.Neighborhood_Area,
     editorial_text:r.Blurb_2_Sentence,kid_challenge:r.Kid_Challenge_Or_Fact,source_qa:r.QA_Status,source_art_status:r.Art_Status,
     asset_path:a.asset_path??null,asset_sha256:a.asset_sha256??null,approval_evidence:a.approval_evidence??null,checks,
     min_line_width_pt:minLine,ready_for_layout:approvalReady,paperback_page:2*n+5,paperback_reverse:2*n+6,digital_page:n+4};
 });
 const paperback=[{page:1,kind:'title'},{page:2,kind:'credits'},{page:3,kind:'ownership_swatches'},{page:4,kind:'blank_swatch_reverse'},{page:5,kind:'index'},{page:6,kind:'backing'}];
 const digital=[{page:1,kind:'title'},{page:2,kind:'credits'},{page:3,kind:'ownership_swatches'},{page:4,kind:'index'}];
 for(const e of entries){paperback.push({page:e.paperback_page,kind:'illustration',place_id:e.place_id},{page:e.paperback_reverse,kind:'backing'});digital.push({page:e.digital_page,kind:'illustration',place_id:e.place_id});}
 assert(paperback.every((p,i)=>p.page===i+1),'Invalid print pagination');
 assert(paperback.filter(p=>p.kind==='illustration').every(p=>p.page%2===1&&paperback[p.page]?.kind==='backing'),'Missing actual illustration reverse');
 const ready=entries.filter(e=>e.ready_for_layout).length;
 const bookChecks={final_title_approved:ledger.final_title_approved===true,cover_approved:ledger.cover_approved===true,disclosure_reviewed:ledger.disclosure_reviewed===true};
 // This is only a layout plan. Never authorize release or mark a master approved.
 return {sku,audience:book.audience,working_title:book.title,planned_illustrations:target,composition_accepted_count:entries.filter(e=>e.checks.composition_accepted).length,ready_for_layout_count:ready,all_illustrations_ready:ready===target,book_checks:bookChecks,
   release_authorized:false,needs_physical_proof:true,needs_final_pdf_review:true,
   paperback:{geometry:LETTER,pages:paperback,page_count:paperback.length,bleed:false,backing_reminder:BACKING_REMINDER},
   digital_letter:{geometry:LETTER,pages:digital,page_count:digital.length,backing:false},digital_a4:{geometry:A4,pages:digital,page_count:digital.length,backing:false},
   hardcover:{status:'blocked_pending_binding_trim_cover_and_proof'},entries};
}
if(process.argv[1]&&resolve(process.argv[1])===fileURLToPath(import.meta.url)){
 const [catalogFile,sourceFile,sku,ledgerFile,outFile]=process.argv.slice(2);
 assert(catalogFile&&sourceFile&&sku&&ledgerFile&&outFile,'Usage: node scripts/plan-book.mjs catalog/books.json PRIVATE_SOURCE.json SKU PRIVATE_LEDGER.json PRIVATE_OUTPUT.json');
 const repo=realpathSync(resolve(dirname(fileURLToPath(import.meta.url)),'..'));
 const output=resolve(outFile);
 const parent=dirname(output);
 assert(!inRepo(repo,output),'Output must remain outside repository');
 mkdirSync(parent,{recursive:true,mode:0o700});
 assert(!inRepo(repo,realpathSync(parent)),'Output parent resolves into repository');
 assert(!existsSync(output),'Refusing to overwrite existing production plan');
 const load=f=>JSON.parse(readFileSync(f,'utf8'));
 const plan=planBook(load(catalogFile),load(sourceFile),sku,load(ledgerFile));
 writeFileSync(output,JSON.stringify(plan,null,2)+'\n',{mode:0o600,flag:'wx'});
 console.log(sku+': '+plan.ready_for_layout_count+'/'+plan.planned_illustrations+' ready for layout; '+plan.paperback.page_count+' planned paperback pages; release remains disabled.');
}
