from pathlib import Path
from PIL import Image,ImageDraw
import pypdfium2 as pdfium
from pypdf import PdfReader
from docx import Document
import re,json
root=Path(__file__).parent
pdf=pdfium.PdfDocument(str(root/'final-preview.pdf'))
render=root/'final-render';render.mkdir(exist_ok=True)
thumbs=[]
for i,page in enumerate(pdf):
    im=page.render(scale=1.5).to_pil().convert('RGB');im.save(render/f'page-{i+1}.png')
    im.thumbnail((250,355));tile=Image.new('RGB',(270,385),'#cccccc');tile.paste(im,((270-im.width)//2,0));ImageDraw.Draw(tile).text((10,365),str(i+1),fill='black');thumbs.append(tile)
for start in range(0,len(thumbs),8):
    sheet=Image.new('RGB',(1080,770),'white')
    for j,t in enumerate(thumbs[start:start+8]):sheet.paste(t,((j%4)*270,(j//4)*385))
    sheet.save(render/f'contact-{start//8+1}.png')
reader=PdfReader(root/'final-preview.pdf')
texts=[pg.extract_text() for pg in reader.pages]
for i,t in enumerate(texts):print(i+1,len(t),t[:85].replace('\n',' / '))
d=Document(root.parent/'FashionAI_Thiet_ke_kien_truc_VI_v1.0.docx')
alltext='\n'.join([p.text for p in d.paragraphs]+[c.text for t in d.tables for r in t.rows for c in r.cells])
for bad in ['ArtAuction','Vo Dang Nam','MongoDB Atlas','Spring Boot','vodangnam','Truong Dinh Huy']:
    assert bad not in alltext,bad
assert len(d.sections)==4
assert all(f'UC{i:02}' in alltext for i in range(1,19))
print('Pages',len(pdf),'Tables',len(d.tables),'Sections',len(d.sections),'Text checks passed')
(root/'qa-text.txt').write_text('\n\n'.join(f'PAGE {i+1}\n{t}' for i,t in enumerate(texts)),encoding='utf8')
