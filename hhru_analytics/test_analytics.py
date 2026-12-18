import pandas as pd
import pytest
from analytics import (
    analyze_high_salary_skills,
    analyze_key_skills,
    analyze_keyword_salary,
    analyze_skill_combinations,
    analyze_skill_counts,
    calculate_salary,
    clean_data,
    compare_skill_sources,
    extract_skills,
    find_skills,
    load_data,
    save_results,
)


def test_find_skills_detects_technical_skills():
    description = "We need a Python developer with SQL and Docker experience."
    result = find_skills(description)
    assert result == ["Python", "SQL", "Docker"]


def test_find_skills_returns_empty_list():
    description = "We are looking for a friendly and responsible person."
    result = find_skills(description)
    assert result == []


def test_clean_data_removes_duplicates():
    df = pd.DataFrame({
        "id": [101, 102, 102, 103],
        "area": ["Moscow", "Moscow",
                 "Moscow", "Kazan"]})
    result = clean_data(df)
    assert len(result) == 3
    assert result["id"].nunique() == 3


def test_clean_data_keeps_unique_vacancies():
    df = pd.DataFrame({
        "id": [101, 102, 103],
        "area": ["Moscow", "Moscow", "Kazan"]})
    result = clean_data(df)
    assert len(result) == 3


def test_calculate_salary():
    df = pd.DataFrame({
        "salary_from": [100000, 150000, None, None],
        "salary_to": [200000, None, 250000, None]})
    result = calculate_salary(df)
    assert result.loc[0, "salary_estimate"] == 150000
    assert result.loc[1, "salary_estimate"] == 150000
    assert result.loc[2, "salary_estimate"] == 250000
    assert pd.isna(result.loc[3, "salary_estimate"])


def test_calculate_salary_does_not_change_original_data():
    df = pd.DataFrame({"salary_from": [100000], "salary_to": [200000]})
    calculate_salary(df)
    assert "salary_estimate" not in df.columns


def test_analyze_keyword_salary():
    df = pd.DataFrame({
        "id": [101, 102, 103, 104],
        "salary_estimate": [100000, 200000, 300000, 400000],
        "extracted_skills": [
            [], ["Python"],
            ["Python", "SQL"],
            ["Python", "SQL", "Docker"]]})
    result = analyze_keyword_salary(df)
    assert len(result) == 4
    assert result.loc[0, "keyword_count"] == 0
    assert result.loc[0, "vacancy_count"] == 1
    assert result.loc[1, "average_salary"] == 200000
    assert result.loc[2, "median_salary"] == 300000


def test_analyze_keyword_salary_without_salaries():
    df = pd.DataFrame({
        "id": [101],
        "salary_estimate": [None],
        "extracted_skills": [["Python"]]})
    with pytest.raises(ValueError):
        analyze_keyword_salary(df)


def test_compare_skill_sources():
    df = pd.DataFrame({
        "id": [101],
        "key_skills": [["Python", "SQL", "Communication"]],
        "extracted_skills": [["Python", "Docker"]]})
    result = compare_skill_sources(df)
    assert result.loc[0, "key_skills_count"] == 3
    assert result.loc[0, "extracted_skills_count"] == 2
    assert result.loc[0, "common_skills"] == "python"
    assert result.loc[0, "only_key_skills"] == "communication, sql"
    assert result.loc[0, "only_description"] == "docker"


def test_compare_skill_sources_with_empty_skills():
    df = pd.DataFrame({
        "id": [102],
        "key_skills": [[]],
        "extracted_skills": [[]]})
    result = compare_skill_sources(df)
    assert result.loc[0, "key_skills_count"] == 0
    assert result.loc[0, "extracted_skills_count"] == 0
    assert result.loc[0, "common_skills"] == ""


def test_extract_skills():
    df = pd.DataFrame({
        "description_clean":
        ["Python developer with SQL", "Java developer with Docker"]})
    result = extract_skills(df)
    assert result.loc[0, "extracted_skills"] == ["Python", "SQL"]
    assert result.loc[1, "extracted_skills"] == ["Java", "Docker"]


def test_extract_skills_without_technical_skills():
    df = pd.DataFrame({
        "description_clean": ["Friendly and responsible person"]})
    result = extract_skills(df)
    assert result.loc[0, "extracted_skills"] == []


def test_analyze_skill_counts():
    df = pd.DataFrame({
        "extracted_skills": [
            ["Python", "SQL"],
            ["Python", "Docker"],
            ["Python", "SQL"]]})

    result = analyze_skill_counts(df)
    result = result.set_index("skill")
    assert result.loc["Python", "vacancy_count"] == 3
    assert result.loc["SQL", "vacancy_count"] == 2
    assert result.loc["Docker", "vacancy_count"] == 1


def test_analyze_skill_counts_with_empty_skills():
    df = pd.DataFrame({"extracted_skills": [[], [], []]})

    result = analyze_skill_counts(df)

    assert result.empty


def test_analyze_high_salary_skills():
    df = pd.DataFrame({
        "salary_estimate": [100000, 200000, 300000, 400000],
        "extracted_skills": [
            ["SQL"],
            ["Python", "SQL"],
            ["Python"],
            ["Python", "Docker"]]})

    result = analyze_high_salary_skills(df)
    result = result.set_index("skill")

    assert result.loc["Python", "high_salary_count"] == 2
    assert result.loc["Python", "low_salary_count"] == 1
    assert result.loc["SQL", "high_salary_count"] == 0
    assert result.loc["SQL", "low_salary_count"] == 2


def test_analyze_high_salary_skills_without_salaries():
    df = pd.DataFrame({
        "salary_estimate": [None, None],
        "extracted_skills": [["Python"], ["Docker"]]})

    with pytest.raises(ValueError):
        analyze_high_salary_skills(df)


def test_analyze_skill_combinations():
    df = pd.DataFrame({
        "salary_estimate": [100000, 300000, 200000],
        "extracted_skills": [
            ["Python", "SQL"],
            ["Python", "SQL", "Docker"],
            ["Python"]]})

    result = analyze_skill_combinations(df)
    result = result.set_index("skill_combination")
    assert result.loc["Python + SQL", "vacancy_count"] == 2
    assert result.loc["Python + SQL", "average_salary"] == 200000
    assert result.loc["Python + SQL", "median_salary"] == 200000
    assert result.loc["Docker + Python", "vacancy_count"] == 1


def test_analyze_skill_combinations_without_salaries():
    df = pd.DataFrame({
        "salary_estimate": [None, None],
        "extracted_skills": [["Python", "SQL"], ["Docker", "Java"]]})

    with pytest.raises(ValueError):
        analyze_skill_combinations(df)


def test_load_data(tmp_path):
    data = [{
        "id": 101,
        "salary_from": 100000,
        "salary_to": 200000,
        "area": "Moscow",
        "experience": "От 1 года до 3 лет",
        "description_clean": "Python developer",
        "key_skills": ["Python", "SQL"]}]

    file_path = tmp_path / "test_vacancies.json"
    pd.DataFrame(data).to_json(file_path, orient="records", force_ascii=False)

    result = load_data(file_path)
    assert len(result) == 1
    assert result.loc[0, "id"] == 101
    assert "key_skills" in result.columns


def test_load_data_file_not_found():
    with pytest.raises(FileNotFoundError):
        load_data("nonexistent_vacancies.json")


def test_save_results(tmp_path):
    results = {
        "skills.csv": pd.DataFrame({
            "skill": ["Python", "SQL"], "vacancy_count": [10, 5]})}

    saved_files = save_results(results, tmp_path)
    assert len(saved_files) == 1
    assert saved_files[0].exists()
    saved_df = pd.read_csv(saved_files[0])
    assert saved_df.loc[0, "skill"] == "Python"
    assert saved_df.loc[0, "vacancy_count"] == 10


def test_save_results_creates_output_folder(tmp_path):
    output_folder = tmp_path / "new_results"

    results = {
        "skills.csv": pd.DataFrame({
            "skill": ["Python"], "vacancy_count": [10]})}

    save_results(results, output_folder)
    assert output_folder.exists()
    assert (output_folder / "skills.csv").exists()


def test_analyze_key_skills():
    df = pd.DataFrame({
        "key_skills": [
            ["Python", "SQL"],
            ["Python", "Communication"],
            ["SQL"]]})

    result = analyze_key_skills(df)
    result = result.set_index("key_skill")

    assert result.loc["python", "vacancy_count"] == 2
    assert result.loc["sql", "vacancy_count"] == 2
    assert result.loc["communication", "vacancy_count"] == 1


def test_analyze_key_skills_with_empty_lists():
    df = pd.DataFrame({"key_skills": [[], [], []]})

    result = analyze_key_skills(df)
    assert result.empty
