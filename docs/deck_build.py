from pptx import Presentation
from pptx.util import Emu, Pt, Inches
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.enum.shapes import MSO_SHAPE
from pptx.oxml.ns import qn
INK=RGBColor(0x25,0x1f,0x21); INK2=RGBColor(0x58,0x52,0x54); TEAL=RGBColor(0x2f,0x7f,0x6e); SAND=RGBColor(0xf4,0xef,0xec); RED=RGBColor(0xc9,0x2a,0x35); WHITE=RGBColor(255,255,255); RULE=RGBColor(0xea,0xe9,0xea)
F="Arial"
prs=Presentation(); prs.slide_width=Inches(13.333); prs.slide_height=Inches(7.5)
blank=prs.slide_layouts[6]
def rtl(p,align=PP_ALIGN.RIGHT):
    p.alignment=align
    p._p.get_or_add_pPr().set('rtl','1')
def tb(s,x,y,w,h,text,size=20,bold=False,color=INK,align=PP_ALIGN.RIGHT,anchor=MSO_ANCHOR.TOP,rtl_on=True):
    t=s.shapes.add_textbox(Inches(x),Inches(y),Inches(w),Inches(h)); tf=t.text_frame; tf.word_wrap=True; tf.vertical_anchor=anchor
    tf.margin_left=tf.margin_right=Inches(0.05); tf.margin_top=tf.margin_bottom=Inches(0.03)
    lines=text if isinstance(text,list) else [text]
    for i,l in enumerate(lines):
        p=tf.paragraphs[0] if i==0 else tf.add_paragraph()
        r=p.add_run(); r.text=l; r.font.size=Pt(size); r.font.bold=bold; r.font.color.rgb=color; r.font.name=F
        rPr=r._r.get_or_add_rPr(); cs=rPr.makeelement(qn('a:cs'),{'typeface':F}); rPr.append(cs)
        if rtl_on: rtl(p,align)
        else: p.alignment=align
        p.space_after=Pt(8)
    return t
def box(s,x,y,w,h,fill=WHITE,line=RULE,rad=True):
    sh=s.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE if rad else MSO_SHAPE.RECTANGLE,Inches(x),Inches(y),Inches(w),Inches(h))
    sh.fill.solid(); sh.fill.fore_color.rgb=fill
    if line is None: sh.line.fill.background()
    else: sh.line.color.rgb=line; sh.line.width=Pt(1)
    if rad: sh.adjustments[0]=0.06
    sh.shadow.inherit=False
    return sh
def slide(title,kicker=None,n=None):
    s=prs.slides.add_slide(blank)
    bg=s.background.fill; bg.solid(); bg.fore_color.rgb=WHITE
    box(s,0,0,13.333,0.12,TEAL,None,rad=False)
    if kicker: tb(s,6.2,0.35,6.6,0.4,kicker,13,True,TEAL)
    tb(s,0.6,0.7,12.1,0.9,title,34,True,INK)
    if n: tb(s,0.5,6.95,1,0.35,str(n),12,False,INK2,PP_ALIGN.LEFT,rtl_on=False)
    tb(s,3.0,6.95,9.8,0.35,"Vibe Coding | סוכן NL2SQL על Northwind | טיוטה",12,False,INK2)
    return s
def notes(s,t): s.notes_slide.notes_text_frame.text=t

# 1 title
s=prs.slides.add_slide(blank); s.background.fill.solid(); s.background.fill.fore_color.rgb=SAND
box(s,0,0,0.35,7.5,TEAL,None,rad=False)
tb(s,1.2,1.6,11.4,0.5,"פרויקט סיום, קורס Vibe Coding",16,True,TEAL)
tb(s,1.2,2.2,11.4,1.8,"שואלים את Northwind בעברית: סוכן שהופך שאלה לשאילתת SQL, ומראה את ההוכחה",46,True,INK)
tb(s,1.2,4.6,11.4,0.5,"מסד נתונים: Northwind (נושא האנליטיקה הרשמי של הקורס)",20,False,INK2)
tb(s,1.2,5.2,11.4,0.5,"להשלמה על ידי הצוות: שמות חברי הצוות ופרטי ההגשה",18,False,RED)
notes(s,"פתיחה: משפט אחד על הבעיה. שמות הצוות הם מקום שמור, לא למלא בשמות שלא נמסרו.")

# 2 problem
s=slide("הבעיה: שאלה בעברית, תשובה שאפשר לבדוק","1. הבעיה",2)
for i,(h,t) in enumerate([("מי שואל","אנשי עסקים שיודעים את השאלה ולא יודעים SQL"),("מה קורה בלי כלי","מודל שפה עונה בביטחון גם כשהמספר לא בא מהמסד"),("מה בנינו","סוכן שרץ בלולאה: מסתכל בסכמה, כותב SQL לקריאה בלבד, מריץ ועונה רק ממה שחזר")]):
    x=8.8-i*4.2
    box(s,x-0.1,1.9,4.0,3.6); tb(s,x,2.1,3.8,0.5,h,22,True,TEAL); tb(s,x,2.8,3.8,2.5,t,20,False,INK)
tb(s,0.6,5.8,12.1,0.7,"המדד שחשוב לנו: לא רק תשובה נכונה, אלא תשובה שמבוססת על נתון שנשלף בפועל.",20,True,INK)
notes(s,"30 שניות. למה זה מעניין: הסיכון הוא תשובה משכנעת ושגויה.")

# 3 architecture
s=slide("איך זה עובד: לולאת סוכן וארבעה כלים","2. ארכיטקטורה",3)
steps=["שאלה בעברית","המודל בוחר כלי","הכלי רץ על המסד (קריאה בלבד)","התוצאה חוזרת למודל","תשובה + ה-SQL שרץ"]
for i,t in enumerate(steps):
    x=10.6-i*2.5
    b=box(s,x,1.9,2.2,1.2,SAND if i not in(0,4) else WHITE,TEAL if i in(0,4) else RULE); tb(s,x+0.05,2.0,2.1,1.0,t,16,True,INK,PP_ALIGN.CENTER,MSO_ANCHOR.MIDDLE)
    if i<4: tb(s,x-0.3,2.15,0.4,0.5,"←",22,True,TEAL,PP_ALIGN.CENTER,rtl_on=False)
tools=[("list_tables","טבלאות, קשרים והערות על הנתונים"),("describe_table","עמודות וסוגים"),("run_select_query","SELECT בלבד, עם מגבלת שורות"),("log_decision (כתיבה)","רושם החלטה, ורק אחרי אישור אנושי")]
for i,(a,b) in enumerate(tools):
    x=6.9-(i%2)*6.2; y=3.5+(i//2)*1.45
    box(s,x,y,5.8,1.25); tb(s,x+0.15,y+0.1,5.5,0.45,a,18,True,TEAL,PP_ALIGN.RIGHT,rtl_on=False); tb(s,x+0.15,y+0.6,5.5,0.6,b,16,False,INK)
notes(s,"דקה. להצביע על הלולאה ועל כך שהכתיבה דורשת אישור.")

# 4 UI
s=slide("הממשק: התשובה, השלבים וה-SQL באותו מסך","3. דמו",4)
s.shapes.add_picture('/downloads/va/docs/crop-answer.png',Inches(6.9),Inches(1.65),width=Inches(5.9))
s.shapes.add_picture('/downloads/va/docs/crop-confirm.png',Inches(0.6),Inches(1.65),width=Inches(5.9))
tb(s,6.9,6.45,5.9,0.45,"תשובה עם צעדי הסוכן (מצב הדגמה)",13,False,INK2)
tb(s,0.6,6.45,6.5,0.45,"אישור לפני כתיבה, פרטים גולמיים נפתחים בלחיצה",13,False,INK2)
notes(s,"מצב הדגמה (mock) בצילומי המסך. בדמו החי להשתמש במפתח האמיתי. להכין 4 שאלות מראש: רגילה, קצה, בלי תשובה, ניסיון כתיבה.")

# 5 what we changed
s=slide("מה מצאנו בבדיקה כנה, ומה שינינו","4. שיפור אמינות",5)
tb(s,6.9,1.7,5.9,0.5,"ממצאים מהריצה המקורית (לא הוסתרו)",20,True,TEAL)
tb(s,6.9,2.3,5.9,4.3,["תשובות ריקות אחרי describe_table","שאלה על \"היום\" נענתה לפי התאריך של היום ולא של הנתונים","שאלה עמומה (כמות מול הכנסה) נענתה בלי לציין הנחה","שאלה על סיבה שלא קיימת במסד קיבלה בקשת הבהרה או הסבר מומצא","באגים בבודק עצמו: מפרידי אלפים, חודשים, תיקו, עיגול"],17,False,INK)
tb(s,0.6,1.7,5.9,0.5,"מה שינינו",20,True,TEAL)
tb(s,0.6,2.3,5.9,4.3,["סכמה עשירה: קשרים, טווח תאריכים, נוסחת הכנסה","ניסיון חוזר על תשובה ריקה ועל קריאת כלי פגומה","בדיקת עיגון: מספר בתשובה שלא הופיע בתוצאת כלי מסומן","המתנה מסודרת במגבלת קצב, במקום לכשול","הבודק תוקן באותה צורה לגרסה המקורית ולמתוקנת"],17,False,INK)
notes(s,"הבדיקה עצמה אינה מוכיחה נכונות מלאה: מספר נגזר (כמו המרה לאחוזים) לא תמיד מסומן.")

# 6 results
s=slide("תוצאות: סט פיתוח מול סט חדש","5. הערכה",6)
rows=[("סוכן, מודל","סט פיתוח 34 (כוונן)","סט חדש 26 (לא כוונן)"),
("120B: מקורי (פיתוח) / בסיס מנוקה (חדש)","‪25/34 [0.57, 0.85]‬","‪17/26 [0.46, 0.81]‬"),
("מתוקן 120B","‪32/34 [0.81, 0.98]‬","‪17/26 [0.46, 0.81]‬"),
("20B: מקורי (פיתוח) / בסיס מנוקה (חדש)","‪25/34 [0.57, 0.85]‬","‪19/26 [0.54, 0.86]‬"),
("מתוקן 20B","‪30/34 [0.73, 0.95]‬","‪21/26 [0.62, 0.91]‬"),
("מתוקן Qwen3.8 27B","‪30/34 [0.73, 0.95]‬","‪23/26 [0.71, 0.96]‬"),
("Qwen: בסיס מנוקה (חדש בלבד)","לא הורץ","‪23/26 [0.71, 0.96]‬")]
tbl=s.shapes.add_table(7,3,Inches(0.6),Inches(1.7),Inches(12.1),Inches(3.0)).table
for r,row in enumerate(rows):
    for c,v in enumerate(row):
        cell=tbl.cell(r,len(row)-1-c); cell.text=""; p=cell.text_frame.paragraphs[0]; ru=p.add_run(); ru.text=v; ru.font.size=Pt(14); ru.font.name=F; ru.font.bold=(r==0 or c==0)
        ru.font.color.rgb=WHITE if r==0 else INK; rtl(p); cell.fill.solid(); cell.fill.fore_color.rgb=TEAL if r==0 else (SAND if r%2 else WHITE)
tb(s,0.6,5.3,12.1,1.0,["32/34 הוא סט כוונון, לא ביצוע על שאלות שלא נראו. בסט החדש, מול בסיס מנוקה, אין הבדל מובהק לטובת המתוקן (McNemar מזווג p=1.00, 0.73, 1.00 ל-120B, 20B, Qwen).","הבסיס המקורי עצמו לא ניתן להרצה בסט החדש (413 מעמודה בינארית). אל תסיקו שהשיפורים הוכחו בסט החדש. הרווחים חופפים, אז אי אפשר לקבוע מודל טוב יותר."],13,False,INK)
tb(s,0.6,6.5,12.1,0.4,"מקור: eval_results/ בפרויקט. מכסות חינמיות בלבד. סט חדש: 26 שאלות (פחות מ-30), ",12,False,INK2)
notes(s,"לעדכן את הטבלה רק מקבצי ה-JSON. לא לערבב את שני הסטים.")

# 7 failures
s=slide("איפה זה עדיין נכשל","6. כישלונות ומגבלות",7)
items=[("120B, סט חדש","h05: 1,351 במקום 1,352. h14: הכנסה של 30 יום אחרונים 448 מיליון במקום 3.28 מיליון"),("120B, סט חדש","h06 החזיר מזהה לקוח במקום שם. h01 נכון אך בלי שאילתה"),("Qwen, סט פיתוח","q23: אחוז מחושב שבדיקת העיגון לא סימנה. q02: לקוח \"IT\" מיותר"),("מגבלות בודק ובדיקת עיגון","רווח U+202F בשמות כשל בהשוואה מדויקת. בדיקת העיגון לא מוכיחה נכונות")]
for i,(a,b) in enumerate(items):
    x=6.9-(i%2)*6.3; y=1.8+(i//2)*2.2
    box(s,x,y,5.8,1.9); tb(s,x+0.2,y+0.15,5.4,0.5,a,20,True,RED if i==3 else TEAL); tb(s,x+0.2,y+0.75,5.4,1.1,b,17,False,INK)
tb(s,0.6,6.2,12.1,0.6,"מדגם קטן נותן רווחי סמך רחבים. מערכת כזו מתאימה לדמו עם פיקוח אדם, לא לשימוש עצמאי.",17,True,INK)
notes(s,"לא להסתיר כישלון. ההבחנה בין כישלון אמיתי למגבלת בודק מופיעה בדוח, סעיף 3.")

# 8 close
s=slide("סיכום, שימוש ב-AI, והצעדים הבאים","7. סיום",8)
tb(s,6.9,1.7,5.9,0.5,"מה למדנו",20,True,TEAL)
tb(s,6.9,2.3,5.9,3.8,["לבדוק את הבודק לפני שבודקים את המודל","שונות בין ריצות אמיתית: לא מספר בודד","מגבלות קצב הן חלק מהתכנון"],18,False,INK)
tb(s,0.6,1.7,5.9,0.5,"פתוח לפני ההגשה",20,True,TEAL)
tb(s,0.6,2.3,5.9,3.8,["בסיס מנוקה בסט החדש הושלם: אין הבדל מובהק מול המתוקן","להשלמה על ידי הצוות: שמות, Git ורישום","תיעוד שימוש ב-AI נכתב בקובץ היומן שבתיקיית docs","הצגה ב-3 בינואר 2027, הגשה ביום שלפני"],18,False,INK)
notes(s,"תיעוד שימוש ב-AI הוא חובה בקורס ויש למלא אותו בפועל.")
prs.save('/downloads/deck/northwind-nl2sql-deck-draft.pptx')
