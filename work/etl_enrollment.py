# /// script
# requires-python = ">=3.10"
# dependencies = ["xlrd", "pandas"]
# ///
"""把 114-1 在學人數統計表（.xls）轉成整齊的 CSV。

輸出 work/enrollment_114-1.csv（UTF-8 with BOM），欄位：
college, dept_raw, program_raw, gender, count
"""
import re
from pathlib import Path

import pandas as pd
import xlrd

ROOT = Path(__file__).resolve().parent.parent
SRC = next((ROOT / "東華大學統計資料" / "在學人數統計表").glob("114-1*.xls"))
OUT = ROOT / "work" / "enrollment_114-1.csv"

# 「X 合計N」區段標題 → 學制
SECTION = {"博士班": "博士班", "碩士班": "碩士班", "碩專班": "碩士在職專班", "學士班": "學士班"}
COL_COLLEGE, COL_DEPT, COL_GROUP = 1, 2, 3
COL_F, COL_M = 5, 6  # 「總計」底下的 女、男


def text(v) -> str:
    return str(v).strip()


def main():
    wb = xlrd.open_workbook(SRC, formatting_info=True)
    sh = wb.sheet_by_index(0)  # 只讀第一個工作表

    # 合併儲存格：只有第一格有值，把它填到整個合併範圍
    grid = [[sh.cell_value(r, c) for c in range(sh.ncols)] for r in range(sh.nrows)]
    for r0, r1, c0, c1 in sh.merged_cells:
        v = grid[r0][c0]
        for r in range(r0, r1):
            for c in range(c0, c1):
                grid[r][c] = v

    # 報表有一處合併範圍沒蓋到第一列：114-1 物理學系博士班的名稱寫在 3 列的中間，
    # 合併只涵蓋下面 2 列，最上面「應用物理博士班一般組」那列系所是空的。
    # 系所空白、但同列有分組與人數時，取下方最近的系所名稱（同一學院內）。
    for r in range(len(grid) - 1, -1, -1):
        row = grid[r]
        if not text(row[COL_DEPT]) and text(row[COL_GROUP]) and r + 1 < len(grid) \
                and text(grid[r + 1][COL_COLLEGE]) == text(row[COL_COLLEGE]):
            row[COL_DEPT] = grid[r + 1][COL_DEPT]

    rows, program = [], None
    for r, row in enumerate(grid):
        head = text(row[0])
        if head.startswith("備註"):
            break  # 最下方的備註
        m = re.match(r"(博士班|碩士班|碩專班|學士班)\s*合計", head)
        if m:
            program = SECTION[m.group(1)]
            continue  # 合計列不收
        if program is None or head.startswith("總計"):
            continue  # 表頭與總計列
        dept, group = text(row[COL_DEPT]), text(row[COL_GROUP])
        if not dept and not group:
            continue
        college = text(row[COL_COLLEGE])
        if not college or not dept:
            raise ValueError(f"第 {r + 1} 列缺少學院或系所：{row[:4]}")
        college = re.sub(r"\s*[（(].*?[)）]", "", college).strip()
        for gender, col in (("女", COL_F), ("男", COL_M)):
            v = row[col]
            rows.append(dict(college=college, dept_raw=dept, program_raw=program,
                             gender=gender, count=int(v) if v != "" else 0))

    df = (pd.DataFrame(rows)
          .groupby(["college", "dept_raw", "program_raw", "gender"], sort=False, as_index=False)["count"]
          .sum())  # 同一系所、同一學制下的多個分組加總
    OUT.parent.mkdir(exist_ok=True)
    df.to_csv(OUT, index=False, encoding="utf-8-sig")
    print(f"寫入 {OUT.relative_to(ROOT)}：{len(df)} 列，總人數 {df['count'].sum()}")


if __name__ == "__main__":
    main()
