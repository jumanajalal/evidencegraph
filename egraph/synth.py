"""Synthetic cyber-crime case-report generator with planted ground truth.

Usage:
    python -m egraph.synth --n 200 --seed 42 --out data/synthetic

Writes:
    <out>/reports/CASE-0001.txt ...
    <out>/ground_truth.json   (entity spans, events, links, indirect links, decoys)

Ground-truth links are RULE-DEFINED from the final case attributes:
    shared_phone       : any normalized phone appearing in two different cases
    location_temporal  : same incident location, incidents within 3 days
    indirect           : two cases connected only through a third (distance 2)
Decoys (must NOT be linked): same suspect name but different phones, and same
location but incidents more than 60 days apart.
"""
from __future__ import annotations

import argparse
import json
import random
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from itertools import combinations
from pathlib import Path

FIRST_M = ["Anil", "Rahul", "Arjun", "Sajeev", "Nikhil", "Vishnu", "Faisal", "Rijas",
           "Adil", "Midhun", "Jithin", "Shibu", "Abdul", "Sreejith", "Basil", "Hari"]
FIRST_F = ["Anjali", "Fathima", "Neethu", "Divya", "Aswathy", "Remya", "Sana", "Nimisha",
           "Athira", "Shahana", "Meera", "Lakshmi", "Jasna", "Riya", "Sreelakshmi", "Haritha"]
LAST = ["Nair", "Menon", "Kurian", "Thomas", "Mohammed", "Pillai", "Joseph", "Varghese",
        "Kumar", "Salim", "Hameed", "Krishnan", "Abraham", "Rahman", "Mathew", "Das"]
LOCATIONS = ["Kochi", "Aluva", "Muvattupuzha", "Kothamangalam", "Thrissur", "Kozhikode",
             "Kannur", "Thiruvananthapuram", "Kollam", "Alappuzha", "Palakkad", "Malappuram",
             "Perumbavoor", "Kakkanad", "Edappally", "Nilambur"]

SCAMS = {
    "upi_fraud": ("received a call from a person posing as a bank executive and was asked to approve a UPI collect request",
                  "Rs. {amt} was debited from the complainant's account within minutes"),
    "fake_job": ("was contacted on WhatsApp with an offer of a work-from-home job that required a registration fee",
                 "The complainant paid Rs. {amt} as a refundable deposit and the contact then stopped responding"),
    "sim_swap": ("noticed that the mobile network suddenly dropped and later learned the SIM had been swapped",
                 "Rs. {amt} was transferred out of the linked bank account using one-time passwords"),
    "loan_app": ("installed an instant loan application and later received abusive and threatening messages",
                 "The complainant had already repaid Rs. {amt} but the harassment continued"),
}
NUM_WORDS = {0: "the same day", 1: "one day", 2: "two days", 3: "three days",
             4: "four days", 5: "five days", 6: "six days"}
START, END = datetime(2025, 6, 1), datetime(2026, 9, 30)


# ---------------------------------------------------------------- helpers
def rand_name(rng: random.Random) -> str:
    first = rng.choice(FIRST_M + FIRST_F)
    return f"{first} {rng.choice(LAST)}"


def new_phone(rng: random.Random, used: set) -> str:
    while True:
        n = rng.choice("6789") + "".join(rng.choice("0123456789") for _ in range(9))
        if n not in used:
            used.add(n)
            return "+91" + n


def fmt_phone(rng: random.Random, canon: str) -> str:
    d = canon[3:]
    return rng.choice([canon, f"+91 {d[:5]} {d[5:]}", f"{d[:5]}-{d[5:]}", f"0{d}",
                       f"+91-{d}", f"{d[:5]} {d[5:]}", d])


def misspell(rng: random.Random, name: str) -> str:
    first, last = name.split(" ", 1)
    if len(last) > 3 and rng.random() < 0.5:
        i = rng.randrange(1, len(last) - 1)
        last = last[:i] + last[i + 1] + last[i] + last[i + 2:]
    else:
        last = last.replace("a", "aa", 1) if "a" in last else last + "h"
    return f"{first} {last}"


def fmt_dt(rng: random.Random, dt: datetime, with_time: bool) -> str:
    day = dt.day
    suffix = "th" if 11 <= day % 100 <= 13 else {1: "st", 2: "nd", 3: "rd"}.get(day % 10, "th")
    s = rng.choice([f"{day} {dt:%B %Y}", f"{day:02d}/{dt.month:02d}/{dt.year}",
                    f"{dt:%B} {day}, {dt.year}", f"{day}{suffix} {dt:%B %Y}",
                    f"{day:02d}-{dt.month:02d}-{dt.year}"])
    if with_time:
        h12, ampm = dt.hour % 12 or 12, "AM" if dt.hour < 12 else "PM"
        t = rng.choice([f"{h12}:{dt.minute:02d} {ampm}", f"{dt.hour:02d}:{dt.minute:02d} hrs"])
        s += rng.choice([" at around ", " at ", " at approximately "]) + t
    return s


class Doc:
    """Text builder that records the character span of every annotated entity."""

    def __init__(self):
        self.text = ""
        self.mentions: list[dict] = []

    def add(self, s: str):
        self.text += s
        return self

    def ent(self, s: str, etype: str, normalized: str, **extra) -> int:
        start = len(self.text)
        self.text += s
        self.mentions.append({"type": etype, "text": s, "start": start, "end": start + len(s),
                              "normalized": normalized, **extra})
        return len(self.mentions) - 1


@dataclass
class Case:
    case_id: str
    scam: str
    location: str
    incident: datetime
    comp_name: str
    comp_phone: str
    suspect_name: str
    suspect_phones: list
    amount: int
    gap_days: int
    complaint_status: str
    repeat_scammer: bool = False
    all_phones: list = field(default_factory=list)


# ---------------------------------------------------------------- rendering
def render(case: Case, rng: random.Random):
    d = Doc()
    d.add(f"CYBER CRIME COMPLAINT SUMMARY - {case.case_id}\n\n")
    comp_txt = misspell(rng, case.comp_name) if rng.random() < 0.10 else case.comp_name
    d.add("The complainant, ").ent(comp_txt, "PERSON", case.comp_name, role="complainant")
    d.add(" (contact: ").ent(fmt_phone(rng, case.comp_phone), "PHONE", case.comp_phone, role="complainant_phone")
    d.add("), reported a cyber incident that took place in ")
    d.ent(case.location, "LOCATION", case.location, role="incident_location")
    d.add(". On ")
    inc_idx = d.ent(fmt_dt(rng, case.incident, True), "DATE", case.incident.isoformat(timespec="minutes"),
                    temporal_status="explicit", event="incident")
    intro, loss = SCAMS[case.scam]
    d.add(f", the complainant {intro}. The caller gave the name ")
    sus_txt = misspell(rng, case.suspect_name) if rng.random() < 0.10 else case.suspect_name
    d.ent(sus_txt, "PERSON", case.suspect_name, role="suspect")
    d.add(", speaking from ")
    d.ent(fmt_phone(rng, case.suspect_phones[0]), "PHONE", case.suspect_phones[0], role="suspect_phone")
    d.add(". ")
    if len(case.suspect_phones) > 1:
        d.add("The suspect later contacted the complainant again from ")
        d.ent(fmt_phone(rng, case.suspect_phones[1]), "PHONE", case.suspect_phones[1], role="suspect_phone")
        d.add(". ")
    d.add(loss.format(amt=case.amount) + ". ")

    complaint_dt = case.incident.replace(hour=0, minute=0) + timedelta(days=case.gap_days)
    events = [{"event_id": f"{case.case_id}-E1", "event_type": "incident",
               "true_datetime": case.incident.isoformat(timespec="minutes"),
               "temporal_status": "explicit", "mention_index": inc_idx}]
    if case.complaint_status == "explicit":
        d.add("The complaint was lodged at the cyber cell on ")
        idx = d.ent(fmt_dt(rng, complaint_dt, False), "DATE", complaint_dt.date().isoformat(),
                    temporal_status="explicit", event="complaint")
        d.add(".")
    elif case.complaint_status == "relative":
        d.add("The complaint was lodged at the cyber cell ")
        phrase = NUM_WORDS[case.gap_days]
        idx = d.ent(phrase if case.gap_days == 0 else f"{phrase} after the incident", "DATE",
                    complaint_dt.date().isoformat(), temporal_status="relative", event="complaint",
                    anchor="incident")
        d.add(".")
    else:
        d.add("The complainant later approached the cyber cell with the details.")
        idx = None
    d.add("\n")
    events.append({"event_id": f"{case.case_id}-E2", "event_type": "complaint",
                   "true_datetime": complaint_dt.date().isoformat(),
                   "temporal_status": case.complaint_status, "mention_index": idx})
    return d, events


# ---------------------------------------------------------------- truth rules
def compute_truth(cases: list[Case]):
    direct, adj = [], {c.case_id: set() for c in cases}
    for a, b in combinations(cases, 2):
        shared = sorted(set(a.all_phones) & set(b.all_phones))
        if shared:
            direct.append({"case_a": a.case_id, "case_b": b.case_id, "type": "shared_phone", "evidence": shared})
            adj[a.case_id].add(b.case_id); adj[b.case_id].add(a.case_id)
        if a.location == b.location and abs(a.incident - b.incident) <= timedelta(days=3):
            direct.append({"case_a": a.case_id, "case_b": b.case_id, "type": "location_temporal",
                           "evidence": [a.location, round(abs((a.incident - b.incident).total_seconds()) / 3600, 1)]})
            adj[a.case_id].add(b.case_id); adj[b.case_id].add(a.case_id)
    direct_pairs = {frozenset((l["case_a"], l["case_b"])) for l in direct}
    indirect = []
    for mid, nbrs in adj.items():
        for x, y in combinations(sorted(nbrs), 2):
            if frozenset((x, y)) not in direct_pairs:
                indirect.append({"case_a": x, "case_b": y, "type": "indirect", "via": mid})
    seen, uniq = set(), []
    for l in indirect:
        k = frozenset((l["case_a"], l["case_b"]))
        if k not in seen:
            seen.add(k); uniq.append(l)
    decoys = []
    for a, b in combinations(cases, 2):
        if frozenset((a.case_id, b.case_id)) in direct_pairs:
            continue
        if a.suspect_name.lower() == b.suspect_name.lower():
            decoys.append({"case_a": a.case_id, "case_b": b.case_id, "type": "name_collision",
                           "evidence": a.suspect_name})
        elif a.location == b.location and abs(a.incident - b.incident) > timedelta(days=60):
            decoys.append({"case_a": a.case_id, "case_b": b.case_id, "type": "same_location_far_apart",
                           "evidence": a.location})
    return direct, uniq, decoys


# ---------------------------------------------------------------- generation
def generate(n: int, seed: int, out: Path) -> dict:
    rng = random.Random(seed)
    used: set = set()
    repeat = [{"phones": [new_phone(rng, used) for _ in range(rng.choice([1, 2, 2]))],
               "aliases": [rand_name(rng) for _ in range(rng.choice([1, 2]))]}
              for _ in range(max(4, n // 6))]
    span_min = int((END - START).total_seconds() // 60)
    cases: list[Case] = []
    for i in range(1, n + 1):
        if rng.random() < 0.35:
            s = rng.choice(repeat)
            phones = list(s["phones"]) if len(s["phones"]) > 1 and rng.random() < 0.25 else [rng.choice(s["phones"])]
            sname, is_rep = rng.choice(s["aliases"]), True
        else:
            phones, sname, is_rep = [new_phone(rng, used)], rand_name(rng), False
        comp_phone = new_phone(rng, used)
        cases.append(Case(
            case_id=f"CASE-{i:04d}", scam=rng.choice(list(SCAMS)), location=rng.choice(LOCATIONS),
            incident=START + timedelta(minutes=rng.randrange(span_min)),
            comp_name=rand_name(rng), comp_phone=comp_phone, suspect_name=sname, suspect_phones=phones,
            amount=rng.choice([4500, 8000, 12500, 23000, 47000, 96000]), gap_days=rng.randint(0, 6),
            complaint_status=rng.choices(["explicit", "relative", "unanchored"], [0.5, 0.3, 0.2])[0],
            repeat_scammer=is_rep))
    # plant same-location / close-in-time pairs
    for _ in range(max(2, n // 15)):
        a, b = rng.sample(cases, 2)
        b.location, b.incident = a.location, a.incident + timedelta(hours=rng.randint(0, 72))
    # plant suspect-name collisions between unrelated (non-repeat) suspects
    fresh = [c for c in cases if not c.repeat_scammer]
    for _ in range(max(2, n // 20)):
        if len(fresh) >= 2:
            a, b = rng.sample(fresh, 2)
            b.suspect_name = a.suspect_name
    for c in cases:
        c.all_phones = [c.comp_phone] + c.suspect_phones

    (out / "reports").mkdir(parents=True, exist_ok=True)
    reports = []
    for c in cases:
        doc, events = render(c, rng)
        (out / "reports" / f"{c.case_id}.txt").write_text(doc.text, encoding="utf-8")
        reports.append({"case_id": c.case_id, "file": f"reports/{c.case_id}.txt", "scam_type": c.scam,
                        "incident_location": c.location, "entities": doc.mentions, "events": events})
    direct, indirect, decoys = compute_truth(cases)
    truth = {"config": {"n": n, "seed": seed}, "reports": reports, "links": direct,
             "indirect_links": indirect, "decoys": decoys}
    (out / "ground_truth.json").write_text(json.dumps(truth, indent=2), encoding="utf-8")
    return truth


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=200)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--out", type=Path, default=Path("data/synthetic"))
    a = ap.parse_args()
    t = generate(a.n, a.seed, a.out)
    by = {}
    for l in t["links"]:
        by[l["type"]] = by.get(l["type"], 0) + 1
    print(f"{a.n} reports -> {a.out}")
    dec = {}
    for d in t["decoys"]:
        dec[d["type"]] = dec.get(d["type"], 0) + 1
    print("direct links:", by, "| indirect:", len(t["indirect_links"]), "| decoys:", dec)


if __name__ == "__main__":
    main()
