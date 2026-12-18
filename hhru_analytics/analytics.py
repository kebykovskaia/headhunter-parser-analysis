import re
from pathlib import Path

import pandas as pd

skills = [
    "Python",
    "Java",
    "C++",
    "JavaScript",
    "Go",
    "PHP",
    "SQL",
    "PostgreSQL",
    "MySQL",
    "MongoDB",
    "Redis",
    "Django",
    "Flask",
    "FastAPI",
    "React",
    "Docker",
    "Kubernetes",
    "Git",
    "Linux",
    "Kafka",
    "API",
]


def find_skills(x):
    """
    Находит технические навыки в описании вакансии.
    Args:
        x: Описание вакансии в виде строки.
    Returns:
        Список найденных технических навыков.
    """
    result = []

    if not isinstance(x, str):
        return result

    for i in skills:
        pattern = r"(?<!\w)" + re.escape(i) + r"(?!\w)"

        if re.search(pattern, x, re.IGNORECASE):
            result.append(i)

    return result


def load_data(file_path):
    """
    Загружает набор данных и проверяет наличие необходимых столбцов.
    Args:
        file_path: Путь к JSON-файлу с вакансиями.
    Returns:
        DataFrame с загруженными вакансиями.
    Raises:
        FileNotFoundError: Если файл не найден.
        ValueError: Если файл содержит некорректные данные
            или отсутствуют необходимые столбцы.
    """
    file_path = Path(file_path)

    if not file_path.exists():
        raise FileNotFoundError(f"Файл не найден: {file_path}")

    try:
        df = pd.read_json(file_path)
    except ValueError as error:
        raise ValueError("Не удалось прочитать JSON-файл.") from error

    required_columns = [
        "id",
        "salary_from",
        "salary_to",
        "area",
        "experience",
        "description_clean",
        "key_skills",
    ]
    missing_columns = []

    for column in required_columns:
        if column not in df.columns:
            missing_columns.append(column)

    if missing_columns:
        raise ValueError(f"Отсутствуют необходимые столбцы: {missing_columns}")

    return df


# Удаляем повторяющиеся вакансии по идентификатору.
def clean_data(df):
    """
    Удаляет повторяющиеся вакансии из набора данных.
    Args:
        df: DataFrame с исходными вакансиями.
    Returns:
        DataFrame без повторяющихся вакансий.
    """
    original_count = len(df)

    df = df.drop_duplicates(subset="id", keep="first")

    removed_count = original_count - len(df)

    print(f"Удалено повторяющихся вакансий: {removed_count}")
    print(f"Количество уникальных вакансий: {len(df)}")

    return df


# Рассчитываем оценочную зарплату по указанным границам.
def calculate_salary(df):
    """
    Рассчитывает оценочную зарплату для каждой вакансии.
    Args:
        df: DataFrame с данными о вакансиях.
    Returns:
        DataFrame с новым столбцом salary_estimate.
    """
    df = df.copy()

    df["salary_estimate"] = df[["salary_from", "salary_to"]].mean(axis=1)

    return df


# Ищем технические навыки в описаниях вакансий.
def extract_skills(df):
    """
    Извлекает технические навыки из описаний вакансий.
    Args:
        df: DataFrame с описаниями вакансий.
    Returns:
        DataFrame с новым столбцом extracted_skills.
    """
    df = df.copy()

    df["extracted_skills"] = df["description_clean"].apply(find_skills)

    return df


def analyze_skill_counts(df):
    """
    Подсчитывает частоту упоминания каждого технического навыка.

    Args:
        df: DataFrame со списками извлечённых навыков.

    Returns:
        DataFrame с названиями навыков и количеством вакансий.
    """
    skill_counts = {}

    for vacancy_skills in df["extracted_skills"]:
        for skill in vacancy_skills:
            if skill not in skill_counts:
                skill_counts[skill] = 0
            skill_counts[skill] += 1

    results = []

    for skill, count in skill_counts.items():
        results.append({"skill": skill, "vacancy_count": count})

    result_df = pd.DataFrame(results)

    if not result_df.empty:
        result_df = result_df.sort_values(by="vacancy_count", ascending=False)

    return result_df


def analyze_key_skills(df):
    """
    Подсчитывает частоту указания ключевых навыков в вакансиях.
    Args:
        df: DataFrame с исходными ключевыми навыками.
    Returns:
        DataFrame с названиями ключевых навыков и количеством вакансий.
    """
    key_skill_counts = {}

    for vacancy_skills in df["key_skills"]:
        for skill in vacancy_skills:
            skill = skill.strip().lower()

            if skill != "":
                if skill not in key_skill_counts:
                    key_skill_counts[skill] = 0

                key_skill_counts[skill] += 1

    results = []

    for skill, count in key_skill_counts.items():
        results.append({"key_skill": skill, "vacancy_count": count})

    result_df = pd.DataFrame(results)

    if not result_df.empty:
        result_df = result_df.sort_values(by="vacancy_count", ascending=False)

    return result_df


# Разделяем вакансии на группы с высокой и низкой зарплатой.
def analyze_high_salary_skills(df):
    """
    Сравнивает частоту технических навыков в вакансиях
    с высокой и низкой зарплатой.
    Args:
        df: DataFrame с оценочными зарплатами и извлечёнными навыками.
    Returns:
        DataFrame с количеством вакансий для каждого навыка
        в двух зарплатных группах.
    Raises:
        ValueError: Если нет вакансий с указанной зарплатой.
    """
    salary_df = df.dropna(subset=["salary_estimate"]).copy()

    if salary_df.empty:
        raise ValueError("Нет вакансий с указанной зарплатой.")

    median_salary = salary_df["salary_estimate"].median()

    salary_df["salary_group"] = salary_df["salary_estimate"].apply(
        lambda salary: "high" if salary >= median_salary else "low"
    )
    skill_counts = {}

    for _, row in salary_df.iterrows():
        group = row["salary_group"]

        for skill in row["extracted_skills"]:
            if skill not in skill_counts:
                skill_counts[skill] = {"high": 0, "low": 0}

            skill_counts[skill][group] += 1

    results = []

    for skill, counts in skill_counts.items():
        results.append(
            {"skill": skill, "high_salary_count": counts["high"], "low_salary_count": counts["low"]}
        )

    result_df = pd.DataFrame(results)

    if not result_df.empty:
        result_df = result_df.sort_values(by="high_salary_count", ascending=False)
    return result_df


def analyze_keyword_salary(df):
    """
    Анализирует связь между количеством технических навыков
    и оценочной зарплатой в вакансиях.
    Args:
        df: DataFrame с оценочными зарплатами и извлечёнными навыками.
    Returns:
        DataFrame с количеством навыков и оценочной зарплатой.
    Raises:
         ValueError: Если нет вакансий с указанной зарплатой.
    """
    salary_df = df.dropna(subset=["salary_estimate"]).copy()

    if salary_df.empty:
        raise ValueError("Нет вакансий с указанной зарплатой.")

    salary_df["keyword_count"] = salary_df["extracted_skills"].apply(len)

    result_df = (
        salary_df.groupby("keyword_count")
        .agg(
            vacancy_count=("id", "count"),
            average_salary=("salary_estimate", "mean"),
            median_salary=("salary_estimate", "median"),
        )
        .reset_index()
    )

    result_df["average_salary"] = result_df["average_salary"].round(2)

    result_df["median_salary"] = result_df["median_salary"].round(2)

    return result_df.sort_values(by="keyword_count")


# Сравниваем навыки из key_skills и описаний вакансий.
def compare_skill_sources(df):
    """
    Сравнивает навыки из key_skills и описаний вакансий.
    Args:
        df: DataFrame с исходными и извлечёнными навыками.
    Returns:
        DataFrame со сравнением двух источников навыков.
    """
    comparison_results = []

    for _, row in df.iterrows():
        key_skills = set()

        for skill in row["key_skills"]:
            skill = skill.strip().lower()

            if skill != "":
                key_skills.add(skill)

        extracted_skills = set()

        for skill in row["extracted_skills"]:
            extracted_skills.add(skill.lower())

        common_skills = key_skills.intersection(extracted_skills)
        only_key_skills = key_skills.difference(extracted_skills)
        only_description = extracted_skills.difference(key_skills)

        comparison_results.append(
            {
                "id": row["id"],
                "key_skills_count": len(key_skills),
                "extracted_skills_count": len(extracted_skills),
                "common_skills": ", ".join(sorted(common_skills)),
                "only_key_skills": ", ".join(sorted(only_key_skills)),
                "only_description": ", ".join(sorted(only_description)),
            }
        )

    return pd.DataFrame(comparison_results)


def analyze_skill_combinations(df):
    """
    Анализирует зарплаты в вакансиях с сочетаниями технических навыков.
    Args:
        df: DataFrame с оценочными зарплатами и извлечёнными навыками.
    Returns:
        DataFrame со статистикой зарплат для сочетаний навыков.
    Raises:
       ValueError: Если нет вакансий с указанной зарплатой.
    """
    salary_df = df.dropna(subset=["salary_estimate"]).copy()

    if salary_df.empty:
        raise ValueError("Нет вакансий с указанной зарплатой.")

    combination_data = {}

    for _, row in salary_df.iterrows():
        vacancy_skills = sorted(set(row["extracted_skills"]))

        if len(vacancy_skills) < 2:
            continue

        for i in range(len(vacancy_skills)):
            for j in range(i + 1, len(vacancy_skills)):
                combination = (vacancy_skills[i], vacancy_skills[j])

                if combination not in combination_data:
                    combination_data[combination] = []

                combination_data[combination].append(row["salary_estimate"])

    results = []

    for combination, salaries in combination_data.items():
        results.append(
            {
                "skill_combination": " + ".join(combination),
                "vacancy_count": len(salaries),
                "average_salary": round(sum(salaries) / len(salaries), 2),
                "median_salary": round(pd.Series(salaries).median(), 2),
            }
        )

    result_df = pd.DataFrame(results)

    if not result_df.empty:
        result_df = result_df.sort_values(by="vacancy_count", ascending=False)

    return result_df


def save_results(results, output_dir):
    """
    Сохраняет результаты анализа в отдельные CSV-файлы.
    Args:
        results: Словарь с названиями файлов и таблицами результатов.
        output_dir: Папка для сохранения CSV-файлов.
    Returns:
        Список путей к сохранённым файлам.
    """
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    saved_files = []

    for file_name, result_df in results.items():
        file_path = output_dir / file_name
        result_df.to_csv(file_path, index=False, encoding="utf-8-sig")
        saved_files.append(file_path)

        print(f"Сохранён файл: {file_path}")

    return saved_files


def main():
    """
    Запускает полный анализ вакансий и сохраняет результаты.
    Загружает данные, очищает их, рассчитывает зарплаты,
    извлекает навыки и выполняет анализ четырёх гипотез.
    """
    input_path = input("Введите путь к JSON-файлу: ")
    output_path = input("Введите папку для сохранения результатов: ")
    try:
        df = load_data(input_path)
        df = clean_data(df)
        df = calculate_salary(df)
        df = extract_skills(df)

        high_salary_results = analyze_high_salary_skills(df)
        keyword_salary_results = analyze_keyword_salary(df)
        skill_comparison_results = compare_skill_sources(df)
        combination_results = analyze_skill_combinations(df)

        results = {
            "high_salary_skills.csv": high_salary_results,
            "keyword_salary_analysis.csv": keyword_salary_results,
            "skill_sources_comparison.csv": skill_comparison_results,
            "skill_combinations.csv": combination_results,
        }
        saved_files = save_results(results, output_path)
        print("\nАнализ успешно завершён.")
        print(f"Создано файлов: {len(saved_files)}")

    except (FileNotFoundError, ValueError) as error:
        print(f"Ошибка: {error}")


if __name__ == "__main__":
    main()
