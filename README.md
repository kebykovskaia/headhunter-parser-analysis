# headhunter-parser-analysis
Инструмент для анализа вакансий на HeadHunter по ключевым словам и описанию

## Возможности
- Парсинг вакансий с hh.ru по запросу (навык, должность, регион)
- Сохранение в JSON со схемой: id, salary_from, salary_to, area, experience, description_clean, key_skills
- Анализ топ навыков, распределения зарплат, требований работодателей
- Веб-интерфейс на Streamlit с графиками и таблицами
- Генерация HTML-отчёта для отправки коллегам

## Быстрый старт

### 1. Скачать проект
git clone https://github.com/kebykovskaia/headhunter-parser-analysis.git
cd headhunter-parser-analysis

Или скачать ZIP с GitHub и распаковать.

### 2. Установить Python 3.10+
Скачать с python.org, при установке поставить галочку "Add Python to PATH".
Проверка: python --version

### 3. Создать виртуальное окружение
python -m venv .venv

Активация (Windows):
.venv\Scripts\activate

Активация (macOS/Linux):
source .venv/bin/activate

### 4. Установить зависимости
pip install -r requirements.txt

### 5. Запустить дашборд
python -m streamlit run hh_dashboard/app.py

Откроется браузер на http://localhost:8501

## Альтернативные способы запуска

### Офлайн-режим (без Streamlit, только анализ готовых данных)
Windows: двойной клик по offline.cmd
Или из консоли: python hh_dashboard/offline.py
Адрес: http://localhost:8000

## Как пользоваться дашбордом

1. В меню слева выбрать "Поиск на hh.ru"
2. Ввести запрос (например, "Python", "аналитик данных")
3. Выбрать город (1 — Москва, 2 — СПб)
4. Нажать "Начать поиск" и подождать 1-2 минуты
5. Данные автоматически сохранятся в data/vacancies.json
6. После поиска откроются вкладки: Зарплаты, Навыки, Опыт, Компании
7. Можно скачать таблицы в CSV кнопкой "Скачать CSV"

Если у вас уже есть JSON с вакансиями — выберите "Файл JSON" в меню слева и загрузите файл.


## Зависимости
streamlit>=1.30
pandas>=2.0
requests>=2.31
beautifulsoup4>=4.12
pydantic>=2.5
tenacity>=8.2
pymorphy3>=2.0
pytest>=7.4
ruff>=0.4

