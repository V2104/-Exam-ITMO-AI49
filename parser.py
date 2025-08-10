import json
import re
from pathlib import Path
import requests
from bs4 import BeautifulSoup

DATA_PATH = Path(__file__).parent / "data.json"

# Ссылки из задания
URLS = [
    "https://abit.itmo.ru/program/master/ai",
    "https://abit.itmo.ru/program/master/ai_product",
]

def fetch(url: str) -> str:
    resp = requests.get(url, timeout=20)
    resp.raise_for_status()
    return resp.text

def extract_text_list(soup, header_keywords):
    """
    Пытаемся найти блоки рядом с заголовками типа 'дисциплины', 'учебный план' и т.п.
    Возвращаем список строк (возможные названия предметов).
    """
    texts = []
    headers = soup.find_all(re.compile('^h[1-6]$'))
    for h in headers:
        title = h.get_text(strip=True).lower()
        if any(k in title for k in header_keywords):
            # берем несколько следующих тегов списков/параграфов
            for sib in h.find_all_next(limit=50):
                name = sib.name or ""
                if name in {"h1","h2","h3","h4","h5","h6"} and sib is not h:
                    break
                if name in {"ul","ol"}:
                    for li in sib.find_all("li"):
                        t = li.get_text(" ", strip=True)
                        if t and len(t) > 1:
                            texts.append(t)
                if name == "p":
                    t = sib.get_text(" ", strip=True)
                    if t and len(t) > 1:
                        texts.append(t)
    return texts

def guess_courses(lines):
    """
    Из текста вытаскиваем кандидатов на названия дисциплин:
    - убираем слишком короткое
    - фильтруем по наличию букв/цифр
    - режем по разделителям
    """
    out = []
    for line in lines:
        parts = re.split(r"[•\-–•·;\n]|\\n|,", line)
        for p in parts:
            s = p.strip()
            if len(s) < 3:
                continue
            # грубая эвристика: в названии есть буквы и нет сплошного капслока из 1-2 слов
            if re.search(r"[А-Яа-яA-Za-z]", s):
                out.append(s)
    # уникализируем, сохраняя порядок
    seen = set()
    uniq = []
    for x in out:
        k = x.lower()
        if k not in seen:
            seen.add(k)
            uniq.append(x)
    return uniq

def parse_program(url: str):
    html = fetch(url)
    soup = BeautifulSoup(html, "html.parser")
    title = soup.title.get_text(strip=True) if soup.title else url
    raw_lines = extract_text_list(soup, header_keywords=[
        "дисциплин", "учебн", "модул", "план", "программа", "курсы"
    ])
    courses = guess_courses(raw_lines)
    return {
        "url": url,
        "title": title,
        "courses": courses,
        "tags": derive_tags(courses),
    }

def derive_tags(courses):
    """Грубая классификация курсов по тегам для рекомендаций."""
    tags = set()
    for c in courses:
        low = c.lower()
        if any(k in low for k in ["ml", "машин", "обучен", "computer vision", "cv", "нейрон"]):
            tags.add("ml")
        if any(k in low for k in ["data", "данн", "etl", "sql", "аналит"]):
            tags.add("data")
        if any(k in low for k in ["product", "продакт", "управлен", "маркет"]):
            tags.add("product")
        if any(k in low for k in ["math", "матем", "вероят", "оптимизац", "статист"]):
            tags.add("math")
        if any(k in low for k in ["algo", "алгорит", "структур", "complexity"]):
            tags.add("algo")
        if any(k in low for k in ["mlops", "devops", "pipelin", "docker", "kubern"]):
            tags.add("mlops")
    return sorted(tags)

def main():
    data = {}
    for url in URLS:
        try:
            data[url] = parse_program(url)
            print(f"OK: {url} -> {len(data[url]['courses'])} courses")
        except Exception as e:
            print(f"WARN: {url}: {e}")
    DATA_PATH.write_text(json.dumps(data, ensure_ascii=False, indent=2))
    print(f"Saved to {DATA_PATH}")

if __name__ == "__main__":
    main()
