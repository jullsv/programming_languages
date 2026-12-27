# GenPDF

Минималистичный сервис генерации PDF-документов.
Шаблоны сохраняются в SQLite; маркеры вида `{name}`, `{date}`, `{price}` обрабатываются с помощью t-strings Python.

## Используемые технологии

- Python 3.15
- FastAPI и Uvicorn (из `fastapi[standard]`)
- xhtml2pdf (Pisa)
- SQLite
- HTML, CSS, JavaScript и Quill.js 2.0.3
- UV (`pyproject.toml`, `uv.lock`)

## Запуск

Python 3.15. 
Перед запуском убедитесь, что установлен UV, иначе выполните:

```powershell
py -3.15 -m pip install uv
```

В корне проекта выполните:

```powershell
py -3.15 -m uv sync
```

Quill используется из локальной папки `static`. Если она отсутствует, скачайте файлы:

```powershell
New-Item -ItemType Directory -Force static
Invoke-WebRequest -UseBasicParsing https://cdn.jsdelivr.net/npm/quill@2.0.3/dist/quill.js -OutFile static/quill.js
Invoke-WebRequest -UseBasicParsing https://cdn.jsdelivr.net/npm/quill@2.0.3/dist/quill.snow.css -OutFile static/quill.snow.css
Invoke-WebRequest -UseBasicParsing https://cdn.jsdelivr.net/npm/quill@2.0.3/LICENSE -OutFile static/QUILL-LICENSE.txt
```

Запуск сервера:

```powershell
py -3.15 -m uv run python -m uvicorn pdf_server:app --host 127.0.0.1 --port 9002
```

Откройте http://127.0.0.1:9002/. Документация API: http://127.0.0.1:9002/docs.

На Windows используются системные шрифты Arial, на Linux — DejaVu Sans из `/usr/share/fonts/truetype/dejavu`. Дополнительные внешние ресурсы в PDF не поддерживаются.

## Использование

1. Введите название и текст шаблона. Маркеры записывайте как цельные слова в фигурных скобках, например `{name}`.
2. Нажмите кнопку «Создать» для добавления шаблона в базу. Для последующих изменений используется кнопка «Сохранить».
3. Заполните значения под редактором. После сохранения и изменения значений PDF обновляется справа.
4. Нажмите «СКАЧАТЬ», чтобы получить итоговый PDF.
5. Для удаления выберите шаблон и нажмите кнопку «Удалить».

База `templates.db` создаётся автоматически.

## API

| Метод | Путь | Назначение |
|---|---|---|
| GET | `/` | Интерфейс |
| GET | `/templates` | Список шаблонов |
| POST | `/templates` | Создание |
| GET | `/templates/{id}` | Получение |
| PUT | `/templates/{id}` | Изменение |
| DELETE | `/templates/{id}` | Удаление |
| POST | `/render/{id}` | Генерация PDF |
| GET | `/preview/{id}` | HTML с подстановкой |

При создании и изменении передаётся JSON с `name` и `html`. Например:

```json
{"name":"Договор","html":"<h1>Договор</h1><p>Имя: {name}</p>"}
```

Для генерации передаётся объект значений, например `{"name":"Юлия Иванова"}`. Если значение отсутствует, исходный маркер остаётся без замены.

GET `/preview/{id}` принимает JSON-тело согласно заданию, а также поддерживает параметры URL для совместимости с браузером. Пример: `/preview/1?name=Yuliya`.

## Демонстрация

![Работа приложения](demo.gif)

## Скриншоты

### Интерфейс приложения

![Интерфейс](screenshots/interface.jpg)

### Вывод в консоль

![Консоль](screenshots/console.jpg)
