import io, tempfile
from pathlib import Path
from PIL import Image, ImageDraw
from pypdf import PdfReader
from reportlab.pdfgen import canvas
from render_proof import proof,license_pdf,digest,save,GEOMETRY

def fixture(fmt,asset,sha):
    w,h=GEOMETRY[fmt]; n=50; kinds=['title','credits','ownership_swatches','blank_swatch_reverse','index','backing'] if fmt=='paperback' else ['title','credits','ownership_swatches','index']; pages=[dict(page=i+1,kind=k) for i,k in enumerate(kinds)]
    entries=[]
    for i in range(1,n+1):
        key='TEST-'+str(i); entries.append(dict(place_id=key,sequence=i,title='Synthetic geometric study '+str(i),editorial_text='Test text only. This is not a city illustration.',asset_path=asset if i==1 else None,asset_sha256=sha if i==1 else None)); pages.append(dict(page=len(pages)+1,kind='illustration',place_id=key))
        if fmt=='paperback': pages.append(dict(page=len(pages)+1,kind='backing'))
    return dict(audience='Adult',working_title='Synthetic fixture - not a book',planned_illustrations=n,entries=entries,**{fmt:dict(geometry=dict(width_pt=w,height_pt=h,art_rect_pt=dict(x=27,y=27,width=w-54,height=594)),pages=pages,page_count=len(pages))})

def reject(fn):
    try: fn()
    except ValueError: return
    raise AssertionError('Expected rejection')

def run(root):
    root=Path(root); root.mkdir(exist_ok=True); asset=root/'fixture.png'; im=Image.new('1',(2325,2475),1); d=ImageDraw.Draw(im); d.rectangle((50,50,2275,2425),outline=0,width=8); d.ellipse((300,400,2025,2100),outline=0,width=8); im.save(asset)
    for fmt in GEOMETRY:
        plan=fixture(fmt,asset.name,digest(asset)); raw=proof(plan,fmt,root); f=save(root/(fmt+'.pdf'),raw); reader=PdfReader(f); assert len(reader.pages)==(106 if fmt=='paperback' else 54); assert 'PRIVATE PROOF' in reader.pages[0].extract_text(); assert 'PLACEHOLDER' in reader.pages[8 if fmt=='paperback' else 5].extract_text(); assert 'LICENSE HA-' not in reader.pages[0].extract_text()
        bad=fixture(fmt,asset.name,'0'*64); reject(lambda:proof(bad,fmt,root))
    master=root/'test-master.pdf'; c=canvas.Canvas(str(master),pagesize=GEOMETRY['digital_letter']); c.setTitle('SYNTHETIC TEST ONLY');
    for i in range(54): c.rect(27,27,558,594); c.drawString(40,700,'SYNTHETIC TEST MASTER'); c.showPage()
    c.save(); app=dict(release_authorized=True,final_pdf_reviewed=True,footer_clearance_verified=True,format='digital_letter',approval_evidence='SYNTHETIC FIXTURE ONLY',sha256=digest(master)); lid='HA-'+'A'*24
    raw=license_pdf(master,app,'digital_letter',lid); save(root/'test-licensed.pdf',raw); r=PdfReader(io.BytesIO(raw)); assert len(r.pages)==54 and all(lid in p.extract_text() for p in r.pages); assert digest(master)==app['sha256']; reject(lambda:license_pdf(master,{},'digital_letter',lid)); reject(lambda:license_pdf(master,{**app,'sha256':'0'*64},'digital_letter',lid)); pp=root/'digital_letter.pdf'; reject(lambda:license_pdf(pp,{**app,'sha256':digest(pp)},'digital_letter',lid)); reject(lambda:license_pdf(master,app,'paperback',lid)); reject(lambda:license_pdf(master,app,'digital_letter','bad')); print('PASS: 3 proof formats, page counts, placeholder, hash guards, approval guards, all-page overlay, master immutability')

if __name__=='__main__':
    import sys
    run(sys.argv[1]) if len(sys.argv)>1 else None
