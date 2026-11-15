from pathlib import Path
import hashlib,json
from docx import Document
import pypdfium2 as pdfium
from PIL import Image,ImageOps,ImageDraw

root=Path(__file__).parent
ref=Path('C:/Users/Admin/Downloads/C1SE11-AchitectureDesign_MGRA_ver1.2 .docx')
d=Document(ref)
pdf=pdfium.PdfDocument(str(root/'reference-render/reference.pdf'))
thumbs=[]
for i,page in enumerate(pdf):
    im=page.render(scale=1.1).to_pil().convert('RGB'); im.save(root/f'reference-render/page-{i+1}.png')
    im.thumbnail((200,285)); tile=Image.new('RGB',(220,310),'#cccccc');tile.paste(im,((220-im.width)//2,0));ImageDraw.Draw(tile).text((10,290),str(i+1),fill='black');thumbs.append(tile)
for start in range(0,len(thumbs),12):
    sheet=Image.new('RGB',(880,930),'white')
    for j,t in enumerate(thumbs[start:start+12]):sheet.paste(t,((j%4)*220,(j//4)*310))
    sheet.save(root/f'reference-render/contact-{start//12+1}.png')
print('Reference pages',len(pdf))
contract=f'''# FashionAI Architecture Word contract
Reference: {ref}
SHA256: {hashlib.sha256(ref.read_bytes()).hexdigest()}
Reference pages: {len(pdf)}. Four source sections; source is read only.
Evidence: reference-render/reference.pdf, page PNGs and contact sheets.
Page system: all sections use 7562850 by 10699750 EMU; section-specific margins are retained by copying all four sectPr elements.
Typography: Times New Roman; source cover 13 pt bold, report title 20 pt bold, project name 14 pt bold. Body Text 13 pt; named Heading styles reused, normalized black. Numbered headings authored explicitly for a coherent Vietnamese outline.
Components: centered academic cover, signature page, project information table, revision history, automatic TOC, two-column actor and use-case specification tables, quality scenarios, diagrams, module and allocation prose. Repeated table headers, auto row height, gray borders.
Slot map: cover institutional identifiers, people, dates, contacts are replaced by Vietnamese fill-in slots; project acronym and title replaced with FashionAI. Approval signatures remain blank. History starts at version 1.0 dated 06/11/2026. Source references replaced by repository paths. Actor, use-case, quality, constraints and architecture slots are rewritten for FashionAI with variable repetition. Five source artwork diagrams replaced by FashionAI diagrams. Source auction business content is removed throughout including headers and footers.
Stable locators: word/document.xml body paragraphs, tables and four sectPr elements; word/styles.xml named styles Normal, Body Text, Heading 1 to 3, Title; header/footer parts inspected for old project text.
Preservation: reference package inventory stored in reference-parts.json. Reuse source package and real styles through python-docx; relationships to obsolete artwork diagrams and sample identities are not carried into visible content. Source document shell is reused with a rebuilt body because all business slots change in subject and density. No macro or rich-text content control is part of the intended replacement.
Fidelity gates: all four source page geometries retained; recognizable Times New Roman academic formatting; equivalent section hierarchy and specification schemas. Pagination and number of repeated tables may change to accommodate Vietnamese text. No old identities, emails, auction claims or source images visible. All diagrams must have a numbered caption and deployment status legend. Native Word updates TOC and exports PDF for QA, because bundled runtime has no LibreOffice on Windows.
'''
(root/'artifact.md').write_text(contract,encoding='utf8')
from zipfile import ZipFile
with ZipFile(ref) as z:
    inv=[dict(path=n,size=len(z.read(n)),sha256=hashlib.sha256(z.read(n)).hexdigest()) for n in z.namelist()]
(root/'reference-parts.json').write_text(json.dumps(inv,indent=2),encoding='utf8')
