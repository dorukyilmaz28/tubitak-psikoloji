"""Sunum/deneme için örnek veriyle demo hesapları oluşturur.

    python tools/seed_demo.py                 # data/denge.db
    python tools/seed_demo.py --db data/demo.db

Oluşturulan hesaplar (şifre: demo1234):
    Veli:     veli@demo.test
    Öğrenci:  ogrenci@demo.test
Öğrenci için son 29 günün check-in'leri rastgele ama gerçekçi biçimde doldurulur (bugün boş bırakılır).
Gerçek pilot veritabanında ÇALIŞTIRMAYIN.
"""

import argparse
import json
import os
import random
import sys
from datetime import date, timedelta

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from server import db, recommendations, scoring  # noqa: E402
from server.app import hash_password, new_participant_code, now_iso, today  # noqa: E402

PASSWORD = "demo1234"


def make_user(conn, role, name, email):
    row = conn.execute("SELECT id FROM users WHERE email = ?", (email,)).fetchone()
    if row:
        return row["id"], False
    pw_hash, pw_salt = hash_password(PASSWORD)
    row = conn.execute(
        "INSERT INTO users (role, name, email, pw_hash, pw_salt, participant_code, created_at) "
        "VALUES (?,?,?,?,?,?,?) RETURNING id",
        (role, name, email, pw_hash, pw_salt, new_participant_code(conn), now_iso()),
    ).fetchone()
    return row["id"], True


def answers_for(rng, stress):
    """stress 0..1 civarında tutarlı cevaplar üretir."""
    def pick(options, s):
        idx = min(len(options) - 1, max(0, round(s * (len(options) - 1) + rng.uniform(-0.6, 0.6))))
        return options[idx]["value"]

    out = {}
    for q in scoring.QUESTIONS:
        opts = sorted([o for o in q["options"]], key=lambda o: (o["stress"] if o["stress"] is not None else 0))
        if q["id"] == "family_yesterday":
            out[q["id"]] = rng.choice(["destekleyici", "normal", "normal", "baskili"])
        elif q["id"] == "hope":
            out[q["id"]] = pick(opts, stress * 0.6)
        else:
            out[q["id"]] = pick(opts, stress)
    return out


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--db", default=os.path.join("data", "denge.db"))
    args = parser.parse_args()
    db.init(args.db)
    rng = random.Random(2204)

    with db.connection() as conn:
        parent_id, _ = make_user(conn, "veli", "Ayşe", "veli@demo.test")
        student_id, _ = make_user(conn, "ogrenci", "Deniz", "ogrenci@demo.test")
        pair = conn.execute("SELECT * FROM pairs WHERE parent_id = ?", (parent_id,)).fetchone()
        if not pair:
            conn.execute("INSERT INTO pairs (parent_id, student_id, created_at, paired_at) VALUES (?,?,?,?)",
                         (parent_id, student_id, now_iso(), now_iso()))
        elif not pair["student_id"]:
            conn.execute("UPDATE pairs SET student_id = ?, code = NULL, paired_at = ? WHERE id = ?",
                         (student_id, now_iso(), pair["id"]))

        end = date.fromisoformat(today())
        history = []
        for back in range(29, 0, -1):
            d = end - timedelta(days=back)
            if rng.random() < 0.12:  # bazı günler boş
                continue
            # Hafta içi ve sınav haftalarında baskı daha yüksek
            base = 0.35 + (0.15 if d.weekday() < 5 else -0.15) + (0.25 if 10 <= back <= 13 else 0)
            ans = answers_for(rng, max(0.0, min(1.0, base + rng.uniform(-0.15, 0.15))))
            clean = scoring.validate_answers(ans)
            res = scoring.score_answers(clean, history)
            history.append(res["score"])
            created = f"{d.isoformat()}T15:{rng.randint(10, 59)}:00+00:00"
            conn.execute(
                "INSERT INTO checkins (student_id, day, answers_json, values_json, score, level, areas_json, "
                "comparison, risk, created_at) VALUES (?,?,?,?,?,?,?,?,?,?) "
                "ON CONFLICT (student_id, day) DO UPDATE SET answers_json = excluded.answers_json, "
                "values_json = excluded.values_json, score = excluded.score, level = excluded.level, "
                "areas_json = excluded.areas_json, comparison = excluded.comparison, risk = excluded.risk, "
                "created_at = excluded.created_at",
                (student_id, d.isoformat(), json.dumps(clean, ensure_ascii=False), json.dumps(res["values"]),
                 res["score"], res["level"], json.dumps(res["areas"]), res["comparison"]["status"],
                 int(res["risk"]), created),
            )
            cid = conn.execute("SELECT id FROM checkins WHERE student_id=? AND day=?",
                               (student_id, d.isoformat())).fetchone()["id"]
            rec = recommendations.build_recommendation(res["level"], res["areas"], res["risk"], f"{student_id}:{d}")
            conn.execute("INSERT INTO recommendations (checkin_id, rec_json, source, updated_at) VALUES (?,?,?,?) "
                         "ON CONFLICT (checkin_id) DO UPDATE SET rec_json = excluded.rec_json, "
                         "source = excluded.source, updated_at = excluded.updated_at",
                         (cid, json.dumps(rec, ensure_ascii=False), rec["kaynak"], now_iso()))
            if rng.random() < 0.7:
                conn.execute("INSERT INTO feedback (parent_id, day, value, created_at) VALUES (?,?,?,?) "
                             "ON CONFLICT (parent_id, day) DO UPDATE SET value = excluded.value",
                             (parent_id, d.isoformat(), rng.choice(["evet", "evet", "kismen", "hayir"]), now_iso()))

    print("Demo hesaplar hazır (şifre: demo1234)")
    print("  Veli:    veli@demo.test")
    print("  Öğrenci: ogrenci@demo.test")
    print(f"  {len(history)} günlük örnek check-in eklendi -> {'PostgreSQL' if db.is_postgres() else args.db}")


if __name__ == "__main__":
    main()
