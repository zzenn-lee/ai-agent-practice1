"""ID 검사 공통 로직: notes/FEATURE_MAP.md의 ID와 테스트 주석이 CLAUDE.md 「이름 규칙」대로인지 본다.

`test_2_ids.py`(catalog)와 `test_3_ids.py`(reservations)가 가져다 쓴다. 테스트를 불러오지 않고 파일만 읽는다.
"""

import ast
import re
from collections import Counter

from django.conf import settings

MAP_PATH = "notes/FEATURE_MAP.md"
DOMAINS = "CATALOG|PRICING|PICKUP|COMMON"
TYPES = "FUNC|REG|INT|PERF"
FEATURE_ID = re.compile(rf"F-(?:{DOMAINS})-(?!000)\d{{3}}")
TEST_ID = re.compile(rf"T-(?:{DOMAINS})-(?!000)\d{{3}}-(?:{TYPES})-(?!000)\d{{3}}")
# 형식이 틀린 ID도 찾아내려고 넓게 잡는다
ANY_ID = re.compile(r"(?<![\w-])[FT]-[A-Z]+-\d+(?:-[A-Z]+-\d+)?")
TEST_ENTRY = re.compile(r"(\S+)\s*→\s*`([\w.]+)`")
# 문제 1의 테스트는 ID 규칙(문제 2 · 3부터)보다 먼저 만들어 주석에 ID가 없다
NO_COMMENT_ID_FILES = re.compile(r"test_1_\w+")


def read_map():
    return (settings.BASE_DIR / MAP_PATH).read_text(encoding="utf-8")


def map_rows(text):
    """「매핑」 표의 행 → [(기능 ID, [(테스트 ID, 테스트 라벨)], 테스트 칸 원문)]."""
    rows = []
    for line in text.splitlines():
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if line.startswith("|") and len(cells) == 5 and cells[0] not in ("기능 ID", "") and set(cells[0]) != {"-"}:
            entries = [part.strip() for part in cells[3].split("<br>") if part.strip()]
            matches = [TEST_ENTRY.fullmatch(part) for part in entries]
            rows.append((cells[0], [m.groups() if m else (part, "") for m, part in zip(matches, entries)]))
    return rows


def test_comments(app):
    """앱의 테스트 함수 → {라벨: 바로 위 주석 줄}. ID 검사 파일(test_N_ids.py)은 뺀다."""
    found = {}
    for file in sorted((settings.BASE_DIR / app / "tests").glob("test_*.py")):
        if file.stem.endswith("_ids"):
            continue
        source = file.read_text(encoding="utf-8")
        lines = source.splitlines()
        for node in ast.walk(ast.parse(source)):
            if not isinstance(node, ast.ClassDef):
                continue
            for function in node.body:
                if isinstance(function, ast.FunctionDef) and function.name.startswith("test_"):
                    first = min([function.lineno] + [d.lineno for d in function.decorator_list])
                    above = lines[first - 2].strip()
                    label = f"{app}.tests.{file.stem}.{node.name}.{function.name}"
                    found[label] = above if above.startswith("#") else ""
    return found


def duplicates(values):
    return [value for value, count in Counter(values).items() if count > 1]


def format_errors(text):
    """매핑의 ID 형식과, 테스트 ID가 그 행의 기능 ID를 따르는지."""
    errors = []
    for feature, tests in map_rows(text):
        if not FEATURE_ID.fullmatch(feature):
            errors.append(f"기능 ID 형식: {feature}")
        for test_id, label in tests:
            if not label:
                errors.append(f"{feature}: 테스트 칸을 「ID → `라벨`」로 읽을 수 없다: {test_id}")
            elif not TEST_ID.fullmatch(test_id):
                errors.append(f"테스트 ID 형식: {test_id}")
            elif not test_id.startswith(f"T-{feature[2:]}-"):
                errors.append(f"{feature}의 행에 다른 기능의 테스트 ID: {test_id}")
    return errors


def duplicate_errors(text, app):
    """매핑 안, 그리고 테스트 주석끼리 겹치는 ID."""
    rows = map_rows(text)
    tests = [entry for _, entries in rows for entry in entries if entry[1]]
    commented = [i for comment in test_comments(app).values() for i in ANY_ID.findall(comment) if i.startswith("T-")]
    errors = [f"매핑에 기능 ID가 두 번: {i}" for i in duplicates(feature for feature, _ in rows)]
    errors += [f"매핑에 테스트 ID가 두 번: {i}" for i in duplicates(test_id for test_id, _ in tests)]
    errors += [f"매핑에 테스트가 두 번: {label}" for label in duplicates(label for _, label in tests)]
    errors += [f"테스트 주석에 테스트 ID가 두 번: {i}" for i in duplicates(commented)]
    return errors


def mismatch_errors(text, app):
    """매핑과 테스트 파일이 어긋나는 곳. 테스트 칸이 빈 행은 볼 것이 없어 건너뛴다."""
    comments = test_comments(app)
    mapped = {
        label: (feature, test_id)
        for feature, tests in map_rows(text)
        for test_id, label in tests
        if label.startswith(f"{app}.")
    }
    errors = [f"매핑의 테스트가 파일에 없다: {label}" for label in mapped if label not in comments]
    for label, comment in comments.items():
        written = ANY_ID.findall(comment)
        if label not in mapped:
            if written:
                errors.append(f"주석에 ID가 있는데 매핑에 없다: {label} ({', '.join(written)})")
            continue
        if not written and NO_COMMENT_ID_FILES.fullmatch(label.split(".")[2]):
            continue
        expected = list(mapped[label])
        if sorted(written) != sorted(expected):
            errors.append(f"{label}: 주석 ID {written or '없음'} ≠ 매핑 {expected}")
    return errors
