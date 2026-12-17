"""기능 · 테스트 ID 검사의 공통 로직(테스트가 아니다).

`notes/FEATURE_MAP.md`의 표를 읽어 ID 형식 · 중복 · 어긋남을 찾는다.
모든 검사 함수는 파일 내용(문자열)을 인자로 받는다 — 테스트가 가짜 표로 검사 자체를 확인할 수 있게 하려는 것이다.
검사 함수는 어긋난 곳을 설명하는 문장 목록을 돌려주고, 비어 있으면 통과다.
"""

import re
from pathlib import Path

APP_DIR = Path(__file__).resolve().parents[2]
MAP_PATH = APP_DIR / "notes" / "FEATURE_MAP.md"

DOMAINS = "CATALOG|PRICING|PICKUP|COMMON"
TYPES = "FUNC|REG|INT|PERF"
F_ID_RE = re.compile(rf"^F-({DOMAINS})-(\d{{3}})$")
T_ID_RE = re.compile(rf"^T-({DOMAINS})-(\d{{3}})-({TYPES})-(\d{{3}})$")
CONTRACT_RE = re.compile(r"^CONTRACT-(\d+)\s+\S+$")
COMMENT_RE = re.compile(r"^\s*#\s*기능:\s*(.+?)(?:\s*\([A-Za-z]+\d*\))?\s*·\s*(\S+)\s*·\s*(\S+)\s*$")
DEF_RE = re.compile(r"^\s*def (test_\w+)\(")

FIRST_PROBLEM_WITH_COMMENT_IDS = 2  # 문제 1 테스트는 베이스라인에 묶여 주석에 ID가 없다


def read_map():
    return MAP_PATH.read_text(encoding="utf-8")


def app_for_problem(n):
    """문제 1 · 2는 catalog, 문제 3은 reservations 테스트 폴더."""
    return "reservations" if n == 3 else "catalog"


def read_problem_sources(n):
    """문제 N의 테스트 파일 내용 {파일 이름: 내용}. 없는 파일은 빠진다."""
    folder = APP_DIR / app_for_problem(n) / "tests"
    sources = {}
    for kind in ("features", "problem"):
        path = folder / f"test_{n}_{kind}.py"
        if path.exists():
            sources[path.name] = path.read_text(encoding="utf-8")
    return sources


def parse_map(text):
    """표의 기능 행을 읽는다. 행 = {line, f_id, name, code, tests[(T-ID, 이름)], bad_tests[셀], contract, problem}."""
    rows = []
    for number, line in enumerate(text.splitlines(), start=1):
        if not line.startswith("|"):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) != 5 or not cells[0].startswith("F-"):
            continue
        tests, bad = [], []
        for item in filter(None, (t.strip() for t in cells[3].split(" · "))):
            if " → " in item:
                tid, name = (p.strip() for p in item.split(" → ", 1))
                tests.append((tid, name))
            else:
                bad.append(item)
        match = CONTRACT_RE.match(cells[4])
        rows.append({
            "line": number, "f_id": cells[0], "name": cells[1], "code": cells[2],
            "tests": tests, "bad_tests": bad, "contract": cells[4],
            "problem": int(match.group(1)) if match else None,
        })
    return rows


def check_format(rows):
    errors = []
    for row in rows:
        at = f"FEATURE_MAP.md {row['line']}줄"
        if not F_ID_RE.match(row["f_id"]):
            errors.append(f"{at}: 기능 ID 「{row['f_id']}」가 F-{{CATALOG|PRICING|PICKUP|COMMON}}-NNN 꼴이 아니다")
        if row["problem"] is None:
            errors.append(f"{at}: 검증 기준 번호 「{row['contract']}」가 `CONTRACT-N 번호` 꼴이 아니다")
        for cell in row["bad_tests"]:
            errors.append(f"{at}: 테스트 칸 「{cell}」가 `T-… → test_이름` 꼴이 아니다")
        for tid, name in row["tests"]:
            if not T_ID_RE.match(tid):
                errors.append(f"{at}: 테스트 ID 「{tid}」가 T-DOMAIN-NNN-(FUNC|REG|INT|PERF)-NNN 꼴이 아니다")
            if not name.startswith("test_"):
                errors.append(f"{at}: 테스트 이름 「{name}」이 test_로 시작하지 않는다")
    return errors


def check_duplicates(rows):
    errors = []
    seen_f, seen_t = {}, {}
    for row in rows:
        if row["f_id"] in seen_f:
            errors.append(f"기능 ID 「{row['f_id']}」가 {seen_f[row['f_id']]}줄과 {row['line']}줄에 중복")
        seen_f.setdefault(row["f_id"], row["line"])
        for tid, _ in row["tests"]:
            if tid in seen_t:
                errors.append(f"테스트 ID 「{tid}」가 {seen_t[tid]}줄과 {row['line']}줄에 중복")
            seen_t.setdefault(tid, row["line"])
    return errors


def check_consistency(rows):
    """테스트 ID의 도메인 · 앞 NNN이 행의 기능 ID와 같아야 한다."""
    errors = []
    for row in rows:
        f_match = F_ID_RE.match(row["f_id"])
        if not f_match:
            continue
        for tid, _ in row["tests"]:
            t_match = T_ID_RE.match(tid)
            if t_match and (t_match.group(1), t_match.group(2)) != f_match.groups():
                errors.append(
                    f"FEATURE_MAP.md {row['line']}줄: 테스트 ID 「{tid}」의 도메인 · 번호가 기능 ID 「{row['f_id']}」와 다르다"
                )
    return errors


def test_functions(source):
    """테스트 파일 내용에서 [(함수 이름, 바로 위 주석 줄 또는 None, 줄 번호)]."""
    lines = source.splitlines()
    found = []
    for index, line in enumerate(lines):
        match = DEF_RE.match(line)
        if match:
            above = lines[index - 1] if index else ""
            found.append((match.group(1), above if above.strip().startswith("#") else None, index + 1))
    return found


def check_names(rows, sources_by_problem):
    """매핑의 테스트 이름이 그 문제의 테스트 파일에 실제로 있어야 한다. sources_by_problem = {N: {파일: 내용}}."""
    errors = []
    for row in rows:
        n = row["problem"]
        if n is None or not row["tests"]:
            continue
        names = {fn for source in sources_by_problem.get(n, {}).values() for fn, _, _ in test_functions(source)}
        for tid, name in row["tests"]:
            if name not in names:
                errors.append(f"FEATURE_MAP.md {row['line']}줄: {tid}의 테스트 「{name}」이 문제 {n}의 테스트 파일에 없다")
    return errors


def check_comments(rows, sources_by_problem, first_problem=FIRST_PROBLEM_WITH_COMMENT_IDS):
    """문제 first_problem 이상의 테스트: 함수 바로 위 주석의 ID · 이름 · 기능 이름이 매핑과 같아야 한다."""
    errors = []
    by_tid, by_name = {}, {}
    for row in rows:
        for tid, name in row["tests"]:
            by_tid[tid] = (row, name)
            by_name.setdefault((row["problem"], name), (row, tid))
    for n, sources in sorted(sources_by_problem.items()):
        if n < first_problem:
            continue
        for filename, source in sources.items():
            for fn, comment, line in test_functions(source):
                at = f"{filename} {line}줄 {fn}"
                match = COMMENT_RE.match(comment) if comment else None
                if not match:
                    errors.append(f"{at}: 바로 위 주석에 `# 기능: … · F-ID · T-ID`가 없다")
                    continue
                feature, f_id, t_id = match.groups()
                if t_id not in by_tid:
                    errors.append(f"{at}: 주석의 테스트 ID 「{t_id}」가 매핑에 없다")
                    continue
                row, mapped_name = by_tid[t_id]
                if mapped_name != fn:
                    errors.append(f"{at}: 주석의 {t_id}는 매핑에서 「{mapped_name}」인데 함수 이름이 다르다")
                if f_id != row["f_id"]:
                    errors.append(f"{at}: 주석의 기능 ID 「{f_id}」가 매핑의 「{row['f_id']}」와 다르다")
                if feature != row["name"]:
                    errors.append(f"{at}: 주석의 기능 이름 「{feature}」가 매핑의 「{row['name']}」와 다르다")
    return errors


def rows_for_problems(rows, problems):
    return [r for r in rows if r["problem"] in problems]


def sources_for(problems):
    return {n: read_problem_sources(n) for n in problems}


def report(errors):
    """실패 메시지: 어긋난 곳을 한꺼번에."""
    return f"어긋난 곳 {len(errors)}개\n" + "\n".join(f"- {e}" for e in errors)
