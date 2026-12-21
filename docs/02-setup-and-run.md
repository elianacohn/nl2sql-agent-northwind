# התקנה והרצה

## דרישות מוקדמות
- Python 3.10 ומעלה
- חשבון GitHub (להעלאת הריפו)
- מפתח API חינמי: OpenRouter (openrouter.ai/keys) או Groq (console.groq.com/keys)

## התקנה
```bash
git clone https://github.com/elianacohn/nl2sql-agent-northwind.git
cd nl2sql-agent-northwind
python -m venv .venv
source .venv/bin/activate        # ב-Windows: .venv\Scripts\activate
pip install -r requirements.txt
python data/download.py          # מוריד את מסד Northwind לתיקיית data/
cp .env.example .env             # ואז עורכים את .env
```

## הגדרת .env
```
LLM_API_KEY=המפתח-שלך
LLM_BASE_URL=https://openrouter.ai/api/v1
LLM_MODEL=nvidia/<שם-המודל>:free
# מודלים נוספים להשוואה (תווית|כתובת|מודל), מופרדים בפסיקים:
EXTRA_MODELS=GPT-OSS 120B (Groq)|https://api.groq.com/openai/v1|openai/gpt-oss-120b
```
לעולם לא מעלים את .env לגיטהאב (הוא כבר ב-.gitignore). את המפתח שמים רק במחשב המקומי או במשתנה סביבה סודי (Secret) של פלטפורמת האירוח. ראו docs/12-api-key-safety.md.

## הרצת האפליקציה
```bash
python -m src.ui.app
```
נפתח ב-http://127.0.0.1:7860

## הרצת הבדיקות
```bash
python -m unittest discover tests
```

## הרצת ההערכה (דורשת מפתח תקף וזמן)
הערכה מלאה: 34 שאלות. הערכת בקשות: כ-2-4 קריאות API לשאלה, כלומר בערך 70-140 בקשות למודל.
- Groq חינמי: 100 בקשות ו-200 אלף טוקנים ביום לכל מודל (נבדק 21.12.2026, console.groq.com/docs/rate-limits). ריצה מלאה קרובה למכסה היומית. אם היא נעצרת, מריצים שוב את אותה פקודה והיא ממשיכה מנקודת השמירה.
- אצל ספק אחר: לבדוק את המכסה לפני ההרצה.
```bash
python -m src.eval.run --models-file models.example.json --sleep 4
```
התוצאות נכתבות ל-eval_results/<slug>.json ומשם מעתיקים את המספרים האמיתיים לדוח.
