"""Четыре агента и последовательный прогон одного запроса пользователя.

В CrewAI у задачи один исполнитель, поэтому цепочка — это несколько Task
в Process.sequential: план, тексты, вычитка, затем ответ маркетолога в чат.
"""

from crewai import Agent, Crew, Process, Task
from crewai.crews.crew_output import CrewOutput

from app.llm import build_llm
from app.progress import step_callback

OUTPUT_FORMAT = """
## Контент-план

| Дата | Время | Тема | Формат |
| --- | --- | --- | --- |
| ДД.ММ | ЧЧ:ММ | тема | формат |

## Тексты постов

### 1. Тема
Текст публикации.
""".strip()


def build_crew() -> Crew:
    llm = build_llm()
    common = {
        "llm": llm,
        "verbose": False,
        "allow_delegation": False,
        "max_iter": 5,
    }

    creative = Agent(
        role="Креативщик",
        goal="Собрать контент-план: дата, время, тема и формат каждой публикации.",
        backstory=(
            "Ты планируешь контент для соцсетей. Смотришь на запрос, прошлый план "
            "и правки пользователя. Если просят убрать или изменить пункт, "
            "меняешь план, а не пишешь его заново без учёта правки."
        ),
        **common,
    )
    copywriter = Agent(
        role="Копирайтер",
        goal="Написать текст каждой публикации из контент-плана.",
        backstory=(
            "Ты пишешь готовые посты на русском языке по темам плана. "
            "Тон живой и конкретный, без пустых лозунгов. Если пользователь "
            "просит поправить формулировку, учитываешь эту правку."
        ),
        **common,
    )
    editor = Agent(
        role="Редактор",
        goal="Вычитать тексты и собрать единый документ: план и посты.",
        backstory=(
            "Ты правишь факты, повторы и тон. Не выкидываешь пункты плана, "
            "если пользователь этого прямо не просил. Итог — один документ "
            "с таблицей плана и текстами постов."
        ),
        **common,
    )
    marketer = Agent(
        role="Маркетолог",
        goal="Коротко ответить пользователю в чате по готовому результату.",
        backstory=(
            "Ты ведёшь диалог. Не повторяешь весь план: он уже показан отдельно. "
            "Пишешь 2–5 предложений: что сделано и что изменилось после правки."
        ),
        **common,
    )

    plan_task = Task(
        name="content_plan",
        agent=creative,
        description=(
            "Запрос пользователя:\n{request}\n\n"
            "Контекст диалога и прошлый результат:\n{history}\n\n"
            "Составь или обнови контент-план. У каждой публикации есть дата, "
            "время, тема и формат (пост, сторис, рилс, рассылка). "
            "Верни план таблицей в Markdown."
        ),
        expected_output="Markdown-таблица контент-плана: дата, время, тема, формат.",
    )
    copy_task = Task(
        name="post_texts",
        agent=copywriter,
        context=[plan_task],
        description=(
            "Запрос пользователя:\n{request}\n\n"
            "Контекст диалога:\n{history}\n\n"
            "По контент-плану из предыдущего шага напиши текст каждой публикации. "
            "Сохрани порядок пунктов плана."
        ),
        expected_output="Тексты всех публикаций из плана, каждый с заголовком темы.",
    )
    edit_task = Task(
        name="edited_pack",
        agent=editor,
        context=[plan_task, copy_task],
        description=(
            "Запрос пользователя:\n{request}\n\n"
            "Контекст диалога:\n{history}\n\n"
            "Сведи план и тексты в один документ. Исправь язык и противоречия. "
            "Соблюдай такую структуру:\n"
            + OUTPUT_FORMAT.replace("{", "(").replace("}", ")")
        ),
        expected_output=(
            "Один Markdown-документ: таблица контент-плана и вычитанные тексты постов."
        ),
    )
    reply_task = Task(
        name="user_reply",
        agent=marketer,
        context=[edit_task],
        description=(
            "Запрос пользователя:\n{request}\n\n"
            "Контекст диалога:\n{history}\n\n"
            "По вычитанному документу напиши короткий ответ в чат. "
            "Не вставляй таблицу и полные тексты постов."
        ),
        expected_output="Короткий ответ пользователю на русском, без полного плана.",
    )

    return Crew(
        agents=[creative, copywriter, editor, marketer],
        tasks=[plan_task, copy_task, edit_task, reply_task],
        process=Process.sequential,
        verbose=False,
        memory=False,
        step_callback=step_callback,
    )


def _by_name(output: CrewOutput) -> dict[str, str]:
    found: dict[str, str] = {}
    for item in output.tasks_output:
        if item.name:
            found[item.name] = item.raw or ""
    return found


def run_crew(history: str, request: str) -> tuple[str, str]:
    request = request.replace("{", "(").replace("}", ")")
    output = build_crew().kickoff(inputs={"history": history, "request": request})
    pieces = _by_name(output)
    content = pieces.get("edited_pack") or output.raw or ""
    reply = pieces.get("user_reply") or "Готово. Обновлённый план на панели результата."
    return content.strip(), reply.strip()
