"""Build static dashboard data from manually supplied observations. No network access."""
from __future__ import annotations

import csv
import json
from datetime import datetime, date, time, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo
import numpy as np
from sklearn.ensemble import HistGradientBoostingRegressor, HistGradientBoostingClassifier
from sklearn.metrics import mean_pinball_loss, brier_score_loss
from sklearn.model_selection import TimeSeriesSplit

ROOT = Path(__file__).resolve().parents[1]
LONDON = ZoneInfo("Europe/London")
UTC = timezone.utc
OUT = ROOT / "site/data"
QUANTILES = (0.1, 0.5, 0.9)


def read_rows(path):
    if not path.exists() or not path.stat().st_size:
        return []
    rows = {}
    with path.open(encoding="utf-8-sig", newline="") as f:
        for raw in csv.DictReader(f):
            r = {k.strip().lower(): v for k, v in raw.items() if k}
            def pick(*keys):
                return next((r[k] for k in keys if r.get(k) not in (None, "")), None)
            try:
                t = datetime.fromisoformat(pick("observed_at_utc", "observed_at", "timestamp", "timestamp_utc").replace("Z", "+00:00"))
                if t.tzinfo is None:
                    t = t.replace(tzinfo=UTC)
                t = t.astimezone(UTC)
                wing = pick("wing_id")
                floor = int(pick("floor_level", "floor"))
                occ = int(pick("occupied_seats", "occupied"))
                cap = int(pick("capacity_seats", "capacity"))
                if not wing or floor not in range(1, 5) or cap <= 0 or not 0 <= occ <= cap:
                    continue
                rows[(t, wing)] = (t, wing, floor, occ, cap)
            except (ValueError, TypeError, AttributeError, OverflowError):
                continue
    return sorted(rows.values())


def calendar():
    return json.loads((ROOT / "data/calendar.json").read_text(encoding="utf8"))


def calendar_state(day, cal):
    term = next((p for p in cal["terms"] if p["start"] <= day.isoformat() <= p["end"]), None)
    exam = any(p["start"] <= day.isoformat() <= p["end"] for p in cal["exams"])
    since = (day-date.fromisoformat(term["start"])).days if term else 0
    until = (date.fromisoformat(term["end"])-day).days if term else 0
    return term, exam, since, until


def features(t, wing_index, cal):
    local = t.astimezone(LONDON)
    term, exam, since, until = calendar_state(local.date(), cal)
    hour = local.hour + local.minute / 60
    return [hour, np.sin(2*np.pi*hour/24), np.cos(2*np.pi*hour/24),
            local.weekday(), int(local.weekday() >= 5), int(bool(term)),
            int(exam), since//7, since, until, wing_index]


def baseline(t, cal):
    local = t.astimezone(LONDON)
    term, exam, _, _ = calendar_state(local.date(), cal)
    hour = local.hour + local.minute/60
    # Illustrative prior, not measured opening hours or actual occupancy.
    peak = np.exp(-((hour-14)/5.0)**2)
    q = float(np.clip(0.08 + (0.48 if term else 0.23)*peak
                      + (0.16 if exam else 0)*peak
                      - (0.08 if local.weekday() >= 5 else 0), .02, .95))
    return [max(0,q-.18),q,min(1,q+.18),float(np.clip((q-.65)*2, .02, .9))]


def train(rows, wings, cal):
    if not rows or (rows[-1][0]-rows[0][0]).total_seconds() < 14*86400:
        return None, "cold_start"
    index = {w:i for i,w in enumerate(wings)}
    x = np.array([features(r[0],index[r[1]],cal) for r in rows])
    y = np.array([r[3]/r[4] for r in rows])
    # Split distinct timestamps so simultaneous wings never straddle folds.
    stamps = sorted(set(r[0] for r in rows))
    if len(stamps) < 50 or len(set(y >= .9)) < 2:
        return None, "cold_start"
    stamp_index = {t:i for i,t in enumerate(stamps)}
    groups = np.array([stamp_index[r[0]] for r in rows])
    def fit(mask):
        regs = [HistGradientBoostingRegressor(loss="quantile", quantile=q,
                 max_iter=80, max_leaf_nodes=15, random_state=42).fit(x[mask],y[mask])
                for q in QUANTILES]
        labels = (y[mask] >= .9).astype(int)
        clf = HistGradientBoostingClassifier(max_iter=80,max_leaf_nodes=15,random_state=42).fit(x[mask],labels) if len(np.unique(labels)) > 1 else None
        return regs, clf, float(labels.mean())
    scores = []
    for a,b in TimeSeriesSplit(n_splits=3).split(stamps):
        tr, va = np.isin(groups,a), np.isin(groups,b)
        regs, clf, prior = fit(tr)
        pred = np.sort(np.clip(np.column_stack([m.predict(x[va]) for m in regs]),0,1),axis=1)
        prob = clf.predict_proba(x[va])[:,1] if clf else np.full(va.sum(),prior)
        scores.append({"pinball":float(np.mean([mean_pinball_loss(y[va],pred[:,i],alpha=q) for i,q in enumerate(QUANTILES)])),
                       "brier":float(brier_score_loss(y[va]>=.9,prob))})
    return fit(np.ones(len(y),dtype=bool)), "trained"


def scope_keys(wing, floor):
    return ("building", f"floor_{floor}", wing)


def iso(t):
    return t.astimezone(UTC).isoformat(timespec="seconds").replace("+00:00","Z")


def academic_bounds(now):
    local = now.astimezone(LONDON)
    year = local.year if local.month >= 9 else local.year-1
    return date(year,9,1), date(year+1,9,1)


def history(rows):
    # First aggregate each snapshot by scope, then average snapshots in time buckets.
    snapshots = {}
    for t,w,f,o,c in rows:
        for scope in scope_keys(w,f):
            key = (scope,t)
            a,b = snapshots.get(key,(0,0))
            snapshots[key] = (a+o,b+c)
    result = {}
    for resolution, seconds in [("quarter",900),("hour",3600),("sixhour",21600),("day",86400)]:
        buckets = {}
        for (scope,t),(o,c) in snapshots.items():
            # Daily buckets use London midnight including DST.
            if resolution == "day":
                dt = datetime.combine(t.astimezone(LONDON).date(),time(),LONDON).astimezone(UTC)
            else:
                dt = datetime.fromtimestamp(int(t.timestamp())//seconds*seconds,UTC)
            buckets.setdefault((scope,dt),[]).append((o,c))
        scopes = {}
        for (scope,t), vals in sorted(buckets.items()):
            ratios = [o/c for o,c in vals]
            scopes.setdefault(scope,[]).append({"t":iso(t),"y":sum(ratios)/len(ratios),
                                                "max":max(ratios),"n":len(vals)})
        result[resolution] = scopes
    return result


def predict_times(times, wings, inventory, model, cal):
    if not times:
        return {}
    # Batched inference avoids one model call per plotted point.
    x = np.array([features(t,i,cal) for t in times for i,w in enumerate(wings)])
    if model:
        regs,clf,prior = model
        qs = np.sort(np.clip(np.column_stack([m.predict(x) for m in regs]),0,1),axis=1)
        ps = clf.predict_proba(x)[:,1] if clf else np.full(len(x),prior)
        values = np.column_stack([qs,ps])
    else:
        values = np.array([baseline(t,cal) for t in times for w in wings])
    out = {s:[] for s in ["building"]+[f"floor_{f}" for f in sorted(set(inventory[w] for w in wings))]+wings}
    for j,t in enumerate(times):
        group = {}
        for i,w in enumerate(wings):
            v = values[j*len(wings)+i]
            for scope in scope_keys(w,inventory[w]):
                weight = inventory.get("_capacity",{}).get(w,1)
                group.setdefault(scope,[]).append((v,weight))
        for scope, entries in group.items():
            avg = np.average(np.array([v for v,c in entries]),axis=0,weights=[c for v,c in entries])
            out[scope].append({"t":iso(t),"q10":float(avg[0]),"q50":float(avg[1]),"q90":float(avg[2]),"p_full_90":float(avg[3])})
    return out


def main():
    now = datetime.now(UTC).replace(second=0,microsecond=0)
    rows = [r for r in read_rows(ROOT/"data/occupancy.csv") if r[0] <= now]
    cal = calendar()
    # Display familiar wings even with no actual observations.
    inventory = {f"l{f}_{d}":f for f in (1,3,4) for d in ("north","east","south","west")}
    inventory.update({"l2_east":2,"l2_south":2,"l2_cafe":2})
    inventory.update({r[1]:r[2] for r in rows})
    wings = sorted(inventory)
    model, status = train(rows,wings,cal)
    inv = dict(inventory)
    inv["_capacity"] = {w:next((r[4] for r in reversed(rows) if r[1]==w),1) for w in wings}
    start,end = academic_bounds(now)
    first = datetime.combine(start,time(),LONDON).astimezone(UTC)
    last = datetime.combine(end,time(),LONDON).astimezone(UTC)
    quarter = now.replace(minute=now.minute//15*15)
    near_times = [quarter+timedelta(minutes=15*i) for i in range(193)]
    # Daily projections cover the academic year, including missing historical periods.
    projection_start = min(start, now.astimezone(LONDON).date()-timedelta(days=35))
    projection_end = max(end, now.astimezone(LONDON).date()+timedelta(days=3))
    days = [projection_start+timedelta(days=i) for i in range((projection_end-projection_start).days)]
    samples = [datetime.combine(d,time(h),LONDON).astimezone(UTC) for d in days for h in (8,10,12,14,16,18,20,22)]
    daily_samples = predict_times(samples,wings,inv,model,cal)
    daily = {}
    for scope, pts in daily_samples.items():
        daily[scope] = []
        for i,d in enumerate(days):
            block = pts[i*8:(i+1)*8]
            daily[scope].append({"t":iso(datetime.combine(d,time(),LONDON)),
                 **{k:float(np.mean([p[k] for p in block])) for k in ("q10","q50","q90","p_full_90")}})
    near = predict_times(near_times,wings,inv,model,cal)
    hist = history(rows)
    meta = {"generated_at":iso(now),"last_observation_at":iso(rows[-1][0]) if rows else None,
            "total_rows":len(rows),"has_actual_data":bool(rows),"model_status":status,
            "mode":"trained" if model else ("cold_start" if rows else "prediction_only"),
            "prediction_only_reason":None if model else "Insufficient history or saturation examples",
            "wings":[{"id":w,"floor":inventory[w]} for w in wings],
            "academic_start":iso(first),"academic_end":iso(last),"calendar":cal}
    OUT.mkdir(parents=True,exist_ok=True)
    for name,obj in [("meta",meta),("history",hist),("forecasts",{"mode":meta["mode"],"has_actual_data":bool(rows),"near":near,"daily":daily})]:
        (OUT/f"{name}.json").write_text(json.dumps(obj,separators=(",",":"),allow_nan=False),encoding="utf8")
    print(f"Generated {status}: {len(rows)} observations")


if __name__ == "__main__":
    main()
