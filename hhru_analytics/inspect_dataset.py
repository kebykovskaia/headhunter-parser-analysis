from pathlib import Path

import pandas as pd

# Загрузка нового набора данных
file_path = Path(__file__).parent / "vacancies.json"
df = pd.read_json(file_path)

# Общая информация о наборе данных
print("Размер набора данных:")
print(df.shape)

print("\nНазвания столбцов:")
print(df.columns.tolist())

print("\nИнформация о наборе данных:")
df.info()

# Проверка пропущенных значений
print("\nКоличество пропущенных значений:")
print(df.isna().sum())

# Проверка повторяющихся идентификаторов
print("\nКоличество повторяющихся ID:")
print(df["id"].duplicated().sum())

# Просмотр первых пяти вакансий
print("\nПервые пять вакансий:")
print(df.head())

# Проверка типов данных
print("\nТипы данных:")
print(df.dtypes)

# Проверка зарплат
print("\nИнформация о зарплатах:")
print(df[["salary_from", "salary_to"]].describe())

# Проверка навыков
print("\nПримеры ключевых навыков:")
print(df["key_skills"].head(10))
# Проверка повторяющихся вакансий
duplicates = df[df["id"].duplicated(keep=False)]

print("\nПовторяющиеся вакансии:")
print(duplicates.to_string(index=False))

# Проверка наличия зарплат
both = df["salary_from"].notna() & df["salary_to"].notna()
only_from = df["salary_from"].notna() & df["salary_to"].isna()
only_to = df["salary_from"].isna() & df["salary_to"].notna()
neither = df["salary_from"].isna() & df["salary_to"].isna()

print("\nНаличие зарплат:")
print("Указаны обе границы:", both.sum())
print("Указана только минимальная зарплата:", only_from.sum())
print("Указана только максимальная зарплата:", only_to.sum())
print("Зарплата не указана:", neither.sum())

# Проверка пустых списков ключевых навыков
empty_skills = df["key_skills"].apply(len) == 0

print("\nВакансии без ключевых навыков:", empty_skills.sum())
print("Вакансии с ключевыми навыками:", (~empty_skills).sum())

# Распределение вакансий по опыту работы
print("\nРаспределение по опыту работы:")
print(df["experience"].value_counts())

# Распределение вакансий по регионам
print("\nРаспределение по регионам:")
print(df["area"].value_counts().head(15))
