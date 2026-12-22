#!/usr/bin/env python3
"""Export JLPT N1 CSV databases -> compact per-book JSON for the web app."""
import csv, json, re
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SRC = ROOT.parent / "your_files"
BOOKS = [
    ("yosou", "予想問題集 N1", "JLPT_N1_Yosou_Mondaishuu_Master_Data.csv"),
    ("20nichi", "20日で合格 N1 文字・語彙・文法", "JLPT_N1_20Nichi_de_Goukaku_Master_Data.csv"),
    ("shinkanzen", "新完全マスター N1 文法", "JLPT_N1_ShinKanzenMaster_Grammar_Master_Data.csv"),
    ("129", "129 N1 文法練習篇", "JLPT_N1_129_ShinNihongo_Grammar_Practice_Master_Data.csv"),
    ("powerdrill", "日本語パワードリル N1 文法", "JLPT_N1_NihongoPowerDrill_Grammar_Master_Data.csv"),
    ("tettei", "徹底トレーニング N1 文字・語彙", "JLPT_N1_TetteiTraining_Vocab_Master_Data.csv"),
]

def clean(v):
    return (v or "").strip()

def parse_answer(raw):
    m = re.match(r"\s*([1-4])\b", raw or "")
    return int(m.group(1)) if m else None

def main():
    (ROOT / "data").mkdir(exist_ok=True)
    manifest = []
    for slug, title, fname in BOOKS:
        rows = list(csv.DictReader(open(SRC / fname, encoding="utf-8-sig")))
        quiz, cards = [], []
        for i, r in enumerate(rows):
            rid = clean(r.get("ID")) or f"{slug}-{i+1}"
            base = {"id": f"{slug}:{rid}", "book": slug,
                    "lesson": clean(r.get("Lesson")), "type": clean(r.get("Practice_Type"))}
            cat = clean(r.get("Category"))
            choices = [clean(r.get(f"Choice_{c}")) for c in "ABCD"]
            ans = parse_answer(r.get("Answer"))
            if cat == "Practice" and ans and choices[ans-1] and sum(bool(c) for c in choices) >= 2:
                item = {**base, "question": clean(r.get("Japanese_or_Question")),
                        "choices": choices, "answer": ans,
                        "answerText": clean(r.get("Answer_Text")) or choices[ans-1]}
                ctx = clean(r.get("Example_or_Context"))
                if ctx and ctx != item["question"]:
                    item["context"] = ctx
                expl = clean(r.get("Explanation_JP")) or clean(r.get("Notes"))
                if expl:
                    item["explanation"] = expl
                if clean(r.get("Reading")):
                    item["reading"] = clean(r.get("Reading"))
                quiz.append(item)
            elif cat in ("Vocabulary", "Grammar", "Theory"):
                card = {**base, "type": cat, "question": clean(r.get("Japanese_or_Question"))}
                for src, dst in [("Reading","reading"),("Meaning_VI","meaning"),
                                 ("Example_or_Context","context"),("Importance","importance"),
                                 ("Part_of_Speech","pos"),("Explanation_JP","explanation"),
                                 ("Notes","explanation")]:
                    v = clean(r.get(src))
                    if v and dst not in card:
                        card[dst] = v
                if card["question"]:
                    cards.append(card)
        out = {"slug": slug, "title": title, "quiz": quiz, "cards": cards}
        p = ROOT / "data" / f"{slug}.json"
        p.write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
        manifest.append({"slug": slug, "title": title, "quiz": len(quiz), "cards": len(cards)})
        print(f"{slug:12s} quiz={len(quiz):5d} cards={len(cards):5d} size={p.stat().st_size/1024:.0f}KB")
    (ROOT / "data" / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8")
    print("total quiz", sum(m["quiz"] for m in manifest), "cards", sum(m["cards"] for m in manifest))

if __name__ == "__main__":
    main()
