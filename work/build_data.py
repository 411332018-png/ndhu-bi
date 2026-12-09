# /// script
# requires-python = ">=3.10"
# dependencies = ["pandas"]
# ///
"""把 data/ 的三個 CSV 整理成網頁可直接載入的 docs/data.js。

docs/data.js 會定義全域變數 window.BI_DATA，雙擊 index.html 用 <script src="data.js"> 就能讀到，
不需要伺服器。為了讓檔案小一點：
- 只保留網頁用得到的欄位，並先加總（不分身份類別、原始系所名稱與原始學制）
- 文字欄位改成「代碼表 + 索引」：每列只存數字，對照 dims 裡的清單還原成文字

結構：
  dims.semester / college / dept / degree / gender / reason   代碼表（文字清單）
  enrollment.cols = [semester, college, dept, degree, gender, count]
  leave.cols      = [semester, college, dept, degree, gender, reason, new_leave, on_leave_end]
  depts: [{dept, college, aliases: [...]}]                    系所對照（含舊名）
"""
import json
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
DATA, OUT = ROOT / "data", ROOT / "docs" / "data.js"

DEGREE_ORDER = ["學士", "碩士", "博士"]
GENDER_ORDER = ["女", "男"]


def sem_key(s: str):
    y, t = s.split("-")
    return int(y), int(t)


def main():
    enr = pd.read_csv(DATA / "enrollment.csv", encoding="utf-8-sig")
    lev = pd.read_csv(DATA / "leave.csv", encoding="utf-8-sig")
    mp = pd.read_csv(DATA / "dept_mapping.csv", encoding="utf-8-sig").fillna("")

    dims_keys = ["semester", "college", "dept", "degree", "gender"]
    enr_g = enr.groupby(dims_keys, as_index=False)["count"].sum()
    lev_g = lev.groupby(dims_keys + ["reason"], as_index=False)[["new_leave", "on_leave_end"]].sum()
    lev_g = lev_g[(lev_g.new_leave != 0) | (lev_g.on_leave_end != 0)]

    # 代碼表
    semesters = sorted(set(enr_g.semester) | set(lev_g.semester), key=sem_key)
    colleges = sorted(set(mp.college) | set(enr_g.college) | set(lev_g.college))
    depts = sorted(set(mp.dept) | set(enr_g.dept) | set(lev_g.dept))
    degrees = [d for d in DEGREE_ORDER if d in set(enr_g.degree) | set(lev_g.degree)]
    genders = [g for g in GENDER_ORDER if g in set(enr_g.gender) | set(lev_g.gender)]
    reasons = lev_g.groupby("reason")["new_leave"].sum().sort_values(ascending=False).index.tolist()
    dims = dict(semester=semesters, college=colleges, dept=depts, degree=degrees, gender=genders, reason=reasons)
    idx = {k: {v: i for i, v in enumerate(vs)} for k, vs in dims.items()}

    def encode(df, keys, values):
        return [[idx[k][r[k]] for k in keys] + [int(r[v]) for v in values] for r in df.to_dict("records")]

    out = {
        "generated_from": ["data/enrollment.csv", "data/leave.csv", "data/dept_mapping.csv"],
        "dims": dims,
        "enrollment": {"cols": dims_keys + ["count"], "rows": encode(enr_g, dims_keys, ["count"])},
        "leave": {"cols": dims_keys + ["reason", "new_leave", "on_leave_end"],
                  "rows": encode(lev_g, dims_keys + ["reason"], ["new_leave", "on_leave_end"])},
        "depts": [{"dept": r.dept, "college": r.college,
                   "aliases": [a.strip() for a in r.aliases.split(";") if a.strip()]}
                  for r in mp.sort_values(["college", "dept"]).itertuples()],
    }

    OUT.parent.mkdir(exist_ok=True)
    body = json.dumps(out, ensure_ascii=False, separators=(",", ":"))
    OUT.write_text("// 由 work/build_data.py 產生，請勿手動修改\nwindow.BI_DATA=" + body + ";\n", encoding="utf-8")

    # 核對
    i114 = idx["semester"]["114-1"]
    total_114 = sum(r[-1] for r in out["enrollment"]["rows"] if r[0] == i114)
    assert total_114 == 10035, f"114-1 在學人數合計 {total_114}，應為 10035"
    assert enr["count"].sum() == sum(r[-1] for r in out["enrollment"]["rows"])
    assert lev.new_leave.sum() == lev_g.new_leave.sum() and lev.on_leave_end.sum() == lev_g.on_leave_end.sum()
    print(f"寫入 {OUT.relative_to(ROOT)}（{OUT.stat().st_size / 1024:.1f} KB）")
    print(f"  學期 {len(semesters)}、學院 {len(colleges)}、系所 {len(depts)}、休學原因 {len(reasons)}")
    print(f"  在學 {len(out['enrollment']['rows'])} 列、休學 {len(out['leave']['rows'])} 列、系所對照 {len(out['depts'])} 筆")
    print(f"  ✅ 114-1 在學人數合計 {total_114}")


if __name__ == "__main__":
    main()
