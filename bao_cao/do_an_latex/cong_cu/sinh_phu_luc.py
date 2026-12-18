"""Sinh các bảng LaTeX lấy trực tiếp từ mã nguồn, để quyển đồ án luôn khớp với hệ thống.

Chạy từ thư mục backend:
    set DANH_GIA_JSON=../bao_cao/ket_qua_danh_gia_v9.json      (kết quả `evaluate_matching --out ...`, để điền điểm)
    .venv/Scripts/python manage.py shell -c "__file__='../bao_cao/do_an_latex/cong_cu/sinh_phu_luc.py'; exec(open(__file__, encoding='utf-8').read())"

Kết quả ghi vào bao_cao/do_an_latex/sinh_tu_dong/.
"""
import json
import os
from pathlib import Path

from matching.rules import HISTORIC_PROVINCES, KIND_LABELS, RULES

OUT = Path(__file__).resolve().parent.parent / "sinh_tu_dong"
OUT.mkdir(parents=True, exist_ok=True)

BS = "\\"
NL = "\n"
ROW_END = " " + BS + BS          # kết thúc một hàng bảng: " \\"

_MAP = {
    BS: BS + "textbackslash{}", "&": BS + "&", "%": BS + "%", "$": BS + "$", "#": BS + "#", "_": BS + "_",
    "{": BS + "{", "}": BS + "}", "~": BS + "textasciitilde{}", "^": BS + "textasciicircum{}",
    "→": "$" + BS + "rightarrow$", "←": "$" + BS + "leftarrow$", "↔": "$" + BS + "leftrightarrow$",
    "≤": "$" + BS + "le$", "≥": "$" + BS + "ge$", "×": "$" + BS + "times$", "≈": "$" + BS + "approx$",
    "≠": "$" + BS + "neq$", "∈": "$" + BS + "in$", "✓": BS + "checkmark{}", "−": "--",
    "…": BS + "ldots{}", "“": "``", "”": "''", "‘": "`", "’": "'",
}


def tex(s) -> str:
    return "".join(_MAP.get(ch, ch) for ch in str(s if s is not None else ""))


def write(name, text):
    (OUT / name).write_text(text, encoding="utf-8", newline=NL)
    print("đã ghi", OUT / name)


def order(k):
    return (0 if k[0] == "M" else 1, int(k[1:]))


def longtable(spec, caption, label, header, rows, small=False):
    head = header + ROW_END + " " + BS + "midrule"
    parts = [
        BS + "begin{longtable}{" + spec + "}",
        BS + "caption{" + caption + "}" + BS + "label{" + label + "}" + BS + BS,
        BS + "toprule " + head + " " + BS + "endfirsthead",
        BS + "toprule " + head + " " + BS + "endhead",
        BS + "bottomrule " + BS + "endfoot",
        *rows,
        BS + "end{longtable}",
    ]
    body = NL.join(parts) + NL
    return ("{" + BS + "small" + NL + body + "}" + NL) if small else body


def b(s):
    return BS + "textbf{" + s + "}"


# ---------------------------------------------------------------- bảng tóm tắt luật
def summary_table(prefix, caption, label):
    rows = [f"{k} & {tex(RULES[k]['title'])} & {tex(KIND_LABELS[RULES[k]['kind']])}" + ROW_END
            for k in sorted((k for k in RULES if k.startswith(prefix)), key=order)]
    return longtable("@{}p{1.2cm}p{9cm}p{3.9cm}@{}", caption, label,
                     f"{b('Mã')} & {b('Nội dung luật')} & {b('Loại căn cứ')}", rows, small=True)


LAST = {p: max((k for k in RULES if k.startswith(p)), key=order) for p in "DM"}
write("bang_luat_D.tex", summary_table("D", f"Các quy tắc kiểm duyệt D01--{LAST['D']}", "tab:luat-d"))
write("bang_luat_M.tex", summary_table("M", f"Các luật so khớp M01--{LAST['M']}", "tab:luat-m"))

# ---------------------------------------------------------------- phụ lục A: đủ từng luật
parts = []
for k in sorted(RULES, key=order):
    r = RULES[k]
    basis = "; ".join(tex(x) for x in r.get("basis", []))
    args = [k, tex(r["title"]), tex(r["effect"]), tex(r["reason"]), basis, tex(KIND_LABELS[r["kind"]]), tex(r["where"])]
    parts.append(BS + "luat" + "".join("{" + a + "}" for a in args))
write("phu_luc_luat.tex", (NL + NL).join(parts) + NL)

# ---------------------------------------------------------------- phụ lục E: tỉnh hợp nhất sau 1975
rows = [f"{tex(v[0])} & {tex(v[1])} & {tex(v[2])}" + ROW_END for v in HISTORIC_PROVINCES.values()]
write("bang_tinh_hop_nhat.tex",
      longtable("@{}p{4cm}p{2.6cm}p{7.5cm}@{}", "Các tỉnh hợp nhất sau năm 1975 được hệ thống nhận diện",
                "tab:tinh-hop-nhat", f"{b('Tên tỉnh hợp nhất')} & {b('Thời gian')} & {b('Gồm các tỉnh')}", rows))

# ---------------------------------------------------------------- phụ lục C: bộ cặp có nhãn
gold = json.load(open("matching/eval/gold_pairs.json", encoding="utf-8"))["pairs"]
scores = {}
path = os.environ.get("DANH_GIA_JSON")
if path and Path(path).exists():
    for d in json.load(open(path, encoding="utf-8"))["gold"]["details"]:
        scores[d.get("case")] = d.get("score")


def side(x):
    bits = [x.get("name", "")]
    yrs = "–".join(str(x[k]) if x.get(k) else "?" for k in ("birth_year", "death_year"))
    if yrs != "?–?":
        bits.append(yrs)
    for k in ("hometown", "unit", "cemetery", "father_name"):
        if x.get(k):
            bits.append(x[k])
    return tex("; ".join(bits))


rows = []
for i, p in enumerate(gold, 1):
    sc = scores.get(p["case"])
    score_txt = "" if sc is None else f"{sc:.1f}".replace(".", ",")
    rows.append(f"{i} & {tex(p['case'])} & {'Cùng' if p['same'] else 'Khác'} & {side(p['a'])} & {side(p['b'])} & "
                f"{score_txt}" + ROW_END)
write("phu_luc_cap_nhan.tex",
      longtable("@{}p{0.5cm}p{3cm}p{1.1cm}p{3.6cm}p{3.6cm}p{1cm}@{}", "Bộ 34 cặp có nhãn và điểm theo công thức score-v9",
                "tab:cap-nhan", f"{BS}# & {b('Tình huống')} & {b('Nhãn')} & {b('Bên A')} & {b('Bên B')} & {b('Điểm')}",
                rows, small=True))
