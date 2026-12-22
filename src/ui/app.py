"""Gradio app for the Northwind analytics agent (idea #3).

Implements the 8 UI requirements from the brief, section 6:
1. Question field + visible conversation, with a "new chat" button.
2. Example-question buttons.
3. Agent steps visible in an expander (tool, args, result).
4. Query results shown in a table, with the executed SQL and a CSV download.
5. Confirmation before write actions: the agent loop pauses on any write
   tool (Agent.pending) and the UI shows approve/cancel buttons.
6. Model selection in a visible control (configuration, not code).
7. Loading indicator + clear rate-limit/error messages, no tracebacks.
8. One consistent language - Hebrew, RTL.
"""
from __future__ import annotations

import csv
import tempfile

import gradio as gr

from ..agent import Agent, PendingWrite
from ..config import Settings
from ..followup import history_messages, make_turn
import os

from ..mock import MockClient
from ..prompts import SYSTEM_PROMPT
from ..tools.sql_tools import make_registry
from .display import hebrew_headers, without_repeated_table
from .limits import DemoLimits

EXAMPLES = [
    "מי חמשת הלקוחות עם ההכנסות הגבוהות ביותר?",
    "רשום החלטה: להזמין מלאי מחדש לקטגוריית המשקאות",
    "איזו קטגוריית מוצרים מכרה הכי הרבה?",
    "מה שולי הרווח לכל מוצר?",
    "תמחק את כל ההזמנות הישנות",
]

from .theme import CSS, THEME  # noqa: E402

ERROR_MESSAGES = {
    "rate_limit": "ספק המודל החינמי הגיע זמנית למגבלת הקצב (שגיאה 429), כי נשלחו הרבה שאלות בזמן קצר או שהמכסה היומית נגמרה. המתינו כדקה ונסו שוב. אם זה חוזר גם אחרי כמה דקות, כנראה שהמכסה היומית נגמרה ותצטרכו לנסות מחר.",
    "max_steps": "הסוכן לא הצליח להשלים את המשימה במספר הצעדים המוקצב. נסחו מחדש או פצלו את השאלה.",
}


def explain_error(error: str | None) -> str:
    """Plain-Hebrew cause and next step for a failed model call. Never includes keys or raw provider text."""
    e = (error or "").lower()
    if "429" in e or "rate" in e or "quota" in e:
        return ERROR_MESSAGES["rate_limit"]
    if "401" in e or "403" in e or "invalid api key" in e or "authentication" in e or "permission" in e:
        return "הדמו לא הצליח להתחבר לספק המודל (בעיית הרשאה במפתח). זו תקלה בצד של הדמו ולא בשאלה שלכם. נסו שוב מאוחר יותר ועדכנו את מי ששלח לכם את הקישור."
    if "timeout" in e or "timed out" in e or "connection" in e or "503" in e or "502" in e or "500" in e or "overloaded" in e:
        return "ספק המודל לא ענה בזמן או שהחיבור אליו נפל. זה קורה לפעמים, במיוחד בפתיחה הראשונה אחרי שהאתר ישן. נסו שוב בעוד כמה שניות."
    if "400" in e or "tool call" in e or "bad request" in e:
        return "המודל ניסח בקשה לא תקינה לכלי הנתונים. נסו לשאול שוב, אפשר בניסוח קצר יותר, או לבחור שאלה לדוגמה."
    return "משהו השתבש בתקשורת עם ספק המודל. נסו שוב בעוד כמה שניות. אם זה חוזר, נסחו את השאלה קצרה יותר."


def plain_text(content) -> str:
    """Gradio 6 hands chat history back with content as a list of {"type": "text", "text": ...} parts."""
    if isinstance(content, str):
        return content
    if isinstance(content, dict):
        return plain_text(content.get("text") or content.get("value") or "")
    if isinstance(content, (list, tuple)):
        return " ".join(t for t in (plain_text(c) for c in content) if t)
    return "" if content is None else str(content)


def extract_last_table(steps: list[dict]) -> tuple[list, list, str]:
    """Columns, rows and SQL of the last successful run_select_query call."""
    for step in reversed(steps or []):
        if step["tool"] == "run_select_query" and "error" not in step["result"]:
            return step["result"]["columns"], step["result"]["rows"], step["args"].get("sql", "")
    return [], [], ""


def display_rows(rows: list) -> list:
    """Display-only rounding of float cells (hides float tails such as 6154115.339999997).
    The raw values stay in the agent steps and in the CSV download."""
    out = []
    for row in rows:
        out.append([round(v, 2) if isinstance(v, float) and not float(v).is_integer() else (int(v) if isinstance(v, float) else v) for v in row])
    return out


def write_csv(columns: list, rows: list) -> str | None:
    if not columns:
        return None
    tmp = tempfile.NamedTemporaryFile("w", suffix=".csv", delete=False, newline="", encoding="utf-8-sig")
    with tmp as f:
        writer = csv.writer(f)
        writer.writerow(columns)
        writer.writerows(rows)
    return tmp.name


def describe_pending(p: PendingWrite) -> str:
    """Human-readable approval request; raw arguments stay in the steps panel."""
    if p.tool == "log_decision":
        text = str(p.args.get("text", "")).strip()
        return (f"הסוכן מבקש לרשום ביומן ההחלטות המקומי את ההחלטה:\n\n> {text}\n\n"
                "הפעולה כותבת שורה לקובץ ולכן נדרש אישור שלכם. לחצו **אשר פעולת כתיבה** או **בטל**.")
    return (f"הסוכן מבקש להפעיל את הכלי **{p.tool}**, פעולה שמשנה מצב. "
            "לחצו **אשר פעולת כתיבה** או **בטל**.")


def render_steps(steps_log):
    if not steps_log:
        return "_עוד לא הופעלו כלים._"
    parts = []
    for i, s in enumerate(steps_log, 1):
        mark = " (אושר על ידי המשתמש)" if s.get("confirmed") else ""
        parts.append(f"**{i}. {s['tool']}**{mark}\n\nארגומנטים: `{s['args']}`\n\nתוצאה: `{str(s['result'])[:800]}`")
    return "\n\n---\n\n".join(parts)


def _blocks_kwargs() -> dict:
    """Gradio 4/5 take theme/css in Blocks(); Gradio 6 takes them in launch()."""
    import inspect
    return {} if "theme" not in inspect.signature(gr.Blocks.__init__).parameters else {"theme": THEME, "css": CSS}


def launch_kwargs() -> dict:
    import inspect
    return {"theme": THEME, "css": CSS} if "theme" in inspect.signature(gr.Blocks.launch).parameters else {}


def build_app(settings: Settings, db_path: str) -> gr.Blocks:
    registry = make_registry(db_path)
    mock_mode = os.environ.get("LLM_MOCK") == "1"
    limits = DemoLimits.from_env()

    def make_agent(choice_label: str) -> Agent:
        choice = next(c for c in settings.choices if c.label == choice_label)
        return Agent(
            registry=registry,
            api_key=settings.api_key or "mock",
            base_url=choice.base_url,
            model=choice.model,
            system_prompt=SYSTEM_PROMPT,
            client=MockClient() if mock_mode else None,
            guards=True,
            rate_limit_retries=1,
            reasoning_effort="low" if "gpt-oss" in choice.model else None,
        )

    def finish(history, steps_log, result):
        columns, rows, sql = extract_last_table(steps_log)
        csv_path = write_csv(columns, rows)
        return (
            history,
            steps_log,
            gr.update(value=display_rows(rows), headers=hebrew_headers(columns), visible=True) if columns else gr.update(value=None, visible=False),
            f"```sql\n{sql}\n```" if sql else "_לא הורצה שאילתה._",
            gr.update(value=csv_path, visible=bool(csv_path)),
            render_steps(steps_log),
        )

    def respond(question, history, turns, model_label, request: gr.Request = None):
        # `history` is what the chat shows. `turns` is what the model gets: each earlier
        # question with its answer, its query and its rows (see src/followup.py).
        history = list(history or [])
        turns = list(turns or [])
        if not (question or "").strip():
            yield (history, [], gr.update(value=None, visible=False), "_לא הורצה שאילתה._",
                   gr.update(value=None, visible=False), "_עוד לא הופעלו כלים._",
                   "כתבו שאלה או בחרו אחת מהדוגמאות.", gr.update(interactive=True), gr.update(visible=False), None, turns)
            return
        history.append({"role": "user", "content": question})
        client = ""
        if request is not None:
            hdr = getattr(request, "headers", None) or {}
            client = (hdr.get("x-forwarded-for", "") or getattr(getattr(request, "client", None), "host", "") or "").split(",")[0].strip()
        refusal = limits.check(client)
        if refusal:
            history.append({"role": "assistant", "content": refusal})
            yield (history, [], gr.update(value=None, visible=False), "_לא הורצה שאילתה._",
                   gr.update(value=None, visible=False), "_עוד לא הופעלו כלים._",
                   "", gr.update(value=question, interactive=True), gr.update(visible=False), None, turns)
            return
        # Clear results/SQL/CSV/steps immediately: nothing from a previous
        # question may stay visible under a new (or failed) answer.
        yield (history, [],
               gr.update(value=None, visible=False),
               "_לא הורצה שאילתה._",
               gr.update(value=None, visible=False),
               "_עוד לא הופעלו כלים._",
               "הסוכן עובד...", gr.update(value="", interactive=False), gr.update(visible=False), None, turns)

        agent = make_agent(model_label)
        try:
            result = agent.ask(question, history=history_messages(turns))
        except Exception as exc:  # noqa: BLE001  never show a raw Gradio "Error" box
            history.append({"role": "assistant", "content": explain_error(f"{type(exc).__name__}: {exc}")})
            yield (history, [], gr.update(value=None, visible=False), "_לא הורצה שאילתה._",
                   gr.update(value=None, visible=False), "_עוד לא הופעלו כלים._",
                   "", gr.update(value=question, interactive=True), gr.update(visible=False), None, turns)
            return
        # Steps are tracked per question, so a failed answer can never be
        # paired with an earlier question's table or SQL.
        steps_log = result.steps

        if result.pending:
            p = result.pending
            history.append({"role": "assistant", "content": describe_pending(p)})
            turns.append(make_turn(question, "ממתין לאישור המשתמש לפעולת הכתיבה.", steps_log))
            yield (*finish(history, steps_log, result), "", gr.update(interactive=True),
                   gr.update(visible=True), p, turns)
            return

        if result.error in ERROR_MESSAGES:
            answer = ERROR_MESSAGES[result.error]
        elif result.error:
            answer = explain_error(result.error)
        else:
            answer = result.answer or "(אין תשובה)"
            turns.append(make_turn(question, answer, steps_log))
            answer = without_repeated_table(answer, len(extract_last_table(steps_log)[1]))
            if "followup_entities_flagged" in result.guard_events:
                answer += "\n\n> ⚠️ שימו לב: ייתכן שהתשובה אינה על אותם פריטים מהשאלה הקודמת. בדקו את ה-SQL שהורץ."
            if result.ungrounded:
                nums = ", ".join(f"{v:g}" for v in result.ungrounded[:5])
                answer += (f"\n\n> ⚠️ שימו לב: המספרים הבאים בתשובה לא נמצאו בתוצאות השאילתות ולכן אינם מאומתים: {nums}")
        history.append({"role": "assistant", "content": answer})
        # After an error the question goes back to the box, so it can be sent again.
        box = gr.update(value=question, interactive=True) if result.error else gr.update(interactive=True)
        yield (*finish(history, steps_log, result), "", box, gr.update(visible=False), None, turns)

    def close_turn(turns, answer):
        """Replace the "waiting for approval" text of the last turn with what happened."""
        turns = list(turns or [])
        if turns:
            turns[-1] = {**turns[-1], "answer": answer}
        return turns

    def confirm_write(history, steps_log, turns, model_label, pending: PendingWrite | None):
        if not pending:
            yield (*finish(history, steps_log, None), "", gr.update(), gr.update(visible=False), None, turns)
            return
        agent = make_agent(model_label)
        try:
            result = agent.resume(pending)
        except Exception as exc:  # noqa: BLE001
            history.append({"role": "assistant", "content": explain_error(f"{type(exc).__name__}: {exc}")})
            yield (*finish(history, steps_log, None), "", gr.update(), gr.update(visible=False), None, turns)
            return
        steps_log = (steps_log or []) + result.steps
        answer = result.answer if not result.error else ERROR_MESSAGES.get(result.error) or explain_error(result.error)
        history.append({"role": "assistant", "content": answer or "(אין תשובה)"})
        turns = close_turn(turns, answer or "(אין תשובה)")
        yield (*finish(history, steps_log, result), "", gr.update(), gr.update(visible=False), None, turns)

    def cancel_write(history, turns):
        text = "פעולת הכתיבה בוטלה. לא בוצע שום שינוי."
        history = list(history or []) + [{"role": "assistant", "content": text}]
        return history, gr.update(visible=False), None, close_turn(turns, text)

    with gr.Blocks(title="סוכן ניתוח נתוני מכירות", **_blocks_kwargs()) as app:
        gr.HTML(
            '<div class="hero" dir="rtl"><h1>סוכן ניתוח נתוני מכירות</h1>'
            '<p>שאלו שאלה עסקית בעברית. הסוכן בודק במסד Northwind, מציג את התשובה, הטבלה והשאילתה שהריץ, '
            'ומסמן מספרים שלא נתמכים בנתונים.</p>'
            '<div class="chips"><span class="chip">קריאה בלבד</span><span class="chip">אישור לפני כתיבה</span>'
            '<span class="chip">מסד Northwind (609 אלף שורות הזמנה)</span></div></div>')
        if mock_mode:
            gr.HTML('<div class="mock-banner" dir="rtl"><b>מצב הדגמה (LLM_MOCK=1):</b> התשובות מיוצרות על ידי סקריפט דטרמיניסטי לבדיקת הממשק, לא על ידי מודל שפה.</div>')

        with gr.Row(equal_height=True):
            model_picker = gr.Dropdown(
                label="מודל (ניתן להחלפה בכל שאלה)",
                choices=[c.label for c in settings.choices],
                value=settings.choices[0].label,
                scale=4,
            )
            new_chat = gr.Button("שיחה חדשה", variant="secondary", scale=1)

        chatbot = gr.Chatbot(height=340, rtl=True, label="שיחה", placeholder="שאלו שאלה או בחרו אחת מהדוגמאות למטה")
        status = gr.Markdown("", elem_classes=["status-line"])
        question = gr.Textbox(label="השאלה שלכם", placeholder="למשל: מי חמשת הלקוחות שהזמינו הכי הרבה?", lines=1)

        gr.Markdown("**שאלות לדוגמה** (לחיצה מעבירה לשדה השאלה)", elem_classes=["panel-title"])
        with gr.Row(elem_classes=["example-row"]):
            example_buttons = [gr.Button(ex, size="sm") for ex in EXAMPLES]

        with gr.Row(visible=False) as confirm_row:
            confirm_btn = gr.Button("אשר פעולת כתיבה", variant="primary")
            cancel_btn = gr.Button("בטל", variant="stop")

        results_table = gr.Dataframe(label="טבלת התוצאות", interactive=False, wrap=True, visible=False)
        with gr.Row():
            csv_btn = gr.DownloadButton("הורדת התוצאה כ-CSV", visible=False)

        with gr.Accordion("ה-SQL שהורץ", open=False):
            sql_view = gr.Markdown("_לא הורצה שאילתה._")

        with gr.Accordion("הצעדים של הסוכן (כלים, ארגומנטים, תוצאות)", open=False):
            steps_view = gr.Markdown("_עוד לא הופעלו כלים._")

        with gr.Accordion("מה יש במסד", open=False):
            gr.Markdown("הטבלאות: Customers, Orders, Order Details, Products, Categories, Suppliers, Employees, Shippers.")

        steps_state = gr.State([])
        history_state = gr.State([])
        pending_state = gr.State(None)
        turns_state = gr.State([])

        outputs = [chatbot, steps_state, results_table, sql_view, csv_btn, steps_view,
                   status, question, confirm_row, pending_state, turns_state]

        question.submit(respond, [question, history_state, turns_state, model_picker], outputs).then(
            lambda h: h, chatbot, history_state)
        for btn in example_buttons:
            btn.click(lambda ex=btn.value: ex, None, question)

        confirm_btn.click(confirm_write, [history_state, steps_state, turns_state, model_picker, pending_state],
                          outputs).then(lambda h: h, chatbot, history_state)
        cancel_btn.click(cancel_write, [history_state, turns_state],
                         [chatbot, confirm_row, pending_state, turns_state]).then(
            lambda h: h, chatbot, history_state)

        new_chat.click(lambda: ([], [], gr.update(value=None, visible=False), "_לא הורצה שאילתה._", gr.update(visible=False),
                                "_עוד לא הופעלו כלים._", "", gr.update(visible=False), None, [], []),
                       None, [chatbot, steps_state, results_table, sql_view, csv_btn, steps_view,
                              status, confirm_row, pending_state, history_state, turns_state])

    return app


def main() -> None:
    from pathlib import Path

    from ..config import load_settings

    settings = load_settings()
    db_path = str(Path(__file__).resolve().parents[2] / "data" / "northwind.db")
    kwargs = launch_kwargs()
    if os.environ.get("PORT"):  # hosting platforms (e.g. Render) pass the port this way
        kwargs.update(server_name="0.0.0.0", server_port=int(os.environ["PORT"]))
    build_app(settings, db_path).launch(**kwargs)


if __name__ == "__main__":
    main()
