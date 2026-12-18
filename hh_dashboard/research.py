"""Разведочный анализ. Группы выбираются по частоте, без отбора по зарплате."""

import math
import random
import re
from collections import Counter
from itertools import combinations
from statistics import median


def discover(rows):
    """Термины из тегов всей выборки. Без тегов ищем характерные слова TF-IDF."""
    # Считаю, сколько раз каждый тег встретился в файле.
    tags = Counter()
    for row in rows:
        for tag in row["key_skills"]:
            # Одну букву легко перепутать с предлогом.
            if 2 <= len(tag) <= 70 and "," not in tag:
                tags[tag] += 1

    if not tags:
        return text_only(rows), "TF-IDF без тегов · ключевые слова, возможен шум"

    # При одинаковой частоте оставляю алфавитный порядок.
    words = sorted(tags)
    words.sort(key=tags.get, reverse=True)
    patterns = {}
    for word in words[:300]:
        # Границы нужны, чтобы Java не попала в JavaScript.
        patterns[word] = re.compile(r"(?<!\w)" + re.escape(word) + r"(?!\w)")

    found = []
    for row in rows:
        text = row["description_clean"].lower()
        terms = []
        for word, pattern in patterns.items():
            if word in text and pattern.search(text):
                terms.append(word)
        found.append(sorted(terms[:30]))
    return found, "Термины из тегов выборки"


def text_only(rows):
    # Если тегов нет, ищу слова, характерные для конкретной вакансии.
    documents = []
    frequency = Counter()
    for row in rows:
        words = re.findall(r"[\w+#-]{4,}", row["description_clean"].lower())
        documents.append(Counter(words))
        frequency.update(set(words))

    found = []
    for document in documents:
        scores = {}
        for word, count in document.items():
            if word.isnumeric() or frequency[word] == len(rows):
                continue
            tf = 1 + math.log(count)
            idf = math.log((len(rows) + 1) / (frequency[word] + 1))
            scores[word] = tf * idf
        best = sorted(scores, key=scores.get, reverse=True)
        found.append(sorted(best[:10]))
    return found


def ranks(values):
    # Для равных значений беру среднее место в списке.
    positions = {}
    for i, x in enumerate(sorted(values)):
        positions.setdefault(x, []).append(i)
    return [sum(positions[x]) / len(positions[x]) - (len(values) - 1) / 2 for x in values]


def permutation(values, stat, repeats=1999):
    # Фиксирую число, чтобы при повторном запуске результат не менялся.
    rng = random.Random(42)
    observed = stat(values)
    sample = list(values)
    hits = 0
    for _ in range(repeats):
        rng.shuffle(sample)
        if abs(stat(sample)) >= abs(observed) - 1e-12:
            hits += 1
    return observed, (hits + 1) / (repeats + 1)


def result(label, effect, p, n):
    return {"Сравнение": label, "N": n, "Эффект": round(effect, 4), "p-value": p}


def test_skill(pay, skills):
    # Вакансии с зарплатой ровно по медиане идут в верхнюю группу.
    middle = median(pay)
    high = []
    low = []
    for i, salary in enumerate(pay):
        if salary >= middle:
            high.append(i)
        else:
            low.append(i)
    if len(high) < 3 or len(low) < 3:
        return None

    counts = Counter()
    for words in skills:
        counts.update(sorted(words))
    for skill, count in counts.most_common():
        if 3 <= count <= len(pay) - 3:
            name = skill
            break
    else:
        return None

    def difference(values):
        upper = sum(values[i] for i in high) / len(high)
        lower = sum(values[i] for i in low) / len(low)
        return (upper - lower) * 100

    present = [int(name in words) for words in skills]
    effect, p = permutation(present, difference)
    return result(f"{name} · доля от медианы минус доля ниже неё, п. п.", effect, p, len(pay))


def test_count(pay, skills):
    # Для ранговой корреляции сравниваю места в двух списках.
    x = ranks([len(words) for words in skills])
    y = ranks(pay)
    norm = math.sqrt(sum(a * a for a in x) * sum(b * b for b in y))
    if norm == 0:
        return None

    def correlation(values):
        total = 0
        for i in range(len(x)):
            total += x[i] * values[i]
        return total / norm

    effect, p = permutation(y, correlation)
    return result("Число терминов и зарплата · ранговая корреляция ρ", effect, p, len(pay))


def test_sources(rows, terms):
    if not any(row["key_skills"] for row in rows):
        return None
    # Тут зарплата не нужна. Пропускаю только совпадения по количеству.
    more = 0
    less = 0
    for i, row in enumerate(rows):
        tags = len(row["key_skills"])
        words = len(terms[i])
        if words > tags:
            more += 1
        elif words < tags:
            less += 1
    n = more + less
    if n == 0:
        return None
    tail = sum(math.comb(n, k) for k in range(min(more, less) + 1))
    p = min(1.0, 2 * tail / 2**n)
    return result(
        "Текст против тегов · баланс знаков разницы числа терминов", (more - less) / n, p, n
    )


def test_pair(pay, skills, currency):
    counts = Counter()
    for words in skills:
        counts.update(combinations(sorted(words), 2))

    # Беру самую частую пару, для которой хватает данных.
    for (x, y), count in counts.most_common():
        if count < 3:
            return None
        if x in y.split() or y in x.split():
            continue
        both = []
        one = []
        for i, words in enumerate(skills):
            if x in words and y in words:
                both.append(pay[i])
            elif x in words or y in words:
                one.append(pay[i])

        if len(one) >= 3:
            break
    else:
        return None

    def difference(values):
        # Сначала в списке зарплаты с обоими навыками, затем с одним.
        return median(values[:count]) - median(values[count:])

    effect, p = permutation(both + one, difference)
    label = f"{x} + {y} · медиана пары минус медиана с одним из двух, {currency}"
    return result(label, effect, p, len(both) + len(one))


def compare(rows, terms):
    # Индекс результата совпадает с номером вкладки, начиная с нуля.
    tests = [None] * 4
    tests[2] = test_sources(rows, terms)
    pay = []
    skills = []
    for i, row in enumerate(rows):
        if row["salary_estimate"] is not None:
            pay.append(row["salary_estimate"])
            skills.append(set(terms[i]))

    if len(pay) >= 6:
        tests[0] = test_skill(pay, skills)
        tests[1] = test_count(pay, skills)
        tests[3] = test_pair(pay, skills, rows[0].get("currency", "RUB"))

    # Четыре проверки, поэтому умножаю p на 4.
    for item in tests:
        if item:
            p = item["p-value"]
            adjusted = min(1.0, 4 * p)
            item["p с поправкой"] = float(f"{adjusted:.5g}")
            item["p-value"] = float(f"{p:.5g}")
    return tests


def describe(item):
    if not item:
        return "Тест недоступен для этой выборки. Проверьте размер групп и наличие данных."
    verdict = (
        "Различие статистически значимо"
        if item["p с поправкой"] < 0.05
        else "Статистической значимости не выявлено"
    )
    return (
        f"{item['Сравнение']}. N = {item['N']}. Эффект = {item['Эффект']}. "
        f"p-value = {item['p-value']}, p с поправкой = {item['p с поправкой']}. "
        f"{verdict} при уровне 0,05."
    )
