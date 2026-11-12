from pathlib import Path
from copy import deepcopy
import re, math, hashlib
from docx import Document
from docx.shared import Pt, Inches, RGBColor, Emu
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_CELL_VERTICAL_ALIGNMENT
from docx.enum.style import WD_STYLE_TYPE
from PIL import Image,ImageDraw,ImageFont

ROOT=Path(__file__).parent
REF=Path('C:/Users/Admin/Downloads/C1SE11-AchitectureDesign_MGRA_ver1.2 .docx')
OUT=ROOT.parent/'FashionAI_Thiet_ke_kien_truc_VI_v1.0.docx'
doc=Document(REF)
sections=[deepcopy(s._sectPr) for s in doc.sections]
body=doc._element.body
for child in list(body): body.remove(child)
body.append(deepcopy(sections[-1]))
# Retain the reference package, named styles and page geometries; replace business slots.
for s in doc.sections:
    for hf in [s.header,s.footer,s.first_page_header,s.first_page_footer,s.even_page_header,s.even_page_footer]:
        for el in list(hf._element): hf._element.remove(el)
for name in ['Normal','Body Text','Heading 1','Heading 2','Heading 3','Title','Caption','List Paragraph']:
    if name not in doc.styles:doc.styles.add_style(name,WD_STYLE_TYPE.PARAGRAPH)
    st=doc.styles[name];st.font.name='Times New Roman';st.font.color.rgb=RGBColor(0,0,0)
    st.font.size=Pt(13 if name not in ['Title','Heading 1','Heading 2','Heading 3','Caption'] else {'Title':20,'Heading 1':16,'Heading 2':14,'Heading 3':13,'Caption':11}[name])
    pf=st.paragraph_format;pf.space_after=Pt(6);pf.space_before=Pt(0);pf.line_spacing=1.12
    pf.left_indent=Pt(0);pf.first_line_indent=Pt(0)
    if name.startswith('Heading'):
        st.font.bold=True;pf.space_before=Pt(10);pf.keep_with_next=True
    if name=='Title': st.font.bold=True
    for e in list(st.element.iter(qn('w:pBdr'))):e.getparent().remove(e)
    for e in list(st.element.iter(qn('w:numPr'))):e.getparent().remove(e)
    for e in list(st.element.iter(qn('w:color'))):
        for k in ['themeColor','themeTint','themeShade']:e.attrib.pop(qn('w:'+k),None)

def p(text='',style='Body Text'):
    x=doc.add_paragraph(text,style);x.paragraph_format.widow_control=True
    return x
def h(text,level=1):return p(text,'Heading '+str(level))
def page():doc.add_page_break()
def section(i):
    x=p(); pr=x._p.get_or_add_pPr();sp=deepcopy(sections[i]);
    for e in list(sp.findall(qn('w:headerReference')))+list(sp.findall(qn('w:footerReference'))):sp.remove(e)
    t=sp.find(qn('w:type'))
    if t is None:t=OxmlElement('w:type');sp.append(t)
    t.set(qn('w:val'),'nextPage');pr.append(sp)
def center(text,size=13,bold=False,space=8):
    x=p();x.alignment=WD_ALIGN_PARAGRAPH.CENTER;x.paragraph_format.space_after=Pt(space)
    r=x.add_run(text);r.font.size=Pt(size);r.bold=bold;return x
def table(headers,rows,widths=None):
    t=doc.add_table(rows=1,cols=len(headers));t.alignment=WD_TABLE_ALIGNMENT.CENTER;t.autofit=False
    total=6.79
    widths=widths or [total/len(headers)]*len(headers)
    for c,w in zip(t.columns,widths):c.width=Inches(w)
    for c,txt,w in zip(t.rows[0].cells,headers,widths):c.text=str(txt);c.width=Inches(w)
    for row in rows:
        cells=t.add_row().cells
        for c,txt,w in zip(cells,row,widths):c.text=str(txt);c.width=Inches(w)
    for ri,row in enumerate(t.rows):
        pr=row._tr.get_or_add_trPr();nosplit=OxmlElement('w:cantSplit');pr.append(nosplit)
        if ri==0:
            e=OxmlElement('w:tblHeader');pr.append(e)
        for c in row.cells:
            c.vertical_alignment=WD_CELL_VERTICAL_ALIGNMENT.CENTER
            cp=c._tc.get_or_add_tcPr()
            margins=OxmlElement('w:tcMar')
            for edge in ['top','left','bottom','right']:
                e=OxmlElement('w:'+edge);e.set(qn('w:w'),'75');e.set(qn('w:type'),'dxa');margins.append(e)
            cp.append(margins)
            borders=OxmlElement('w:tcBorders')
            for edge in ['top','left','bottom','right']:
                e=OxmlElement('w:'+edge);e.set(qn('w:val'),'single');e.set(qn('w:sz'),'4');e.set(qn('w:color'),'D9D9D9');borders.append(e)
            cp.append(borders)
            if ri==0:
                e=OxmlElement('w:shd');e.set(qn('w:fill'),'E7E6E6');cp.append(e)
            for para in c.paragraphs:
                para.style=doc.styles['Normal'];para.paragraph_format.space_after=Pt(2);para.paragraph_format.line_spacing=1.05
                for run in para.runs:run.font.size=Pt(11);run.bold=ri==0
    p().paragraph_format.space_after=Pt(1)
    return t
tn=0
def matrix(title,rows):
    global tn
    tn+=1;x=p(f'Bảng {tn}  {title}','Caption');x.paragraph_format.keep_with_next=True
    t=table(['Thuộc tính','Đặc tả'],rows,[1.42,5.37])
    for ri,row in enumerate(t.rows):
        for c in row.cells:
            for para in c.paragraphs:
                para.paragraph_format.keep_with_next=ri<len(t.rows)-1
    return t

FONT='C:/Windows/Fonts/times.ttf';BOLD='C:/Windows/Fonts/timesbd.ttf'
def diagram(name,boxes,edges,size=(1600,940)):
    im=Image.new('RGB',size,'white');draw=ImageDraw.Draw(im)
    font=ImageFont.truetype(FONT,30);small=ImageFont.truetype(FONT,25)
    deferred_labels=[]
    for a,b,label,planned in edges:
        A=boxes[a][0];B=boxes[b][0];ax=(A[0]+A[2])/2;ay=(A[1]+A[3])/2;bx=(B[0]+B[2])/2;by=(B[1]+B[3])/2
        dx=bx-ax;dy=by-ay
        factorA=min((A[2]-A[0])/2/abs(dx) if dx else 100,(A[3]-A[1])/2/abs(dy) if dy else 100)
        factorB=min((B[2]-B[0])/2/abs(dx) if dx else 100,(B[3]-B[1])/2/abs(dy) if dy else 100)
        sx=ax+dx*factorA;sy=ay+dy*factorA;tx=bx-dx*factorB;ty=by-dy*factorB
        if planned:
            for k in range(0,40,2):draw.line((sx+(tx-sx)*k/40,sy+(ty-sy)*k/40,sx+(tx-sx)*(k+1)/40,sy+(ty-sy)*(k+1)/40),fill='#666666',width=3)
        else:draw.line((sx,sy,tx,ty),fill='#222222',width=3)
        ang=math.atan2(ty-sy,tx-sx);draw.polygon([(tx,ty),(tx-18*math.cos(ang-.45),ty-18*math.sin(ang-.45)),(tx-18*math.cos(ang+.45),ty-18*math.sin(ang+.45))],fill='#222222')
        if label:
            lx=(sx+tx)/2;ly=(sy+ty)/2;bb=draw.textbbox((0,0),label,font=small);w=bb[2]
            labelrect=(lx-w/2-6,ly-17,lx+w/2+6,ly+19)
            collision=any(labelrect[0]<r[2] and labelrect[2]>r[0] and labelrect[1]<r[3] and labelrect[3]>r[1] for r,_,_ in boxes)
            if not collision:deferred_labels.append((labelrect,label,lx-w/2,ly-15))
    for rect,text,planned in boxes:
        draw.rounded_rectangle(rect,12,fill='#F5F5F5' if planned else '#E5EDF5',outline='#777777' if planned else '#273C50',width=3)
        lines=text.split('\n');lineh=37;y=(rect[1]+rect[3])/2-lenh(lines,lineh)/2
        for line in lines:
            bb=draw.textbbox((0,0),line,font=font);draw.text(((rect[0]+rect[2]-bb[2])/2,y),line,font=font,fill='black');y+=lineh
    for rect,label,lx,ly in deferred_labels:
        draw.rectangle(rect,fill='white');draw.text((lx,ly),label,fill='black',font=small)
    draw.text((35,size[1]-42),'Nét liền: đã có mã triển khai     Nét đứt: tích hợp dự kiến',font=small,fill='black')
    file=ROOT/(name+'.png');im.save(file);return file
def lenh(lines,lineh):return len(lines)*lineh
fn=0
def fig(file,title):
    global fn
    fn+=1;x=p();x.paragraph_format.keep_with_next=True;x.alignment=WD_ALIGN_PARAGRAPH.CENTER;x.add_run().add_picture(str(file),width=Inches(6.65))
    x=p(f'Hình {fn}  {title}','Caption');x.alignment=WD_ALIGN_PARAGRAPH.CENTER

# Cover follows the reference's centered academic title block without borrowing identities.
center('[TÊN TRƯỜNG VÀ KHOA]',13,True,18)
center('ĐỒ ÁN CHUYÊN NGÀNH',13,True)
center('[MÃ HỌC PHẦN]     [MÃ NHÓM]',13,True,32)
x=center('THIẾT KẾ KIẾN TRÚC HỆ THỐNG',20,True,20);x.style=doc.styles['Title']
center('FashionAI',22,True,10)
center('Nền tảng tư vấn phối đồ và cộng đồng thời trang',14,True,25)
center('Phiên bản 1.0',13)
center('Ngày lập 06 tháng 11 năm 2026',13,False,25)
center('Nhóm thực hiện',13,True)
center('[ĐIỀN DANH SÁCH THÀNH VIÊN]',13,False,30)
center('Giảng viên hướng dẫn',13,True)
center('[ĐIỀN HỌ TÊN GIẢNG VIÊN]',13,False,35)
center('Đại diện hội đồng thẩm định',13,True)
center('Họ tên __________________  Chữ ký ______________  Ngày __________',11)
section(0)
h('THÔNG TIN DỰ ÁN')
table(['Thông tin','Nội dung'],[
('Tên viết tắt','FashionAI'),('Tên dự án','Nền tảng tư vấn phối đồ và cộng đồng thời trang'),('Loại tài liệu','Thiết kế kiến trúc hệ thống'),('Phiên bản','1.0'),('Ngày lập','06/11/2026'),('Đơn vị chủ trì','[Điền tên trường và khoa]'),('Giảng viên hướng dẫn','[Điền họ tên]'),('Trưởng nhóm','[Điền họ tên và thông tin liên hệ]'),('Ngày bắt đầu và kết thúc','[Điền theo kế hoạch được phê duyệt]'),('Kho mã nguồn','FashionAI gồm frontend, backend và ai-service')],[1.85,4.94])
h('PHÊ DUYỆT TÀI LIỆU')
p('Các bên dưới đây xem xét tính phù hợp của thiết kế với yêu cầu dự án và xác nhận phiên bản được sử dụng cho việc phát triển.')
table(['Vai trò','Họ và tên','Chữ ký','Ngày'],[('Giảng viên hướng dẫn','[Điền họ tên]','',''),('Trưởng nhóm','[Điền họ tên]','',''),('Đại diện nhóm phát triển','[Điền họ tên]','','')],[1.8,2.4,1.3,1.29])
section(1)
h('LỊCH SỬ SỬA ĐỔI')
table(['Phiên bản','Ngày','Nội dung','Người thực hiện'],[('1.0','06/11/2026','Thiết kế kiến trúc FashionAI','Nhóm dự án')],[.8,1,3.4,1.59])
h('MỤC LỤC')
x=p();fld=OxmlElement('w:fldSimple');fld.set(qn('w:instr'),'TOC \\o "1-2" \\h \\z \\u');x._p.append(fld)
# Front matter titles do not belong in the technical table of contents.
for para in doc.paragraphs:
    if para.style.name.startswith('Heading'):
        ol=OxmlElement('w:outlineLvl');ol.set(qn('w:val'),'9');para._p.get_or_add_pPr().append(ol)
for tocname in ['TOC 1','TOC 2','toc 1','toc 2']:
    if tocname in doc.styles:
        st=doc.styles[tocname];st.font.name='Times New Roman';st.font.size=Pt(11)
        st.paragraph_format.space_after=Pt(0);st.paragraph_format.space_before=Pt(0);st.paragraph_format.line_spacing=1.0
section(2)

h('1 Giới thiệu')
h('1.1 Mục đích',2)
p('Tài liệu mô tả kiến trúc FashionAI phục vụ xây dựng nền tảng gợi ý phối đồ, khám phá sản phẩm và chia sẻ nội dung thời trang. Thiết kế xác định trách nhiệm của giao diện React, API ASP.NET Core, lớp dữ liệu SQL Server và dịch vụ AI FastAPI; đồng thời làm cơ sở phân công phát triển, tích hợp và kiểm thử.')
p('Kiến trúc hiện tại phù hợp với một backend chia lớp và một dịch vụ AI tách tiến trình. Phần danh mục sản phẩm đã có API và lưu trữ dữ liệu; tư vấn phối đồ bằng mô hình AI, quản lý tài khoản đầy đủ, VIP và một số nghiệp vụ cộng đồng là các phần cần hoàn thiện theo thiết kế.')
h('1.2 Phạm vi và đối tượng sử dụng',2)
p('Phạm vi bao gồm chức năng dành cho khách truy cập, người dùng Shopper, người bán Merchant và quản trị viên Admin. Tài liệu trình bày yêu cầu cấp cao, bối cảnh hệ thống, đặc tả tác nhân và ca sử dụng, tiêu chí chất lượng, ràng buộc và ba góc nhìn kiến trúc. Nhóm phát triển sử dụng để triển khai; giảng viên và người kiểm thử sử dụng để đánh giá sự nhất quán của hệ thống.')
h('1.3 Tài liệu tham chiếu',2)
table(['Mã','Tài liệu hoặc mã nguồn','Mục đích'],[
('TL01','README.md và CODEBASE_GUIDE.md','Bối cảnh và hướng dẫn chạy dự án'),('TL02','backend/FashionAI.API/Program.cs và Controllers','Cấu hình, bảo mật và API hiện có'),('TL03','backend/FashionAI.Infrastructure/Data','Hai DbContext và ánh xạ dữ liệu'),('TL04','backend/Database/TU_DIEN_37_BANG.md','Từ điển mô hình dữ liệu lõi'),('TL05','frontend/src/App.jsx và services','Điều hướng, API và luồng dữ liệu giao diện'),('TL06','ai-service/app/api/routes và requirements.txt','Phạm vi dịch vụ AI hiện tại'),('TL07','docker-compose.yml','Bố trí container phát triển')],[.6,3.5,2.69])
h('1.4 Thuật ngữ và cách đọc trạng thái',2)
table(['Thuật ngữ','Ý nghĩa'],[('SPA','Ứng dụng web một trang chạy trên trình duyệt'),('DTO','Đối tượng trao đổi dữ liệu qua biên API'),('EF Core','Thư viện ánh xạ đối tượng và cơ sở dữ liệu'),('JWT','Token mang thông tin định danh được ký số'),('Mock hoặc demo','Xử lý mô phỏng bằng dữ liệu mẫu hoặc lưu cục bộ'),('Đã triển khai','Có mã xử lý tương ứng; không đồng nghĩa đã nghiệm thu vận hành'),('Thiết kế dự kiến','Luồng và yêu cầu sẽ triển khai ở giai đoạn tích hợp')],[1.6,5.19])

h('2 Tổng quan dự án')
h('2.1 Giới thiệu FashionAI',2)
p('FashionAI hỗ trợ người dùng khám phá trang phục theo sở thích, màu sắc, hoàn cảnh sử dụng và thông tin hình thể. Người dùng có thể xem bộ phối đồ, tìm sản phẩm liên quan và tiếp cận nội dung cộng đồng; người bán quản lý sản phẩm, tồn kho và nội dung có gắn sản phẩm. Quản trị viên hướng tới quản lý tài khoản, dữ liệu nền và kiểm duyệt nội dung.')
h('2.2 Động lực nghiệp vụ',2)
h('2.2.1 Vấn đề cần giải quyết',3)
p('Người mua phải tự đối chiếu nhiều sản phẩm để chọn bộ đồ phù hợp với phong cách, ngân sách và hoàn cảnh sử dụng. Nội dung truyền cảm hứng và thông tin mua hàng thường tách rời, làm tăng số bước tìm kiếm. Người bán cần cách mô tả sản phẩm có cấu trúc và kết nối sản phẩm với ảnh phối đồ.')
h('2.2.2 Nhu cầu nghiệp vụ',3)
p('Hệ thống cần tập trung dữ liệu sản phẩm, cho phép khám phá bằng từ khóa và màu sắc, đồng thời tạo nền tảng cá nhân hóa gợi ý. Nội dung cộng đồng cần liên kết sản phẩm cụ thể để người xem chuyển tới nơi mua. Dữ liệu tương tác và phản hồi là đầu vào cho việc cải thiện chất lượng gợi ý trong các giai đoạn sau.')
h('2.2.3 Mục tiêu dự án',3)
p('Mục tiêu là hình thành trải nghiệm liền mạch từ cung cấp sở thích đến nhận gợi ý và khám phá sản phẩm. Backend quản lý quyền truy cập và tính nhất quán dữ liệu; dịch vụ AI xử lý tác vụ mô hình riêng biệt. Phạm vi đầu tiên ưu tiên danh mục sản phẩm, bộ phối đồ có ghim và một luồng tư vấn có thể tích hợp từng bước.')
h('2.3 Nhóm phát triển',2)
table(['Hạng mục','Người phụ trách'],[('Trưởng nhóm và điều phối','[Điền họ tên]'),('Giao diện React','[Điền họ tên]'),('Backend và tích hợp','[Điền họ tên]'),('Dữ liệu và migration','[Điền người được phân công]'),('AI và kiểm thử','[Điền họ tên]')],[3.1,3.69])

h('3 Các yếu tố chi phối kiến trúc')
h('3.1 Yêu cầu chức năng cấp cao',2)
table(['Mã','Yêu cầu','Trạng thái'],[
('FR01','Đăng ký, đăng nhập và quản lý hồ sơ','UI demo; đăng nhập catalog Development có JWT'),('FR02','Tra cứu sản phẩm, danh mục và bộ phối đồ','Có API danh mục và catalog'),('FR03','Quản lý sản phẩm, ảnh, giá và tồn kho','Có API, kiểm tra quyền và dữ liệu'),('FR04','Gợi ý sản phẩm theo từ khóa và màu','Có thuật toán metadata và RGB'),('FR05','Tư vấn phối đồ cá nhân hóa bằng AI','UI dùng mock; FastAPI trả 501'),('FR06','Chia sẻ, thích, bình luận, lưu và báo cáo','UI và mô hình dữ liệu; chưa có API đầy đủ'),('FR07','Quản lý nội dung phối đồ có ghim sản phẩm','Có API catalog looks'),('FR08','VIP và hạn mức yêu cầu AI','Giao diện và mô hình; chưa có thanh toán thật'),('FR09','Quản trị tài khoản, kiểm duyệt và thống kê','Màn hình demo và mô hình dữ liệu'),('FR10','Quản lý chiến dịch và đo tương tác','Màn hình demo và mô hình dữ liệu')],[.65,3.55,2.59])
h('3.2 Bối cảnh hệ thống',2)
context=diagram('context',[
((40,70,390,220),'Khách truy cập\nKhám phá sản phẩm',False),((40,340,390,490),'Shopper\nCá nhân hóa và chia sẻ',True),((40,610,390,760),'Merchant và Admin\nQuản lý và kiểm duyệt',False),((610,300,1010,570),'FashionAI\nWeb và API\nDữ liệu thời trang',False),((1200,80,1560,240),'Dịch vụ AI\nFastAPI và mô hình',True),((1200,560,1560,740),'Website bán hàng\nMở liên kết mua',False)],[(0,3,'Tra cứu',False),(1,3,'Hồ sơ và tư vấn',True),(2,3,'Quản lý',False),(3,4,'Tích hợp AI',True),(3,5,'Liên kết ngoài',False)])
fig(context,'Bối cảnh FashionAI và các tác nhân liên quan')
p('Trình duyệt là điểm truy cập của các vai trò. Backend cung cấp dữ liệu catalog và bảo vệ thao tác ghi. FastAPI được đặt ở biên dịch vụ nội bộ trong kiến trúc đích; frontend không gọi trực tiếp các tác vụ AI được bảo vệ. Liên kết mua hàng đưa người dùng sang website ngoài; hệ thống hiện chưa có quy trình đặt hàng và giao nhận nội bộ.')
h('3.3 Đặc tả tác nhân',2)
actors=[
('E01','Khách truy cập','Xem nội dung công khai và tìm sản phẩm.','Cung cấp từ khóa hoặc bộ lọc.','Có trình duyệt và kết nối mạng.','UC03, UC04, UC11'),
('E02','Shopper','Người dùng hướng tới sử dụng tư vấn và tham gia cộng đồng.','Cung cấp hồ sơ, sở thích và nội dung chia sẻ.','Đăng nhập đối với thao tác cá nhân; đồng ý xử lý ảnh khi dùng AI.','UC01–UC08, UC12–UC14'),
('E03','Merchant','Người bán quản lý danh mục và nội dung phối đồ.','Cung cấp thông tin sản phẩm, nguồn ảnh và đường dẫn mua.','Có quyền Merchant; API hiện có tài khoản catalog cục bộ.','UC02, UC09–UC12, UC15'),
('E04','Admin','Quản trị viên quản lý nền tảng và kiểm duyệt theo thiết kế.','Cung cấp quyết định kiểm duyệt và dữ liệu nền.','Có quyền Admin hợp lệ tại backend khi nghiệp vụ được tích hợp.','UC02, UC09, UC10, UC16–UC18'),
('E05','Dịch vụ AI','Dịch vụ dự kiến phân tích ảnh và chấm điểm tương đồng.','Trả kết quả theo schema và phiên bản mô hình.','Nhận yêu cầu từ .NET API sau xác thực; model được nạp thành công.','UC05, UC06'),
('E06','Website bán hàng ngoài','Điểm đến của liên kết mua sản phẩm.','Cung cấp trang sản phẩm theo URL.','URL hợp lệ; tính khả dụng do bên ngoài quản lý.','UC11')]
for id,title,desc,provide,require,ucs in actors:
    matrix('Đặc tả tác nhân '+title,[('Mã',id),('Tên',title),('Mô tả',desc),('Đầu vào hoặc trách nhiệm',provide),('Điều kiện tham gia',require),('Ca sử dụng liên quan',ucs)])
h('3.4 Danh mục ca sử dụng',2)
p('Các ca sử dụng dưới đây mô tả hành vi đích và ghi riêng mức triển khai hiện tại. Luồng dự kiến là cơ sở phát triển và nghiệm thu, không phải xác nhận tính năng đã hoạt động trên môi trường thực tế.')
ucs=[
('UC01','Đăng ký tài khoản','E02','Người dùng chưa có tài khoản.','1. Mở trang đăng ký.\n2. Nhập thông tin bắt buộc và xác nhận mật khẩu.\n3. Hệ thống kiểm tra dữ liệu và trùng email.\n4. Tạo tài khoản theo cơ chế đăng ký chính thức.','Có tài khoản mới theo luồng thiết kế.','Email trùng hoặc dữ liệu không hợp lệ: giữ dữ liệu hợp lệ và hiển thị lỗi.','Frontend đang đăng ký demo; chưa có API đăng ký tài khoản đầy đủ.'),
('UC02','Đăng nhập và đăng xuất','E02, E03, E04','Có thông tin đăng nhập hợp lệ.','1. Nhập email và mật khẩu.\n2. Frontend gọi API đăng nhập.\n3. Backend kiểm tra và cấp JWT.\n4. Mở khu vực phù hợp; khi đăng xuất xóa phiên phía trình duyệt.','Phiên được tạo hoặc kết thúc phía client.','Sai thông tin trả 401; quá 10 lần/phút trên limiter đăng nhập trả 429.','catalog-login chỉ có trong Development; Shopper và Admin còn nhánh demo. Chưa có cơ chế thu hồi token phía server.'),
('UC03','Tra cứu danh sách sản phẩm','E01, E02','Có sản phẩm catalog công khai.','1. Mở khu khám phá sản phẩm.\n2. Nhập từ khóa hoặc tag.\n3. Gọi GET /api/v1/catalog/products.\n4. Hiển thị sản phẩm đang hoạt động và không phải dữ liệu mẫu.','Hiển thị danh sách phù hợp.','Không có kết quả: hiển thị trạng thái rỗng; lỗi mạng: cho phép thử lại.','Có mã API DiscoverAsync; tìm kiếm chuẩn hóa dấu tiếng Việt.'),
('UC04','Nhận gợi ý theo từ khóa hoặc màu','E01, E02','Có catalog với màu và metadata hợp lệ.','1. Nhập từ khóa, chọn màu hoặc một sản phẩm.\n2. Gọi GET /api/v1/catalog/suggestions.\n3. Backend chấm điểm metadata và độ gần màu RGB.\n4. Trả danh sách đã xếp hạng theo giới hạn cấu hình.','Nhận sản phẩm gợi ý và lý do.','Màu sai định dạng trả 400; mã sản phẩm không tồn tại trả lỗi tương ứng.','Đã có thuật toán metadata-and-color; chưa dùng CLIP hoặc Gemini.'),
('UC05','Phân tích hình thể từ ảnh','E02, E05','Đã đăng nhập, có ảnh được phép sử dụng và chấp thuận xử lý.','1. Người dùng tải ảnh.\n2. .NET API xác thực, kiểm tra ảnh và hạn mức.\n3. API gửi yêu cầu FastAPI.\n4. Dịch vụ dự kiến trích đặc trưng và phân loại hình thể.\n5. Trả kết quả kèm mức tin cậy.','Kết quả gắn với yêu cầu và người dùng.','Ảnh lỗi hoặc không đủ điều kiện: yêu cầu ảnh khác; dịch vụ chưa sẵn sàng: báo lỗi, không tạo kết quả giả.','Thiết kế dự kiến; POST /analyze-body đang trả 501.'),
('UC06','Tạo gợi ý phối đồ cá nhân hóa','E02, E05','Có hồ sơ thời trang và yêu cầu hợp lệ.','1. Chọn phong cách, dịp sử dụng, ngân sách và số gợi ý.\n2. API kiểm tra quyền và số lượt.\n3. Lọc ứng viên sản phẩm.\n4. Dịch vụ AI dự kiến chấm điểm; sinh giải thích khi tích hợp.\n5. Lưu lần chạy và trả kết quả.','Có bộ phối đồ, sản phẩm liên quan và lý do.','Hết hạn mức: từ chối; timeout: hủy hoặc ghi lỗi; không có ứng viên: trả trạng thái rỗng.','getRecommendations đang trả mockOutfits; /clip-score trả 501; chưa có proxy .NET cho luồng này.'),
('UC07','Lưu bộ phối đồ và gửi phản hồi','E02','Đăng nhập và có kết quả gợi ý.','1. Chọn lưu hoặc đánh giá một kết quả.\n2. Backend xác minh kết quả thuộc phạm vi được phép.\n3. Ghi SavedOutfit hoặc AiFeedback.\n4. Xác nhận và cập nhật giao diện.','Dữ liệu lưu hoặc phản hồi được gắn đúng lần chạy.','Item không thuộc run: từ chối; gửi lặp: áp dụng quy tắc chống trùng.','Có entity và ràng buộc dữ liệu; chưa có API nghiệp vụ hoàn chỉnh.'),
('UC08','Cập nhật hồ sơ thời trang','E02','Đã đăng nhập.','1. Mở hồ sơ cá nhân.\n2. Nhập thông tin và sở thích thời trang.\n3. Kiểm tra ngân sách, định dạng và phạm vi dữ liệu.\n4. Lưu hồ sơ và các phong cách liên quan.','Hồ sơ mới được dùng cho yêu cầu tiếp theo.','Ngân sách tối đa nhỏ hơn tối thiểu: từ chối và chỉ rõ trường lỗi.','Hiện cập nhật theo phiên demo; có UserProfile và FashionProfile trong mô hình lõi.'),
('UC09','Quản lý sản phẩm','E03, E04','Có JWT với Role Merchant hoặc Admin.','1. Mở danh sách và chọn thêm hoặc sửa.\n2. Nhập tên, giá, SKU, danh mục, ảnh và liên kết mua.\n3. API kiểm tra DTO và quy tắc nghiệp vụ.\n4. Ghi Products và FashionProductDetails.\n5. Trả dữ liệu sau lưu.','Sản phẩm được tạo, sửa hoặc xóa theo quyền.','Thiếu token trả 401; sai vai trò trả 403; dữ liệu không hợp lệ trả 400; xung đột tùy quy tắc dịch vụ.','Có ProductsController và CatalogProductService; đây là mô hình catalog riêng.'),
('UC10','Quản lý danh mục và tồn kho','E03, E04','Có quyền quản lý và đối tượng tồn tại.','1. Chọn danh mục hoặc sản phẩm.\n2. Cập nhật thông tin; với tồn kho gửi stock và expectedStock.\n3. Backend cập nhật có điều kiện.\n4. Trả trạng thái mới.','Danh mục hoặc tồn kho được cập nhật nhất quán.','Tồn kho bị phiên khác sửa trả 409; đối tượng không tồn tại trả 404.','Có CategoriesController và cập nhật tồn kho bằng ExecuteUpdateAsync.'),
('UC11','Xem chi tiết và mở liên kết mua hàng','E01, E02, E06','Sản phẩm có URL mua hàng hợp lệ.','1. Xem chi tiết từ danh sách hoặc ghim ảnh.\n2. Chọn liên kết mua.\n3. Client kiểm tra giao thức http hoặc https.\n4. Mở trang sản phẩm bên ngoài.','Người dùng được chuyển tới điểm bán.','URL không hợp lệ hoặc trang ngoài không hoạt động: thông báo phù hợp.','Có StoreUrl và kiểm tra shopUrl; không có đặt hàng hoặc thanh toán sản phẩm nội bộ.'),
('UC12','Đăng ảnh phối đồ có ghim sản phẩm','E03, E04','JWT hợp lệ; sản phẩm đang hiển thị và có liên kết thật.','1. Nhập tiêu đề, chú thích và ảnh.\n2. Ghim sản phẩm với tọa độ X, Y.\n3. API kiểm tra sản phẩm và không ghim trùng.\n4. Lưu look và pins trong catalog.\n5. Trả ảnh phối đồ đã gắn sản phẩm.','Bộ phối đồ xuất hiện trên danh sách công khai.','Ghim trùng hoặc dùng sản phẩm mẫu trả 400; sửa hoặc xóa nội dung khác chủ sở hữu trả 403.','Có CatalogController và CatalogExperienceService; X và Y được ràng buộc từ 0 đến 1.'),
('UC13','Đăng bài và tương tác cộng đồng','E02','Đã đăng nhập khi tạo nội dung hoặc tương tác.','1. Tạo bài và chọn ảnh hoặc hashtag.\n2. Kiểm tra nội dung và quyền.\n3. Lưu bài hoặc tương tác thích, bình luận, lưu.\n4. Cập nhật bảng tin và số tương tác.','Nội dung hoặc tương tác được ghi nhận.','Nội dung không hợp lệ hoặc tài khoản bị hạn chế: từ chối; lỗi mạng: cho phép thử lại.','Có giao diện cộng đồng và mô hình posts; phần tương tác còn dữ liệu demo hoặc cục bộ.'),
('UC14','Đăng ký gói VIP và quản lý lượt AI','E02','Đã đăng nhập và chọn một gói đang áp dụng.','1. Xem quyền lợi và thời hạn gói.\n2. Xác nhận đăng ký.\n3. Sau xác nhận hợp lệ của cơ chế thanh toán chính thức, cấp subscription và credit.\n4. Ghi sổ giao dịch lượt AI.','Gói và số lượt được cập nhật một lần theo giao dịch hợp lệ.','Xác nhận lặp không được cấp thêm lượt; thất bại không kích hoạt gói.','UI checkout và mô hình VipPlan, VipSubscription, AiCreditTransaction; chưa có cổng thanh toán tích hợp.'),
('UC15','Quản lý chiến dịch sản phẩm','E03','Merchant có sản phẩm và quyền sử dụng chức năng.','1. Chọn sản phẩm và thời gian chiến dịch.\n2. Lưu bản nháp hoặc gửi xử lý theo quy trình.\n3. Ghi lần hiển thị và nhấp chuột.\n4. Tổng hợp chỉ số theo chiến dịch.','Chiến dịch có trạng thái và dữ liệu đo lường.','Thời gian kết thúc không sau bắt đầu: từ chối; sản phẩm không thuộc phạm vi quản lý: từ chối.','Có entity Campaign và màn hình mock; chưa có API đầy đủ.'),
('UC16','Quản lý tài khoản và người bán','E04','Admin đã được xác thực và phân quyền.','1. Tìm tài khoản hoặc hồ sơ người bán.\n2. Xem thông tin được phép.\n3. Phê duyệt, khóa hoặc đổi trạng thái theo quy tắc.\n4. Ghi dấu vết thao tác quản trị.','Trạng thái được thay đổi và có lịch sử.','Không đủ quyền hoặc thao tác không hợp lệ: từ chối; xung đột trạng thái: tải lại dữ liệu.','Có màn hình AdminAccountsPage và mô hình; chưa có API quản trị tài khoản đầy đủ.'),
('UC17','Tiếp nhận báo cáo và kiểm duyệt','E02, E04','Có bài viết hoặc bình luận cần báo cáo.','1. Người dùng chọn đối tượng và lý do.\n2. Tạo báo cáo gắn đúng một loại đối tượng.\n3. Admin xem xét và quyết định.\n4. Ghi AdminModerationAction và trạng thái xử lý.','Báo cáo được giải quyết có truy vết.','Thiếu đối tượng, đối tượng không tồn tại hoặc thiếu quyền: từ chối.','Có ràng buộc Report và màn hình kiểm duyệt mock; chưa có API đầy đủ.'),
('UC18','Xem thống kê và cấu hình hệ thống','E03, E04','Có quyền tương ứng với phạm vi dữ liệu.','1. Chọn kỳ báo cáo hoặc mở cấu hình cửa hàng.\n2. Tải dữ liệu.\n3. Khi lưu cấu hình, gửi revision hiện tại.\n4. Backend kiểm tra phiên bản trước khi cập nhật.','Hiển thị chỉ số hoặc lưu cấu hình nhất quán.','Revision cũ trả 409; không có dữ liệu hiển thị trạng thái rỗng.','Cấu hình cửa hàng có API và concurrency token; dashboard và tài chính vẫn dùng mock.')]
for id,title,entities,pre,flow,post,alt,status in ucs:
    matrix('Ca sử dụng '+id+' '+title,[('Mã và tên',id+' '+title),('Tác nhân',entities),('Tiền điều kiện',pre),('Luồng chính',flow),('Hậu điều kiện',post),('Luồng thay thế và lỗi',alt),('Mức triển khai',status)])

h('3.5 Thuộc tính chất lượng',2)
p('Các chỉ số sau là mục tiêu kiểm thử đề xuất cho kiến trúc đích. Chúng cần được đo trên môi trường có cấu hình xác định và bộ dữ liệu đại diện trước khi sử dụng làm kết quả nghiệm thu.')
qas=[
('QA01','Hiệu năng tra cứu','100 người dùng đồng thời tra cứu sản phẩm.','Người dùng công khai.','Môi trường kiểm thử, catalog 10.000 sản phẩm.','API tra cứu và SQL Server.','Trả danh sách và duy trì giới hạn truy vấn.','p95 không quá 2 giây; tỷ lệ lỗi dưới 1% trong 10 phút.'),
('QA02','Bảo mật và phân quyền','Yêu cầu ghi không có token, token lỗi hoặc sai vai trò.','Client không được cấp quyền.','API đang hoạt động.','JWT middleware và controller.','Từ chối truy cập, không thay đổi dữ liệu và không lộ lỗi nội bộ.','100% ca kiểm thử quyền âm trả 401 hoặc 403; không có thao tác ghi trái phép.'),
('QA03','Tính nhất quán dữ liệu','Hai phiên đồng thời sửa tồn kho hoặc cấu hình.','Merchant hoặc Admin.','Cùng đọc một giá trị stock hoặc revision.','CatalogExperienceService và SQL Server.','Chỉ một cập nhật hợp lệ; phiên dùng dữ liệu cũ nhận xung đột.','Không mất cập nhật; phiên thua nhận 409 trong toàn bộ ca kiểm thử đồng thời.'),
('QA04','Khả năng chịu lỗi AI','Dịch vụ AI timeout hoặc không sẵn sàng.','Lỗi dịch vụ nội bộ.','Kiến trúc đã tích hợp AI.','.NET proxy và FastAPI.','Hủy yêu cầu đúng hạn, báo lỗi an toàn và không tạo kết quả thành công giả.','Timeout AI cấu hình ban đầu 30 giây; catalog vẫn truy cập được; không trừ lượt hai lần khi thử lại.'),
('QA05','Khả năng phục hồi','Backend hoặc database khởi động lại.','Lỗi tiến trình hoặc bảo trì.','Môi trường triển khai có sao lưu.','Container API, SQL Server và volume.','Tái kết nối hoặc phục hồi từ bản sao lưu đã xác minh.','Mục tiêu RTO 4 giờ, RPO 24 giờ; kiểm thử phục hồi theo chu kỳ phát hành.'),
('QA06','Khả năng bảo trì','Thay thuật toán gợi ý hoặc cấu trúc trả kết quả.','Nhóm phát triển.','Một phiên bản tích hợp mới.','Core contracts, Infrastructure và AI service.','Thay implementation sau abstraction, giữ contract hoặc tăng phiên bản API.','Build các project thành công; kiểm thử hợp đồng và hồi quy catalog không lỗi.')]
for id,title,stim,source,env,artifact,response,measure in qas:
    matrix('Kịch bản chất lượng '+id,[('Thuộc tính',title),('Kích thích',stim),('Nguồn kích thích',source),('Môi trường',env),('Thành phần chịu tác động',artifact),('Phản ứng mong đợi',response),('Thước đo',measure)])

h('4 Các ràng buộc')
h('4.1 Ràng buộc nghiệp vụ',2)
p('Phạm vi triển khai phải bám kế hoạch và nguồn lực do nhóm phê duyệt. Thông tin trường, học phần, thành viên và mốc bàn giao được quản lý trong hồ sơ dự án. Giao diện VIP và thống kê không được dùng làm bằng chứng về thanh toán hay doanh thu thực tế khi backend tương ứng chưa hoàn thành.')
p('Ảnh người dùng, thông tin hình thể và sở thích chỉ được xử lý cho mục đích được người dùng đồng ý. Nội dung sản phẩm cần có quyền sử dụng ảnh và đường dẫn mua hợp lệ. Kết quả tư vấn thời trang không phải đánh giá y khoa hoặc cam kết về độ vừa vặn của sản phẩm.')
h('4.2 Ràng buộc kỹ thuật',2)
table(['Hạng mục','Ràng buộc'],[('Frontend','JavaScript, React 19, Vite 8, React Router 7, Tailwind 4 và Axios theo manifest'),('Backend','C# và ASP.NET Core net10.0; giữ API, Core, Infrastructure'),('Cơ sở dữ liệu','SQL Server 2022 và EF Core; hai DbContext có mô hình và lịch sử migration riêng'),('AI runtime','Python và FastAPI; YOLOv8, CLIP, Gemini là định hướng chưa tích hợp'),('Redis','Có service hạ tầng trong Compose; chưa có xử lý cache nghiệp vụ'),('Giao tiếp','REST JSON; luồng AI bảo vệ phải đi qua .NET API'),('Cấu hình','Địa chỉ dịch vụ, connection string và khóa qua môi trường hoặc cấu hình phù hợp'),('Migration','Phân công một người sở hữu; xác minh connection trước khi cập nhật')],[1.35,5.44])
h('4.3 Môi trường và tài nguyên',2)
p('Môi trường phát triển sử dụng Node.js và .NET SDK theo hướng dẫn dự án, SQL Server, Docker Compose khi chạy container và trình duyệt web hiện đại. AI service có Dockerfile riêng nhưng chưa được khai báo trong Compose. Số thành viên, ngân sách hạ tầng và nhu cầu GPU cần được chốt theo kế hoạch; không mặc định mọi máy phát triển có thể chạy mô hình AI.')
h('4.4 Giới hạn phiên bản hiện tại',2)
p('Chưa có pipeline mô hình AI hoạt động xuyên suốt từ trình duyệt tới backend và FastAPI. Health endpoint .NET mới kiểm tra tiến trình, chưa kiểm tra kết nối SQL Server hoặc Redis. Chưa có cơ chế tài khoản chính thức dùng chung cho các vai trò, thanh toán VIP thật, phân tích doanh thu thật hoặc pipeline giám sát và triển khai tự động được xác nhận trong cấu hình đang xét.')

h('5 Kiến trúc tổng thể')
h('5.1 Góc nhìn thành phần và kết nối',2)
h('5.1.1 Sơ đồ container',3)
container=diagram('containers',[
((490,30,1100,150),'Trình duyệt\nReact SPA và Axios',False),((470,320,1120,490),'ASP.NET Core API\nController và JWT\nCatalog services',False),((30,650,470,820),'SQL Server\nAppDbContext\nCatalogDbContext',False),((600,650,1000,820),'Redis\nHạ tầng chưa dùng',True),((1170,620,1570,820),'FastAPI\n/analyze-body\n/clip-score',True)],[(0,1,'REST JSON',False),(1,2,'EF Core',False),(1,3,'Cache dự kiến',True),(1,4,'HTTP nội bộ dự kiến',True)])
fig(container,'Các container và kết nối giữa các thành phần')
p('React chịu trách nhiệm hiển thị, điều hướng và trạng thái tương tác. Axios gom cấu hình gọi API. .NET API xử lý HTTP, xác thực JWT, kiểm tra DTO và gọi abstraction nghiệp vụ. Infrastructure triển khai truy cập dữ liệu và dịch vụ catalog; SQL Server lưu dữ liệu bền vững. FastAPI tách vòng đời mô hình AI khỏi backend; Redis mới có mặt ở mức hạ tầng.')
h('5.1.2 Vai trò và trách nhiệm',3)
table(['Thành phần','Trách nhiệm','Đặc điểm hiện tại'],[('React frontend','Trang người dùng, merchant, admin; trạng thái và gọi API','Kết hợp API thật với luồng demo'),('FashionAI.API','Biên HTTP, JWT, CORS, DI và lỗi','Có ba controller catalog và health'),('FashionAI.Core','Entity, DTO, interface và hợp đồng','Không phụ thuộc EF hoặc ASP.NET'),('FashionAI.Infrastructure','DbContext, mapping, migration và dịch vụ catalog','Triển khai hai service và hai context'),('FashionAI.DatabaseTools','Công cụ hỗ trợ kiểm tra database development','Không phải dịch vụ phục vụ request'),('FastAPI','Biên dịch vụ phân tích ảnh và scoring','Health có mã; hai endpoint AI trả 501'),('SQL Server','Dữ liệu quan hệ và ràng buộc','Hai mô hình cùng loại provider'),('Redis','Cache hoặc điều phối dự kiến','Chưa có client nghiệp vụ được tích hợp')],[1.6,2.75,2.44])
h('5.1.3 Luồng quản lý sản phẩm hiện tại',3)
p('Merchant gửi thông tin qua giao diện sản phẩm. Axios đính kèm token catalog; ProductsController yêu cầu Role Merchant hoặc Admin, kiểm tra DTO rồi gọi ICatalogProductService. CatalogProductService ánh xạ và lưu dữ liệu qua CatalogDbContext, sau đó trả CatalogProductResponse trong ApiResponse<T>. Truy vấn công khai được cho phép riêng ở các action đọc.')
p('Thao tác tồn kho dùng PATCH /api/v1/products/{id}/stock với stock và expectedStock. Backend cập nhật theo điều kiện giá trị cũ; nếu sản phẩm vẫn tồn tại nhưng điều kiện không còn đúng, trả 409. Cấu hình cửa hàng dùng Revision làm concurrency token để phát hiện cập nhật cạnh tranh.')
h('5.1.4 Luồng tư vấn AI dự kiến',3)
ai=diagram('ai-flow',[
((30,90,400,260),'React\nẢnh và sở thích',False),((615,90,1045,260),'.NET API\nXác thực và hạn mức',True),((1180,90,1570,260),'FastAPI\nPhân tích và scoring',True),((1180,500,1570,710),'Dữ liệu ứng viên\nModel và phiên bản',True),((600,500,1050,710),'SQL Server\nRequest, run, item\nCredit và feedback',True),((30,500,420,710),'Giao diện kết quả\nLưu và phản hồi',True)],[(0,1,'Yêu cầu',True),(1,2,'HTTP nội bộ',True),(3,2,'Đầu vào',True),(2,4,'Qua API .NET',True),(4,5,'DTO qua API',True)])
fig(ai,'Luồng tư vấn AI trong kiến trúc đích')
p('Backend đích tạo mã yêu cầu, kiểm tra người dùng và hạn mức, chọn ứng viên theo metadata rồi gọi FastAPI qua HttpClient có timeout và cancellation. Dịch vụ AI trả điểm và thông tin phiên bản; backend kiểm tra các mã sản phẩm trước khi lưu run, item và trả kết quả. Giải thích bằng Gemini chỉ được kích hoạt sau khi có tích hợp thực tế và cấu hình phù hợp.')
p('Trừ lượt AI phải gắn với giao dịch nghiệp vụ có khả năng chống xử lý lặp. Lần thử lại của cùng yêu cầu không được cấp hoặc trừ lượt hai lần. Trạng thái yêu cầu cần phân biệt chờ, đang xử lý, thành công, thất bại và bị hủy; đây là yêu cầu tích hợp tiếp theo, chưa phải hành vi của endpoint hiện có.')
h('5.1.5 Hợp đồng API đang có',3)
table(['Nhóm API','Phương thức và đường dẫn','Quyền'],[('Sức khỏe','GET /api/v1/health','Công khai'),('Đăng nhập local','POST /api/v1/auth/catalog-login','Development; limiter 10/phút'),('Sản phẩm','GET /api/v1/products và /{id}','Công khai'),('Sản phẩm','POST, PUT /{id}, DELETE /{id}','Merchant hoặc Admin'),('Tồn kho','PATCH /api/v1/products/{id}/stock','Merchant hoặc Admin'),('Danh mục','/api/v1/categories','Theo action và phân quyền controller'),('Khám phá và gợi ý','GET /api/v1/catalog/products và /suggestions','Công khai'),('Cấu hình cửa hàng','GET, PUT /api/v1/catalog/settings','GET công khai; PUT có quyền'),('Ảnh phối đồ','GET, POST /api/v1/catalog/looks; PUT, DELETE /{id}','Đọc công khai; ghi có quyền và kiểm tra chủ sở hữu')],[1.25,3.55,1.99])
p('API nghiệp vụ trả envelope gồm success, message, data và errors. Mã HTTP phản ánh kết quả: 200/201 thành công, 400 sai dữ liệu, 401 thiếu hoặc sai token, 403 không đủ quyền, 404 không tồn tại, 409 xung đột, 429 vượt giới hạn và 500 lỗi bất ngờ. Health endpoint dùng phản hồi health check riêng; FastAPI hiện dùng detail cho lỗi 501.')

h('5.2 Góc nhìn module',2)
h('5.2.1 Phân chia mã nguồn',3)
modules=diagram('modules',[
((40,70,470,250),'frontend/src\nPages, layouts\nContexts, services',False),((600,70,1020,250),'FashionAI.API\nControllers\nComposition root',False),((600,390,1020,550),'FashionAI.Core\nEntities và contracts',False),((1130,70,1570,250),'Infrastructure\nCatalog services\nData và migrations',False),((1130,650,1570,820),'ai-service/app\nRoutes, schemas\nModels, services TODO',True),((40,650,470,820),'DatabaseTools\nKiểm tra mô hình\nCông cụ development',False)],[(0,1,'HTTP',False),(1,2,'Tham chiếu',False),(1,3,'Đăng ký DI',False),(3,2,'Tham chiếu',False),(1,4,'Tích hợp dự kiến',True),(5,2,'Mô hình',False)])
fig(modules,'Module mã nguồn và hướng phụ thuộc')
p('Core giữ entity và interface để tách hợp đồng khỏi triển khai lưu trữ. API tham chiếu Core để gọi nghiệp vụ và Infrastructure để đăng ký implementation tại composition root. Infrastructure dùng EF Core và triển khai các interface catalog. Không thêm tầng Application riêng trong cấu trúc hiện tại. Dịch vụ AI có thể phát triển độc lập nhưng phải tuân thủ hợp đồng được thống nhất với backend.')
h('5.2.2 Module nghiệp vụ',3)
table(['Module','Trách nhiệm','Thành phần dữ liệu tiêu biểu'],[('Tài khoản và hồ sơ','Định danh, vai trò và sở thích','User, UserRole, UserProfile, FashionProfile'),('Catalog','Sản phẩm, phân loại, kho và metadata','CatalogProduct, CatalogCategory, FashionProductDetails'),('Nội dung catalog','Ảnh phối đồ có ghim và cấu hình cửa hàng','CatalogLook, CatalogLookPin, CatalogStoreSettings'),('Cộng đồng lõi','Bài đăng, tương tác, theo dõi và báo cáo','Post, Comment, Follow, Report'),('Tư vấn AI','Yêu cầu, lần chạy, kết quả và phản hồi','AiAnalysisRequest, AiRecommendationRun, AiFeedback'),('VIP và lượt AI','Gói, đăng ký và sổ biến động lượt','VipPlan, VipSubscription, AiCreditTransaction'),('Người bán và chiến dịch','Hồ sơ bán hàng và đo tương tác','Merchant, Campaign, CampaignClick'),('Quản trị','Kiểm duyệt và truy vết quyết định','AdminModerationAction')],[1.35,2.25,3.19])
h('5.2.3 Thiết kế dữ liệu và hai DbContext',3)
p('AppDbContext định nghĩa 37 DbSet cho mô hình FashionAI lõi. FashionModelConfiguration phân chia cấu hình theo Account, Community, Commerce và Recommendation, đặt schema dbo, tên bảng snake_case và chuyển tên cột sang snake_case. Mô hình này không đồng nhất với mô hình catalog hiện phục vụ các API sản phẩm.')
p('CatalogDbContext ánh xạ schema catalog kế thừa với dbo.Products, dbo.Categories, FashionProductDetails, CatalogLooks, CatalogLookPins và CatalogStoreSettings. Các cột ProductId, ProductName, CategoryId và CategoryName được ánh xạ riêng. Hai context có thể nhận cùng connection string trong cấu hình API nhưng sử dụng lịch sử migration riêng, trong đó catalog dùng __CatalogMigrationsHistory. Cần xác minh bảng đích và các khác biệt tên chữ hoa chữ thường trước khi triển khai trên database dùng collation không phân biệt hoa thường.')
table(['Nhóm mô hình lõi','Các bảng'],[('Tài khoản và phong cách','users, roles, user_roles, password_reset_tokens, user_profiles, fashion_profiles, fashion_profile_styles, styles'),('Cộng đồng','follows, posts, post_products, post_saves, post_likes, comments, post_images, hashtags, post_hashtags, reports'),('VIP và lượt','vip_plans, vip_subscriptions, ai_credit_transactions'),('Người bán và sản phẩm','merchants, product_categories, products, product_images, external_products'),('Chiến dịch','campaigns, campaign_products, campaign_impressions, campaign_clicks'),('Gợi ý và phản hồi','ai_analysis_requests, ai_recommendation_runs, ai_recommendation_items, ai_feedback, saved_outfits, ai_recommendation_events'),('Quản trị','admin_moderation_actions')],[1.6,5.19])
h('5.2.4 Quan hệ và tính toàn vẹn',3)
p('Một User có một UserProfile và một FashionProfile theo unique index; UserRole và FashionProfileStyle biểu diễn quan hệ nhiều nhiều bằng khóa ghép. Post liên kết ảnh, hashtag, sản phẩm và tương tác. Report bắt buộc trỏ đúng một bài viết hoặc một bình luận. Phần lớn quan hệ lõi dùng DeleteBehavior.NoAction để tránh xóa dây chuyền ngoài ý muốn.')
p('Trong mô hình gợi ý, AiAnalysisRequest chứa yêu cầu, AiRecommendationRun chứa phiên chạy và AiRecommendationItem chứa từng kết quả xếp hạng. Một item phải trỏ đúng sản phẩm nội bộ hoặc sản phẩm ngoài theo check constraint. Khóa liên kết ghép item và run giúp feedback và event gắn với đúng lần chạy; JSON được kiểm tra bằng ISJSON. Giá trị tiền trong mô hình dùng decimal(18,2), thời gian tạo thường dùng SYSUTCDATETIME().')
p('CatalogLookPin có khóa duy nhất theo LookId và ProductId, tọa độ từ 0 đến 1 và quan hệ hạn chế xóa sản phẩm đang được ghim. FashionProductDetails có quan hệ một một với CatalogProduct và SKU duy nhất. Các quy tắc cơ sở dữ liệu bổ sung cho kiểm tra ở DTO và service, không thay thế kiểm tra quyền truy cập.')

h('5.3 Góc nhìn phân bổ và triển khai',2)
h('5.3.1 Môi trường phát triển hiện tại',3)
allocation=diagram('allocation',[
((450,30,1130,170),'Máy người dùng\nTrình duyệt web',False),((450,320,1130,470),'Docker frontend\nNginx và React\nlocalhost:3000',False),((450,620,1130,790),'Docker backend\nHost 5000 → container 8080',False),((30,620,340,790),'SQL Server\nHost 1433\nVolume riêng',False),((1240,620,1560,790),'Redis\nHost 6379',True),((1240,290,1570,470),'AI service\nDockerfile riêng\nChưa vào Compose',True)],[(0,1,'HTTP local',False),(0,2,'API localhost:5000',False),(2,3,'sqlserver:1433',False),(2,4,'Cấu hình',True),(2,5,'Tích hợp dự kiến',True)],size=(1600,940))
fig(allocation,'Phân bổ dịch vụ trong môi trường phát triển')
p('Compose khai báo frontend, backend, sqlserver và redis. Frontend được build thành tài nguyên tĩnh phục vụ bằng Nginx; trình duyệt gọi API qua địa chỉ công khai phù hợp với môi trường. Các tên sqlserver và redis dùng trong mạng Docker, không dùng trực tiếp từ trình duyệt. SQL Server lưu vào volume sqlserver_data. Volume MySQL cũ db_data được giữ lại theo cấu hình và không được coi là nguồn dữ liệu SQL Server.')
h('5.3.2 Phân bổ môi trường đích',3)
p('Khi triển khai thật, sử dụng HTTPS tại reverse proxy và chỉ công khai frontend cùng API cần thiết. SQL Server, Redis và FastAPI nằm trong mạng nội bộ; tách tài khoản truy cập dữ liệu theo nguyên tắc đủ quyền. Thông tin nhạy cảm được cung cấp từ môi trường triển khai. AI có thể chạy trên máy riêng nếu tài nguyên mô hình vượt máy ứng dụng; đây là phương án phân bổ dự kiến.')
p('Cần có kiểm tra readiness của database và cơ chế retry kết nối có giới hạn vì depends_on hiện chỉ quy định thứ tự khởi động. Health đang có không đảm bảo database sẵn sàng. Cấu hình khóa JWT phải ổn định giữa các lần khởi động khi dùng môi trường thực tế; khóa ngẫu nhiên hiện tại phục vụ fallback của catalog local sẽ làm token cũ mất hiệu lực khi tiến trình thay đổi.')
h('5.3.3 Bảo mật và vận hành',3)
p('Backend kiểm tra chữ ký, issuer, audience, thời hạn và thuật toán token; vai trò đọc từ claim Role. CORS chỉ cho phép origin được cấu hình, không thay thế xác thực. API có xử lý exception tập trung trả thông báo an toàn và ghi lỗi qua ILogger. Hệ thống cần hoàn thiện định danh và kiểm tra quyền theo chủ sở hữu cho mô hình nhiều người bán trước khi mở rộng vận hành.')
p('Ảnh cần được kiểm tra kiểu nội dung, kích thước và quyền sử dụng; khi mở rộng không nên lưu ảnh lớn trực tiếp trong phản hồi danh sách. Cần chính sách lưu giữ và xóa ảnh cá nhân, giới hạn truy cập nội bộ cho AI, nhật ký có mã yêu cầu và không ghi token hay dữ liệu ảnh nhạy cảm. Sao lưu phải kèm thử phục hồi, không chỉ kiểm tra sự tồn tại của tệp backup.')

h('6 Quyết định kiến trúc và lộ trình tích hợp')
h('6.1 Các quyết định chính',2)
table(['Mã','Quyết định','Lý do và hệ quả'],[('AD01','Giữ backend ba project API, Core, Infrastructure','Bám cấu trúc hiện tại; giảm thay đổi không cần thiết và tập trung nghiệp vụ sau interface'),('AD02','Tách AI thành FastAPI','Cho phép quản lý dependency và tài nguyên mô hình riêng; cần timeout và hợp đồng rõ'),('AD03','Dùng SQL Server và EF Core','Tận dụng mô hình quan hệ và ràng buộc; cần quản trị migration tập trung'),('AD04','Phân biệt catalog và mô hình lõi','Tránh nhầm hai schema đang song song; cần lộ trình hợp nhất hoặc cô lập dữ liệu'),('AD05','Triển khai gợi ý theo metadata và màu trước','Có hành vi chạy được và dễ giải thích; chất lượng khác với mô hình embedding'),('AD06','Giữ xác thực và phân quyền ở backend','Route guard frontend chỉ hỗ trợ UX; endpoint ghi vẫn phải kiểm tra token và quyền')],[.6,2.35,3.84])
h('6.2 Rủi ro và biện pháp',2)
table(['Rủi ro','Ảnh hưởng','Biện pháp'],[('Hai mô hình dữ liệu dễ bị dùng lẫn','Truy vấn hoặc migration sai bảng','Lập bản đồ schema; xác định context cho từng API và database đích'),('Nhánh demo trộn API thật','Người dùng hiểu sai trạng thái tính năng','Đánh dấu demo trong môi trường kiểm thử; bỏ fallback khi tích hợp chính thức'),('AI chưa sẵn sàng','Luồng tư vấn chưa có kết quả thật','Tích hợp từng contract; kiểm thử lỗi 501, timeout và model chưa nạp'),('Danh sách xử lý trong bộ nhớ','Chi phí truy vấn tăng khi catalog lớn','Phân trang và đẩy điều kiện phù hợp xuống SQL; đo trước khi dùng cache'),('Định danh catalog chỉ dành local','Không đủ cho hệ thống nhiều người bán','Triển khai tài khoản chính thức và ràng buộc dữ liệu theo chủ sở hữu'),('Chưa có tích hợp thanh toán','Không thể công nhận gói hoặc doanh thu thật','Giữ luồng demo; chỉ kích hoạt quyền sau xác nhận giao dịch có kiểm chứng')],[1.65,1.75,3.39])
h('6.3 Thứ tự hoàn thiện',2)
p('Bước 1 là chốt mô hình dữ liệu phục vụ catalog và mô hình lõi, kiểm tra migration và thống nhất tài khoản thật. Bước 2 là hoàn thiện hợp đồng yêu cầu tư vấn, quản lý trạng thái, hạn mức và proxy FastAPI. Bước 3 là tích hợp mô hình, đánh giá chất lượng và lưu kết quả có phiên bản. Bước 4 là thay các service mock của cộng đồng, VIP và quản trị bằng API có kiểm thử quyền. Bước 5 là hoàn thiện HTTPS, readiness, sao lưu và kiểm thử tải trước khi phát hành.')
h('6.4 Điều kiện kiểm chứng thiết kế',2)
p('Nghiệm thu kiến trúc cần xác minh API sản phẩm và danh mục hoạt động trên database được chỉ định; cập nhật cạnh tranh nhận 409; mọi thao tác ghi được bảo vệ; các kết quả AI được tạo từ dịch vụ đã tích hợp và có phiên bản; không còn dữ liệu mock trong luồng được công bố chính thức. Chỉ tiêu hiệu năng, phục hồi và chất lượng AI được báo cáo bằng kết quả đo thay cho suy luận từ sơ đồ hoặc tên công nghệ.')

# Remove inherited document identity from recurring furniture and metadata.
for s in doc.sections:
    for e in list(s._sectPr.findall(qn('w:headerReference')))+list(s._sectPr.findall(qn('w:footerReference'))):s._sectPr.remove(e)
    header=s.header
    for el in list(header._element):header._element.remove(el)
    x=header.add_paragraph('FASHIONAI     THIẾT KẾ KIẾN TRÚC HỆ THỐNG');x.style=doc.styles['Normal'];x.paragraph_format.space_after=Pt(3)
    for r in x.runs:r.font.size=Pt(9)
    footer=s.footer
    for el in list(footer._element):footer._element.remove(el)
    x=footer.add_paragraph();x.alignment=WD_ALIGN_PARAGRAPH.RIGHT
    r=x.add_run('FashionAI  |  ');r.font.size=Pt(9)
    f=OxmlElement('w:fldSimple');f.set(qn('w:instr'),'PAGE');x._p.append(f)
    # Avoid inheriting obsolete page counts and numbering starts from the source.
    for e in list(s._sectPr.findall(qn('w:pgNumType'))):s._sectPr.remove(e)
for t in doc.tables:
    for r in t.rows:
        for c in r.cells:
            for para in c.paragraphs:
                for run in para.runs:run.font.name='Times New Roman'
settings=doc.settings.element
u=settings.find(qn('w:updateFields'))
if u is None:u=OxmlElement('w:updateFields');settings.append(u)
u.set(qn('w:val'),'true')
doc.core_properties.title='Thiết kế kiến trúc hệ thống FashionAI'
doc.core_properties.subject='Kiến trúc phần mềm FashionAI'
doc.core_properties.author='Nhóm dự án FashionAI'
doc.core_properties.last_modified_by='Nhóm dự án FashionAI'
doc.core_properties.comments=''
doc.save(OUT)
assert len(doc.sections)==4
sourcehash=hashlib.sha256(REF.read_bytes()).hexdigest()
assert sourcehash in (ROOT/'artifact.md').read_text(encoding='utf8')
print(OUT)
print('Sections',len(doc.sections),'Tables',len(doc.tables),'Use cases',len(ucs),'Figures',fn)
