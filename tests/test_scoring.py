import sys; sys.path.insert(0,'.')
from agent.confluence import weighted_score, _tier
from agent import skip_log
from pathlib import Path
import tempfile, time
def pl(**kw):
    names=["Tren","On-chain","Rezim","Katalis","Kekuatan relatif","Posisi","Timing"]
    mand={"Tren","On-chain","Katalis"}
    return [[n, kw.get(n, True), "", n in mand, True] for n in names]
assert weighted_score(pl())==1.0
assert weighted_score(pl(Rezim=False)) < weighted_score(pl(Timing=False)), "rezim bobot > timing"
assert _tier(pl(), [], {})=="high"
assert _tier(pl(Timing=None), [], {})!="high", "data kosong bukan HIGH"
assert _tier(pl(Posisi=False), [], {})=="low", "1 lemah = moderate"
assert _tier(pl(Posisi=False, Timing=False), [], {})=="skip", "2 lemah = skip"
assert _tier(pl(), ["veto"], {})=="skip"
# skip log
with tempfile.TemporaryDirectory() as d:
    path=Path(d)/"skips.json"; now=int(time.time()*1000)
    class A: market="crypto"
    by={"ETH/USDT":{"asset":A(),"tech":{"price":100.0}}}
    sig=[{"symbol":"ETH/USDT","direction":"bullish","conviction":"skip","confluence":{"score":-0.2,"veto":["funding terlalu ramai"],"checks":[]}}]
    assert skip_log.record(sig, by, path, now-8*86400000)==1
    assert skip_log.record(sig, by, path, now-8*86400000)==0  # dedupe harian
    by["ETH/USDT"]["tech"]["price"]=110.0
    sk=skip_log.evaluate(by, path, now)
    assert sk["n_7d"]==1 and sk["profitable_7d_pct"]==100.0, sk
    rp=Path(d)/"run.json"
    for i in range(7):
        streak=skip_log.note_run(0, rp, now-(6-i)*86400000)
    assert streak==7, streak
print("ALL TESTS PASS")
