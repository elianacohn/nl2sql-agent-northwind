# התקנה והרצה

## דרישות מוקדמות
- Python 3.10 ומעלה
- חשבון GitHub (להעלאת הריפו)
- מפתח API חינמי: OpenRouter (openrouter.ai/keys) או Groq (console.groq.com/keys)

## התקנה
```bash
git clone <הריפו של הקבוצה>
cd vibe-agent
python -m venv .venv
source .venv/bin/activate        # ב-Windows: .venv\Scripts\activate
pip install -r requirements.txt
python data/download.py          # המסד כבר ב-data/; מוריד אותו רק אם הוא חסר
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
- Groq חינמי: 1000 בקשות/יום -> ריצה מלאה ביום אחד.
- OpenRouter חינמי: 50 בקשות/יום -> לפצל על 2-3 ימים (אפשר להריץ חלק מהשאלות כל יום).
```bash
python -m src.eval.run --models-file models.example.json --sleep 4
```
התוצאות נכתבות ל-eval_results/<slug>.json ומשם מעתיקים את המספרים האמיתיים לדוח.
