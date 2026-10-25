from pathlib import Path
import re,html,json,textwrap
from reportlab.platypus import BaseDocTemplate,PageTemplate,Frame,Paragraph,Spacer,PageBreak,Table,TableStyle,Image,KeepTogether,CondPageBreak
from reportlab.platypus.tableofcontents import TableOfContents
from reportlab.lib.styles import getSampleStyleSheet,ParagraphStyle
from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.graphics.shapes import Drawing,Line,Rect,String,Polygon
R=Path.cwd();H=R/'docs/handover';OUT=R/'output/pdf/Multi_Agenetic_RAG_Technical_Handover.pdf'
F=Path('/System/Library/Fonts/Supplemental')
for n,f in [('Arial','Arial.ttf'),('Arial-Bold','Arial Bold.ttf'),('Arial-Italic','Arial Italic.ttf')]:pdfmetrics.registerFont(TTFont(n,str(F/f)))
pdfmetrics.registerFontFamily('Arial',normal='Arial',bold='Arial-Bold',italic='Arial-Italic',boldItalic='Arial-Bold')
NAVY=colors.HexColor('#15374B');TEAL=colors.HexColor('#087E80');INK=colors.HexColor('#233746');MUTED=colors.HexColor('#607684');PALE=colors.HexColor('#EEF4F7')
W,PH=A4;M=44;CW=W-2*M
styles={
 'body':ParagraphStyle('body',fontName='Arial',fontSize=9.1,leading=13.0,textColor=INK,spaceAfter=7.5,splitLongWords=True),
 'chapter':ParagraphStyle('chapter',fontName='Arial-Bold',fontSize=22,leading=27,textColor=NAVY,spaceBefore=8,spaceAfter=17,keepWithNext=True),
 'h2':ParagraphStyle('h2',fontName='Arial-Bold',fontSize=12.5,leading=17,textColor=TEAL,spaceBefore=13,spaceAfter=7,keepWithNext=True),
 'h3':ParagraphStyle('h3',fontName='Arial-Bold',fontSize=10.4,leading=14,textColor=NAVY,spaceBefore=10,spaceAfter=6,keepWithNext=True),
 'bullet':ParagraphStyle('bullet',fontName='Arial',fontSize=9.1,leading=12.8,textColor=INK,leftIndent=12,firstLineIndent=-9,spaceAfter=5.5),
 'cell':ParagraphStyle('cell',fontName='Arial',fontSize=7.1,leading=9.6,textColor=INK,splitLongWords=True),
 'th':ParagraphStyle('th',fontName='Arial-Bold',fontSize=7.3,leading=10,textColor=colors.white,splitLongWords=True),
 'code':ParagraphStyle('code',fontName='Courier',fontSize=7.3,leading=10.5,textColor=NAVY,leftIndent=8,rightIndent=8,spaceAfter=4,splitLongWords=True),
 'small':ParagraphStyle('small',fontName='Arial',fontSize=8,leading=11,textColor=MUTED,spaceAfter=6),
}
def clean(t):
 return t.replace('\u2011','-').replace('\u2013','-').replace('\u2014','-').replace('\u2019',"'").replace('\u2018',"'").replace('\u201c','"').replace('\u201d','"').replace('→','->').replace('≥','>=').replace('≤','<=').replace('✦','*')
def inline(t):
 t=html.escape(clean(t))
 t=re.sub(r'`([^`]+)`',r'<font name="Courier" size="7.8">\1</font>',t)
 t=re.sub(r'\*\*([^*]+)\*\*',r'<b>\1</b>',t)
 t=re.sub(r'\[([^\]]+)\]\((https?://[^)]+)\)',r'<link href="\2" color="#087E80">\1</link>',t)
 return t
class Report(BaseDocTemplate):
 def __init__(self,*a,**kw):super().__init__(*a,**kw);self.current='Technical handover';self.ids=0
 def beforeDocument(self):
  self.ids=0
 def afterFlowable(self,f):
  if isinstance(f,Paragraph) and f.style.name=='chapter':
   text=f.getPlainText()
   if text=='Contents':return
   self.current=text;key='chapter-'+str(self.ids);self.ids+=1
   self.canv.bookmarkPage(key);self.canv.addOutlineEntry(text,key,0,False);self.notify('TOCEntry',(0,text,self.page,key))
def page(c,d):
 if d.page==1:
  c.setFillColor(NAVY);c.rect(0,0,W,PH,fill=1,stroke=0)
  c.setFillColor(TEAL);c.rect(0,0,12,PH,fill=1,stroke=0)
  c.setStrokeColor(colors.HexColor('#416272'));c.line(M,94,W-M,94)
  c.setFont('Arial',8);c.setFillColor(colors.HexColor('#BFD5DF'));c.drawString(M,77,'SOURCE INSPECTION  /  SAFE VERIFICATION  /  REVIEW HANDOVER')
  return
 c.setStrokeColor(colors.HexColor('#CDDCE4'));c.line(M,PH-37,W-M,PH-37);c.line(M,35,W-M,35)
 c.setFont('Arial-Bold',8);c.setFillColor(NAVY);c.drawString(M,PH-27,'SPACE  |  MULTI-AGENTIC RAG')
 c.setFont('Arial',7.7);c.setFillColor(MUTED);c.drawRightString(W-M,PH-27,'TECHNICAL HANDOVER  /  25 OCT 2026')
 c.drawString(M,23,'Review snapshot - independent acceptance pending');c.drawRightString(W-M,23,str(d.page))
def sequence():
 width=CW;height=407;d=Drawing(width,height);xs=[22,98,174,250,326,402,478];names=['UI','Coordinator','Planner AI','Specialists','MCP tools','Evaluator AI','Writer']
 for x,n in zip(xs,names):
  d.add(Rect(x-22,height-29,44,24,fillColor=NAVY,strokeColor=None));d.add(String(x,height-19,n,fontName='Arial-Bold',fontSize=6.1,textAnchor='middle',fillColor=colors.white));d.add(Line(x,20,x,height-32,strokeColor=colors.HexColor('#A7BDC9'),strokeWidth=.6,strokeDashArray=[3,3]))
 d.add(Rect(2,107,width-4,163,fillColor=colors.HexColor('#F0F7F5'),strokeColor=colors.HexColor('#C5DFD8'),strokeWidth=.5));d.add(String(7,260,'BOUNDED RESEARCH ROUNDS',fontName='Arial-Bold',fontSize=6.7,fillColor=TEAL))
 # Redraw lifelines over loop shading.
 for x in xs:d.add(Line(x,107,x,254,strokeColor=colors.HexColor('#A7BDC9'),strokeWidth=.6,strokeDashArray=[3,3]))
 events=[(0,1,'Question + scope'),(1,4,'Discover tools, catalog, schemas'),(1,2,'Request research plan'),(2,1,'Validated tasks'),(1,3,'Source tasks'),(3,1,'Validated tool actions'),(1,4,'Execute scoped tools'),(4,1,'Evidence + receipts'),(1,5,'Review evidence pool'),(5,1,'IDs / follow-up tasks'),(1,6,'Selected evidence or incomplete status'),(6,0,'Checked answer + provenance')]
 ys=[352,325,298,280,238,213,188,163,138,113,79,47]
 for (a,b,label),y in zip(events,ys):
  x1,x2=xs[a],xs[b];d.add(Line(x1,y,x2,y,strokeColor=NAVY,strokeWidth=.85));sg=1 if x2>x1 else -1
  d.add(Polygon([x2,y,x2-sg*4,y+2,x2-sg*4,y-2],fillColor=NAVY,strokeColor=NAVY));d.add(String((x1+x2)/2,y+5,label,fontName='Arial',fontSize=6.6,textAnchor='middle',fillColor=INK))
 return d
def md_table(lines):
 rows=[[x.strip() for x in l.strip().strip('|').split('|')] for l in lines];rows=[rows[0]]+rows[2:];n=len(rows[0])
 if n==7:
  weights=[.065,.14,.09,.18,.17,.16,.195] if rows[0][0]=='ID' else [.065,.21,.09,.13,.21,.14,.155]
 elif n==6:weights=[.07,.13,.19,.29,.12,.20]
 elif n==5:weights=[.09,.28,.16,.19,.28] if rows[0][0]=='ID' else [.15,.16,.28,.22,.19]
 elif n==4:weights=[.16,.25,.30,.29]
 elif n==3:weights=[.19,.43,.38]
 else:weights=[1/n]*n
 weights=[v/sum(weights) for v in weights];cw=[CW*v for v in weights]
 data=[[Paragraph(inline(c),styles['th' if i==0 else 'cell']) for c in row] for i,row in enumerate(rows)]
 t=Table(data,colWidths=cw,repeatRows=1,hAlign='LEFT',splitByRow=1)
 t.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),NAVY),('ROWBACKGROUNDS',(0,1),(-1,-1),[colors.white,PALE]),('VALIGN',(0,0),(-1,-1),'TOP'),('LEFTPADDING',(0,0),(-1,-1),5),('RIGHTPADDING',(0,0),(-1,-1),5),('TOPPADDING',(0,0),(-1,-1),6),('BOTTOMPADDING',(0,0),(-1,-1),6),('LINEBELOW',(0,0),(-1,0),.7,TEAL),('LINEBELOW',(0,1),(-1,-1),.25,colors.HexColor('#D5E1E7'))]))
 return t
story=[]
cover=ParagraphStyle('cover',fontName='Arial-Bold',fontSize=35,leading=40,textColor=colors.white,spaceAfter=20)
sub=ParagraphStyle('sub',fontName='Arial',fontSize=15,leading=22,textColor=colors.HexColor('#BED8E4'),spaceAfter=18)
smallwhite=ParagraphStyle('cw',fontName='Arial',fontSize=10,leading=16,textColor=colors.HexColor('#D5E6EC'),spaceAfter=12)
story+=[Spacer(1,75),Paragraph('SPACE',ParagraphStyle('label',fontName='Arial-Bold',fontSize=13,leading=17,textColor=colors.HexColor('#71D1C6'),spaceAfter=23)),Paragraph('Technical audit<br/>and handover',cover),Paragraph('Multi-Agenetic RAG<br/>Existing implementation review',sub),Spacer(1,30),Paragraph('Prepared for Ferdaws Qaem<br/>Project Manager - 2300001530<br/>Software Development with Standards',smallwhite),Spacer(1,26),Paragraph('<b>25 October 2026</b><br/>Observed maturity: Integrated MVP<br/>Independent acceptance pending',smallwhite),Spacer(1,25),Paragraph('Includes architecture, agent/MCP analysis, requirements,<br/>security, verification, operations and an initial SRS.',smallwhite),PageBreak()]
story.append(Paragraph('Contents',styles['chapter']));toc=TableOfContents();toc.levelStyles=[ParagraphStyle('toc0',fontName='Arial',fontSize=10,leading=15,textColor=NAVY,leftIndent=0,firstLineIndent=0,spaceBefore=8)];story+=[toc,Spacer(1,12),Paragraph('Source references are relative to the preserved application snapshot. Earlier native runs retain separate file hashes. The attached package contains Markdown, evidence and sanitized source.',styles['small']),PageBreak()]
files=sorted(H.glob('[0-9][0-9]_*.md'))+[H/'EVIDENCE_REGISTER.md',H/'FILE_MANIFEST.md',H/'LICENSE_STATUS.md']
for fi,p in enumerate(files):
 if not p.exists():continue
 lines=p.read_text().splitlines();i=0
 while i<len(lines):
  line=lines[i].strip()
  if not line:i+=1;continue
  if line.startswith('```'):
   lang=line[3:];i+=1;code=[]
   while i<len(lines) and not lines[i].strip().startswith('```'):code.append(lines[i]);i+=1
   if lang=='mermaid':
    if code and code[0].startswith('flowchart'):
     im=Image(str(H/'diagrams/architecture.png'));im._restrictSize(CW,520);story+=[CondPageBreak(320),im,Spacer(1,6),Paragraph('Figure 1. Implemented component connections. External stdio reuses server code in a separate process.',styles['small'])]
    else:story+=[CondPageBreak(430),sequence(),Paragraph('Figure 2. Actual central coordination of model roles and scoped MCP tools; repeat only within configured limits.',styles['small'])]
   else:
    for c in code:
     for part in textwrap.wrap(clean(c),width=100,break_long_words=True,replace_whitespace=False) or [' ']:story.append(Paragraph(html.escape(part).replace(' ','&nbsp;'),styles['code']))
    story.append(Spacer(1,5))
   i+=1;continue
  if line.startswith('|'):
   rows=[]
   while i<len(lines) and lines[i].strip().startswith('|'):rows.append(lines[i]);i+=1
   story+=[md_table(rows),Spacer(1,9)];continue
  if line.startswith('# '):story.append(Paragraph(inline(line[2:]),styles['chapter']));i+=1;continue
  if line.startswith('## '):story.append(Paragraph(inline(line[3:]),styles['h2']));i+=1;continue
  if line.startswith('### '):story.append(Paragraph(inline(line[4:]),styles['h3']));i+=1;continue
  if re.match(r'^(- |\d+\. )',line):story.append(Paragraph(inline(line),styles['bullet']));i+=1;continue
  para=[line];i+=1
  while i<len(lines) and lines[i].strip() and not re.match(r'^(#|\||```|- |\d+\. )',lines[i].strip()):para.append(lines[i].strip());i+=1
  story.append(Paragraph(inline(' '.join(para)),styles['body']))
 if fi<len(files)-1:story.append(PageBreak())
doc=Report(str(OUT),pagesize=A4,leftMargin=M,rightMargin=M,topMargin=53,bottomMargin=49,title='Space - Multi-Agenetic RAG Technical Handover',author='Codex - evidence-based inspection',subject='Existing implementation audit and technical handover; review pending',allowSplitting=1)
doc.addPageTemplates(PageTemplate(id='report',frames=[Frame(M,49,CW,PH-102,id='body',leftPadding=0,rightPadding=0,topPadding=0,bottomPadding=0)],onPage=page))
doc.multiBuild(story)
print(OUT)
