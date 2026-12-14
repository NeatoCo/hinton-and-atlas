"""Private, proof-only renderer and guarded digital license overlay."""
import hashlib, io, json, os, re, sys
from pathlib import Path
from PIL import Image
from reportlab.pdfgen import canvas
from reportlab.lib.utils import ImageReader
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import Paragraph
from xml.sax.saxutils import escape
from pypdf import PdfReader, PdfWriter

GEOMETRY = {'paperback': (612,792), 'digital_letter': (612,792), 'digital_a4': (595.276,841.89)}
REPO = Path(__file__).resolve().parent.parent

def require(ok, message):
    if not ok: raise ValueError(message)

def digest(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()

def private(path):
    p = Path(path).resolve()
    require(not p.is_relative_to(REPO), 'Private files must stay outside repository')
    return p

def save(path, data):
    p = private(path)
    p.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    fd = os.open(p, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, 'wb') as f: f.write(data)
    return p

def block(c, text, x, top, width, height, size=10, bold=False):
    style = ParagraphStyle('proof', fontName='Helvetica-Bold' if bold else 'Helvetica', fontSize=size, leading=size*1.24, splitLongWords=True)
    para = Paragraph(escape(str(text or '')), style)
    _, h = para.wrap(width, height)
    require(h <= height, 'Text overflow: '+str(text)[:60])
    para.drawOn(c,x,top-h)
    return h

def proof(plan, fmt, assets_root):
    require(fmt in GEOMETRY, 'Unsupported format; hardcover blocked')
    w,h = GEOMETRY[fmt]; spec=plan[fmt]; g=spec['geometry']; rect=g['art_rect_pt']
    require(abs(g['width_pt']-w)<.01 and abs(g['height_pt']-h)<.01, 'Geometry mismatch')
    x,y,aw,ah=(rect[k] for k in ('x','y','width','height'))
    require((x,y,ah)==(27,27,594) and abs(aw-(w-54))<.01,'Art rectangle mismatch')
    entries={e['place_id']:e for e in plan['entries']}; pages=spec['pages']
    n=plan['planned_illustrations']; require(n==50 and len(entries)==n,'Expected 50 unique places')
    require(len(pages)==(106 if fmt=='paperback' else 54) and spec['page_count']==len(pages),'Wrong page count')
    require([p['page'] for p in pages]==list(range(1,len(pages)+1)),'Nonsequential pages')
    illustrations=[p for p in pages if p['kind']=='illustration']
    require(len(illustrations)==n and len({p['place_id'] for p in illustrations})==n,'Missing or repeated illustration')
    if fmt=='paperback': require(all(p['page']%2==1 and pages[p['page']]['kind']=='backing' for p in illustrations),'Backing missing')
    else: require(not any(p['kind']=='backing' for p in pages),'Digital backing not allowed')
    out=io.BytesIO(); c=canvas.Canvas(out,pagesize=(w,h),pageCompression=1); c.setTitle('PRIVATE PROOF - NOT FOR SALE')
    for p in pages:
        kind=p['kind']; c.setFont('Helvetica',7); c.drawCentredString(w/2,14,'PRIVATE PROOF - NOT FOR SALE | '+str(p['page']))
        if kind=='illustration':
            e=entries[p['place_id']]; top=h-32
            used=block(c,e['title'],27,top,w-54,44,16,True)
            copy=e.get('editorial_text') or ''; challenge=e.get('kid_challenge') or ''
            if plan['audience']=='Junior' and challenge not in ('','N/A'): copy += '\n'+challenge
            block(c,copy,27,top-used-8,w-54,top-used-8-(y+ah)-12,10)
            if e.get('asset_path'):
                root=private(assets_root); asset=private(root/e['asset_path']); require(asset.is_relative_to(root),'Asset escaped root')
                require(digest(asset)==e.get('asset_sha256'),'Asset hash mismatch')
                with Image.open(asset) as im:
                    require(im.mode=='1','Artwork must be binary black and white')
                    iw,ih=im.size; scale=min(aw/iw,ah/ih); dw,dh=iw*scale,ih*scale
                    require(72/scale>=299.99,'Artwork below 300 effective DPI')
                    c.drawImage(ImageReader(im),x+(aw-dw)/2,y+(ah-dh)/2,dw,dh)
            else:
                c.setDash(3,3); c.rect(x,y,aw,ah); c.setDash(); c.setFont('Helvetica',11); c.drawCentredString(w/2,y+ah/2,'ARTWORK NOT AVAILABLE - PLACEHOLDER')
        elif kind=='title': block(c,plan['working_title'],27,h-100,w-54,180,28,True)
        elif kind=='credits': block(c,'PRIVATE PROOF. Credits, rights and final copy require approval.',27,h-65,w-54,100,12)
        elif kind=='ownership_swatches':
            block(c,'This book belongs to: __________________',27,h-70,w-54,80,14)
            for i in range(8): c.rect(27+(i%4)*65,h-190-(i//4)*65,48,48)
        elif kind=='index':
            for i,e in enumerate(sorted(entries.values(),key=lambda e:e['sequence'])):
                col=i//25; row=i%25; cw=(w-64)/2; block(c,str(e['sequence'])+'. '+e['title'],27+col*(cw+10),h-54-row*27,cw,26,8)
        elif kind=='backing': block(c,'Place a protective scrap sheet behind your drawing before coloring.',27,h-45,w-54,60,9)
        elif kind!='blank_swatch_reverse': raise ValueError('Unexpected page kind')
        c.showPage()
    c.save(); return out.getvalue()

def license_pdf(master, approval, fmt, license_id):
    """Requires independently reviewed, format-specific master approval; no proof licensing."""
    require(fmt in ('digital_letter','digital_a4'),'Digital formats only')
    require(re.fullmatch(r'HA-[A-F0-9]{24}',license_id) is not None,'Invalid license ID')
    master=private(master)
    require(approval.get('release_authorized') is True and approval.get('final_pdf_reviewed') is True and approval.get('footer_clearance_verified') is True and approval.get('format')==fmt and bool(approval.get('approval_evidence')),'Approved master and reserved footer required')
    require(digest(master)==approval.get('sha256'),'Master hash mismatch')
    reader=PdfReader(master); require(not reader.is_encrypted and len(reader.pages)==54,'Unexpected master PDF')
    require('PRIVATE PROOF' not in str(reader.metadata or {}),'Proof is not a master')
    w,h=GEOMETRY[fmt]; writer=PdfWriter()
    for page in reader.pages:
        require(page.rotation==0 and abs(float(page.mediabox.width)-w)<.02 and abs(float(page.mediabox.height)-h)<.02 and tuple(page.cropbox)==tuple(page.mediabox) and float(page.mediabox.left)==0 and float(page.mediabox.bottom)==0,'Unexpected page geometry')
        require('PRIVATE PROOF' not in (page.extract_text() or ''),'Proof cannot be licensed')
        buf=io.BytesIO(); c=canvas.Canvas(buf,pagesize=(w,h)); c.setFont('Helvetica',7)
        c.drawCentredString(w/2,14,'HINTON & ATLAS | PERSONAL USE ONLY | LICENSE '+license_id); c.showPage(); c.save(); buf.seek(0)
        page.merge_page(PdfReader(buf).pages[0]); writer.add_page(page)
    writer.add_metadata({'/Title':'Hinton & Atlas - Personal use','/LicenseID':license_id}); out=io.BytesIO(); writer.write(out); return out.getvalue()

if __name__=='__main__':
    require(len(sys.argv)==5,'Usage: render_proof.py PRIVATE_PLAN.json FORMAT PRIVATE_ASSETS_DIR PRIVATE_OUTPUT.pdf')
    plan,fmt,assets,out=sys.argv[1:]; save(out,proof(json.loads(private(plan).read_text()),fmt,assets))
