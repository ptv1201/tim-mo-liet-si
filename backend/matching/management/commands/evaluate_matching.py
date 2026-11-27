"""Đánh giá chất lượng so khớp bằng dữ liệu test có nhãn.

    python manage.py evaluate_matching                    # 1) bộ cặp có nhãn (matching/eval/gold_pairs.json)
    python manage.py evaluate_matching --sample 300       # + 2) thử trên dữ liệu thật: tạo "bài đăng" giả từ bản ghi
    python manage.py evaluate_matching --decisions        # + 3) đối chiếu với quyết định của người kiểm duyệt
    python manage.py evaluate_matching --sample 300 --out ../bao_cao/ket_qua_danh_gia.json

1) Bộ cặp có nhãn: mỗi cặp ghi rõ là cùng người (same=true) hay khác người. Tính độ chính xác (precision),
   độ phủ (recall), F1 ở ngưỡng hàng chờ 60, và quét các ngưỡng 30–90 để thấy vì sao chọn 60.
2) Dữ liệu thật: lấy ngẫu nhiên N bản ghi trong kho 600.000 mộ, "làm nhiễu" như cách thân nhân hay ghi
   (bỏ tên đệm, lệch năm sinh 1 năm, bỏ dấu, ghi tỉnh theo tên cũ, chỉ nhớ vài trường), rồi chạy đúng
   quy trình tìm ứng viên + chấm điểm của hệ thống. Đo: tỷ lệ tìm lại đúng mộ gốc ở ngưỡng 60 (recall),
   tỷ lệ mộ gốc đứng đầu danh sách (top-1), số ứng viên phải chấm, số cặp sai lọt ngưỡng, thời gian.
   Hạt giống ngẫu nhiên cố định (--seed) nên chạy lại cho cùng kết quả.
3) Quyết định của người duyệt: cặp đã duyệt/đã gửi = đúng, cặp bị từ chối = sai.
"""
import json
import random
import time
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand

from matching import pipeline
from matching.models import MatchItem, MatchPair
from matching.normalize import (
    is_nameless, norm, norm_name, old_province_keys, province_keys, strip_accents, unit_codes,
)
from matching.scoring import Profile, score


def middle_differs(a: list[str], b: list[str]) -> bool:
    """Có cặp tên cùng họ + cùng tên chính, cả hai có tên đệm, mà tên đệm khác nhau."""
    for x in a:
        for y in b:
            xs, ys = x.split(), y.split()
            if len(xs) >= 3 and len(ys) >= 3 and xs[0] == ys[0] and xs[-1] == ys[-1]:
                mx, my = set(xs[1:-1]), set(ys[1:-1])
                if not (mx <= my or my <= mx):
                    return True
    return False

GOLD = Path(__file__).resolve().parents[2] / "eval" / "gold_pairs.json"
THRESHOLDS = list(range(30, 95, 5))


def profile_from_dict(d: dict) -> Profile:
    """Dựng hồ sơ so khớp từ dữ liệu thô, đi qua đúng các hàm chuẩn hóa mà hệ thống dùng."""
    hometown = d.get("hometown", "")
    commune, district, _ = pipeline.parse_hometown(hometown)
    name = "" if is_nameless(d.get("name", "")) else norm_name(d.get("name", ""))
    return Profile(
        names=[name] if name else [], birth_year=d.get("birth_year"), death_year=d.get("death_year"),
        provinces=province_keys(hometown), old_provinces=old_province_keys(hometown),
        district=district, commune=commune, units=unit_codes(d.get("unit", "")),
        parents=[norm_name(p) for p in (d.get("father"), d.get("mother")) if p], cemetery=norm(d.get("cemetery", "")),
    )


def metrics(rows: list[tuple[bool, float]], threshold: float) -> dict:
    tp = sum(1 for same, s in rows if same and s >= threshold)
    fp = sum(1 for same, s in rows if not same and s >= threshold)
    fn = sum(1 for same, s in rows if same and s < threshold)
    tn = sum(1 for same, s in rows if not same and s < threshold)
    p = tp / (tp + fp) if tp + fp else 1.0
    r = tp / (tp + fn) if tp + fn else 1.0
    f1 = 2 * p * r / (p + r) if p + r else 0.0
    return {"threshold": threshold, "tp": tp, "fp": fp, "fn": fn, "tn": tn,
            "precision": round(p, 3), "recall": round(r, 3), "f1": round(f1, 3)}


class Command(BaseCommand):
    help = "Đánh giá chất lượng so khớp (bộ cặp có nhãn, dữ liệu thật làm nhiễu, quyết định người duyệt)"

    def add_arguments(self, parser):
        parser.add_argument("--sample", type=int, default=0, help="Số bản ghi thật dùng để thử (0 = bỏ qua)")
        parser.add_argument("--seed", type=int, default=42)
        parser.add_argument("--decisions", action="store_true")
        parser.add_argument("--out", help="Ghi kết quả ra file JSON")

    def handle(self, *args, sample, seed, decisions, out, **opts):
        thr = settings.MATCHING["PENDING_THRESHOLD"]
        report = {"threshold": thr, "gold": self.gold(thr)}
        if sample:
            report["real_data"] = self.real_data(sample, seed, thr)
        if decisions:
            report["decisions"] = self.decisions()
        if out:
            Path(out).parent.mkdir(parents=True, exist_ok=True)
            Path(out).write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
            self.stdout.write(self.style.SUCCESS(f"Đã ghi {out}"))

    # ------------------------------------------------------------------ 1) bộ cặp có nhãn
    def gold(self, thr: float) -> dict:
        data = json.loads(GOLD.read_text(encoding="utf-8"))
        rows, details = [], []
        for p in data["pairs"]:
            s, bd = score(profile_from_dict(p["a"]), profile_from_dict(p["b"]))
            ok = (s >= thr) == p["same"]
            rows.append((p["same"], s))
            details.append({"case": p["case"], "same": p["same"], "score": s, "correct": ok,
                            "rules": bd.get("rules", [])})
        m = metrics(rows, thr)
        sweep = [metrics(rows, t) for t in THRESHOLDS]
        self.stdout.write(self.style.MIGRATE_HEADING(f"\n1) Bộ cặp có nhãn: {len(rows)} cặp "
                                                     f"({sum(s for s, _ in rows)} cùng người, "
                                                     f"{sum(not s for s, _ in rows)} khác người)"))
        for d in details:
            mark = "✓" if d["correct"] else "✗"
            self.stdout.write(f"  {mark} {d['score']:5.1f}  {'CÙNG' if d['same'] else 'KHÁC'}  {d['case']}")
        self.stdout.write(f"  Ngưỡng {thr:.0f}: precision {m['precision']}, recall {m['recall']}, F1 {m['f1']} "
                          f"(TP {m['tp']}, FP {m['fp']}, FN {m['fn']}, TN {m['tn']})")
        self.stdout.write("  Quét ngưỡng: " + "  ".join(f"{x['threshold']}→F1 {x['f1']}" for x in sweep))
        return {"summary": m, "sweep": sweep, "details": details}

    # ------------------------------------------------------------------ 2) dữ liệu thật làm nhiễu
    def real_data(self, n: int, seed: int, thr: float) -> dict:
        rng = random.Random(seed)
        pool = list(MatchItem.objects.filter(kind=MatchItem.Kind.RECORD, active=True, death_year__isnull=False)
                    .exclude(province_keys="").exclude(norm_name="")
                    .values_list("pk", flat=True).order_by("pk")[:200000])
        ids = rng.sample(pool, min(n, len(pool)))
        found = top1 = fp_total = cand_total = middle_fp = 0
        by_noise: dict[str, list[int]] = {}
        misses = []
        t0 = time.time()
        for pk in ids:
            orig = MatchItem.objects.select_related("record").get(pk=pk)
            rec = orig.record
            q, noise = self.perturb(rec, rng)
            prof = profile_from_dict(q)
            if not prof.names:
                continue
            fake = MatchItem(kind=MatchItem.Kind.SEEKING)
            cands = list(pipeline.find_candidates(fake, prof))
            cand_total += len(cands)
            scored = sorted(((score(prof, Profile.from_item(c))[0], c.pk) for c in cands), reverse=True)
            orig_score = next((s for s, cpk in scored if cpk == pk), None)
            hit = orig_score is not None and orig_score >= thr
            found += hit
            top1 += bool(scored) and scored[0][1] == pk and hit
            fp_total += sum(1 for s, cpk in scored if cpk != pk and s >= thr)
            # Cặp sai lọt ngưỡng mà cùng họ, cùng tên chính nhưng KHÁC tên đệm (lỗi người dùng phản ánh)
            by_pk = {c.pk: c for c in cands}
            for s_, cpk in scored:
                if cpk != pk and s_ >= thr and middle_differs(prof.names, by_pk[cpk].all_names):
                    middle_fp += 1
            for tag in noise:
                by_noise.setdefault(tag, []).append(int(hit))
            if not hit and len(misses) < 15:
                misses.append({"record": rec.full_name, "query": q, "noise": noise, "score": orig_score,
                               "in_candidates": orig_score is not None})
        total = len(ids)
        elapsed = time.time() - t0
        res = {
            "queries": total, "seed": seed, "recall": round(found / total, 3) if total else 0,
            "top1": round(top1 / total, 3) if total else 0,
            "false_pairs_over_threshold_per_query": round(fp_total / total, 2) if total else 0,
            "false_pairs_middle_name_differs": middle_fp,
            "avg_candidates": round(cand_total / total, 1) if total else 0,
            "seconds_per_query": round(elapsed / total, 3) if total else 0,
            "recall_by_noise": {k: {"n": len(v), "recall": round(sum(v) / len(v), 3)} for k, v in sorted(by_noise.items())},
            "misses_sample": misses,
        }
        self.stdout.write(self.style.MIGRATE_HEADING(f"\n2) Dữ liệu thật: {total} bài giả lập từ bản ghi ngẫu nhiên "
                                                     f"(seed {seed})"))
        self.stdout.write(f"  Tìm lại đúng mộ gốc (≥{thr:.0f} điểm): {res['recall']:.1%}; đứng đầu danh sách: "
                          f"{res['top1']:.1%}")
        self.stdout.write(f"  Cặp sai lọt ngưỡng do khác tên đệm: {middle_fp} (tổng {fp_total} cặp sai)")
        self.stdout.write(f"  Cặp sai lọt ngưỡng: {res['false_pairs_over_threshold_per_query']}/bài; "
                          f"ứng viên phải chấm: {res['avg_candidates']}/bài; {res['seconds_per_query']}s/bài")
        for k, v in res["recall_by_noise"].items():
            self.stdout.write(f"    {k:<28} n={v['n']:<4} recall {v['recall']:.1%}")
        return res

    @staticmethod
    def perturb(rec, rng: random.Random) -> tuple[dict, list[str]]:
        """Biến một bản ghi thành thông tin kiểu thân nhân còn nhớ được."""
        noise = []
        name = rec.full_name
        parts = name.split()
        if len(parts) >= 3 and rng.random() < 0.3:
            name = f"{parts[0]} {parts[-1]}"
            noise.append("bỏ tên đệm")
        if rng.random() < 0.2:
            name = strip_accents(name)
            noise.append("gõ không dấu")
        q = {"name": name, "death_year": rec.death_year}
        if rec.birth_year and rng.random() < 0.7:
            q["birth_year"] = rec.birth_year
            r = rng.random()
            if r < 0.15:
                q["birth_year"] += rng.choice([-1, 1])
                noise.append("năm sinh lệch 1")
            elif r < 0.30:
                # Hồ sơ ghi năm đã khai (khai tăng tuổi để nhập ngũ), thân nhân nhớ năm thật: muộn hơn 1–3 năm
                q["birth_year"] += rng.choice([1, 2, 3])
                noise.append("khai tăng tuổi 1–3 năm")
        if rng.random() < 0.15:
            q["death_year"] = rec.death_year + rng.choice([-1, 1])
            noise.append("năm hy sinh lệch 1")
        if rec.hometown and rng.random() < 0.85:
            # Thân nhân hay chỉ nhớ tỉnh (và huyện)
            pieces = [p.strip() for p in rec.hometown.split(",") if p.strip()]
            q["hometown"] = ", ".join(pieces[-2:]) if rng.random() < 0.5 else pieces[-1]
            noise.append("chỉ nhớ huyện/tỉnh")
        else:
            noise.append("không nhớ quê")
        if rec.unit and rng.random() < 0.4:
            q["unit"] = rec.unit
        if rec.cemetery and rng.random() < 0.3:
            q["cemetery"] = rec.cemetery
        if not noise or noise == ["chỉ nhớ huyện/tỉnh"]:
            noise.append("ít nhiễu")
        return q, noise

    # ------------------------------------------------------------------ 3) quyết định của người duyệt
    def decisions(self) -> dict:
        good = MatchPair.objects.filter(status__in=[MatchPair.Status.APPROVED, MatchPair.Status.NOTIFIED]).count()
        bad = MatchPair.objects.filter(status=MatchPair.Status.REJECTED).count()
        pending = MatchPair.objects.filter(status=MatchPair.Status.PENDING).count()
        res = {"approved": good, "rejected": bad, "pending": pending,
               "queue_precision": round(good / (good + bad), 3) if good + bad else None}
        self.stdout.write(self.style.MIGRATE_HEADING("\n3) Quyết định của người kiểm duyệt"))
        self.stdout.write(f"  Đã duyệt {good}, từ chối {bad}, còn chờ {pending}. "
                          f"Tỷ lệ cặp trong hàng chờ là đúng: {res['queue_precision']}")
        return res
