#!/usr/bin/env python3
"""Synthetic model of amendment voting / AmendmentTable semantics.

Stdlib-only. This harness does NOT execute postfiatd and does not import
or run any upstream code; it re-implements the documented state
transitions in Python and checks them against literal expectations.
"""
import hashlib, json, re, sys

TF_GOT=0x00010000; TF_LOST=0x00020000
WEEK2=14*24*3600

def threshold(trusted, fix):
    if fix: return max(1,(trusted*67)//100)
    return max(1,(trusted*204)//256)

def passes(votes, trusted, fix):
    if votes is None: return False
    t=threshold(trusted,fix)
    if (not fix) or trusted==1: return votes>=t
    return votes>t

class Table:
    def __init__(self, supported=None, majority_time=WEEK2):
        # supported: {id:(name,vote)} vote in up/down/obsolete
        self.m={}; self.majority_time=majority_time
        self.unsupported_enabled=False; self.last_update=0
        self.first_unsupported=None
        for k,(name,vote) in (supported or {}).items():
            self.m[k]={"name":name,"vote":vote,"enabled":False,"supported":True}
    def add(self,k):
        return self.m.setdefault(k,{"name":"","vote":"down","enabled":False,"supported":False})
    def veto(self,k):
        s=self.add(k)
        if s["vote"]!="up": return False
        s["vote"]="down"; return True
    def unveto(self,k):
        s=self.m.get(k)
        if not s or s["vote"]!="down": return False
        s["vote"]="up"; return True
    def enable(self,k):
        s=self.add(k)
        if s["enabled"]: return False
        s["enabled"]=True
        if not s["supported"]: self.unsupported_enabled=True
        return True
    def is_enabled(self,k):
        s=self.m.get(k); return bool(s and s["enabled"])
    def is_supported(self,k):
        s=self.m.get(k); return bool(s and s["supported"])
    def do_validation(self,enabled):
        return sorted(k for k,s in self.m.items()
                      if s["supported"] and s["vote"]=="up" and k not in enabled)
    def get_desired(self): return self.do_validation(set())
    def do_voting(self,close,enabled,majorities,votes,trusted,fix):
        actions={}
        for k,s in self.m.items():
            if k in enabled: continue
            val=passes(votes.get(k),trusted,fix)
            led=k in majorities
            if val and not led and s["vote"]=="up": actions[k]=TF_GOT
            elif not val and led: actions[k]=TF_LOST
            elif led and majorities[k]+self.majority_time<=close and s["vote"]=="up":
                actions[k]=0
        return actions
    def need_validated(self,seq):
        u=lambda x:(x-1)&0xFFFFFFFF
        return (u(seq)//256)!=(u(self.last_update)//256)
    def do_validated(self,seq,enabled,majorities):
        for e in enabled: self.enable(e)
        self.last_update=seq; self.first_unsupported=None
        for h,t in majorities.items():
            s=self.add(h)
            if s["enabled"] or s["supported"]: continue
            if self.first_unsupported is None or self.first_unsupported>t:
                self.first_unsupported=t
        if self.first_unsupported is not None:
            self.first_unsupported+=self.majority_time
        return self.first_unsupported

class TrustedVotes:
    def __init__(self,trusted): self.r={k:{"up":[],"timeout":None} for k in trusted}
    def trust_changed(self,trusted):
        self.r={k:self.r.get(k,{"up":[],"timeout":None}) for k in trusted}
    def record(self,vals,close):
        # vals: {validator: list-or-None}; None = sfAmendments absent
        for pk,choices in vals.items():
            if pk not in self.r: continue
            self.r[pk]["timeout"]=close+24*3600
            self.r[pk]["up"]=list(choices) if choices is not None else []
        for v in self.r.values():
            if v["timeout"] is not None and close>v["timeout"]:
                v["timeout"]=None; v["up"]=[]
    def get_votes(self):
        avail=sum(1 for v in self.r.values() if v["timeout"] is not None)
        counts={}
        for v in self.r.values():
            for a in v["up"]: counts[a]=counts.get(a,0)+1
        return avail,counts

def apply_amendment(sle,amend,flags,parent_close,supported):
    """sle: None or {'amendments':[...],'majorities':[(id,close)] or None}
    Returns (result, new_sle, blocked)."""
    if sle is None: sle={"amendments":[],"majorities":None}
    else: sle={"amendments":list(sle["amendments"]),
               "majorities":None if sle["majorities"] is None else list(sle["majorities"])}
    if amend in sle["amendments"]: return "tefALREADY",sle,False
    got=bool(flags&TF_GOT); lost=bool(flags&TF_LOST)
    if got and lost: return "temINVALID_FLAG",sle,False
    new_maj=[]; found=False
    for mid,ct in (sle["majorities"] or []):
        if mid==amend:
            if got: return "tefALREADY",sle,False
            found=True
        else: new_maj.append((mid,ct))
    if not found and lost: return "tefALREADY",sle,False
    blocked=False
    if got: new_maj.append((amend,parent_close))
    elif not lost:
        sle["amendments"].append(amend)
        if not supported: blocked=True
    sle["majorities"]=new_maj if new_maj else None
    return "tesSUCCESS",sle,blocked

def get_enabled(sle):
    return set() if not sle else set(sle.get("amendments") or [])
def get_majorities(sle):
    if not sle or not sle.get("majorities"): return {}
    return {m:t for m,t in sle["majorities"]}
def parse_section(lines):
    out=[]
    for line in lines:
        m=re.match(r"^\s*([abcdefABCDEF0-9]{64})\s+(\S+)",line)
        if not m: raise ValueError(line)
        out.append((m.group(1).lower(),m.group(2)))
    return out

def T(**kw): return Table(**kw)
SUP={"a":("A","up"),"b":("B","down"),"c":("C","obsolete"),"d":("D","up")}

def seq(fn):
    t=T(supported=dict(SUP)); return fn(t)

CASES=[]
def case(cid,desc,actual,expected): CASES.append((cid,desc,actual,expected))

# threshold / passes (pre-fix 204/256 >=, post-fix 67/100 >)
case("thr01","pre-fix threshold 35 trusted",threshold(35,False),27)
case("thr03","pre-fix threshold 0 clamps to 1",threshold(0,False),1)
case("thr04","post-fix threshold 35",threshold(35,True),23)
case("thr05","post-fix threshold 100",threshold(100,True),67)
case("pas01","pre-fix equal threshold passes",passes(27,35,False),True)
case("pas03","post-fix equal threshold fails (strict >)",passes(23,35,True),False)
case("pas04","post-fix threshold+1 passes",passes(24,35,True),True)
case("pas05","post-fix single validator exception >=",(passes(1,1,True),threshold(1,True)),(True,1))
case("pas07","post-fix 67/100 fails, 68 passes",(passes(67,100,True),passes(68,100,True)),(False,True))

# veto / unveto / enable
case("vet01","veto up -> down true",seq(lambda t:(t.veto("a"),t.m["a"]["vote"])),(True,"down"))
case("vet02","veto already down false",seq(lambda t:t.veto("b")),False)
case("vet03","veto obsolete false, unchanged",seq(lambda t:(t.veto("c"),t.m["c"]["vote"])),(False,"obsolete"))
case("vet04","veto unknown false, creates down unsupported",
     seq(lambda t:(t.veto("z"),t.m["z"]["vote"],t.m["z"]["supported"])),(False,"down",False))
case("vet05","unveto down -> up true",seq(lambda t:(t.unveto("b"),t.m["b"]["vote"])),(True,"up"))
case("vet07","unveto unknown false, no entry",seq(lambda t:(t.unveto("z"),"z" in t.m)),(False,False))
case("ena01","enable supported true, no unsupported flag",
     seq(lambda t:(t.enable("a"),t.is_enabled("a"),t.unsupported_enabled)),(True,True,False))
case("ena02","enable twice second false",seq(lambda t:(t.enable("a"),t.enable("a"))),(True,False))
case("ena03","enable unknown sets unsupportedEnabled",
     seq(lambda t:(t.enable("z"),t.unsupported_enabled,t.is_supported("z"))),(True,True,False))

# doValidation / getDesired
case("val01","validation lists supported up not enabled, sorted",
     seq(lambda t:t.do_validation(set())),["a","d"])
case("val02","validation excludes already enabled",seq(lambda t:t.do_validation({"a"})),["d"])
case("val04","vetoed supported excluded from validation",
     seq(lambda t:(t.veto("a"),t.do_validation(set()))[1]),["d"])

# doVoting actions
def vote(close,enabled,maj,votes,trusted=35,fix=True):
    return seq(lambda t:t.do_voting(close,enabled,maj,votes,trusted,fix))
case("vot01","validator majority, no ledger majority, up -> tfGotMajority",
     vote(1000,set(),{},{"a":24}),{"a":TF_GOT})
case("vot02","got-majority suppressed when local vote down",
     vote(1000,set(),{},{"b":24}),{})
case("vot03","ledger majority, validators below -> tfLostMajority",
     vote(1000,set(),{"a":500},{"a":10}),{"a":TF_LOST})
case("vot04","lost-majority even when local vote down",
     vote(1000,set(),{"b":500},{"b":0}),{"b":TF_LOST})
case("vot05","majority held full majorityTime -> enable action 0",
     vote(500+WEEK2,set(),{"a":500},{"a":24}),{"a":0})
case("vot06","majority held one second short -> no action",
     vote(499+WEEK2,set(),{"a":500},{"a":24}),{})
case("vot07","held but local vote down -> no enable",
     vote(500+WEEK2,set(),{"b":500},{"b":24}),{})
case("vot08","already enabled skipped entirely",
     vote(500+WEEK2,{"a"},{"a":500},{"a":24}),{})
case("vot09","holding majority waiting -> no action",
     vote(1000,set(),{"a":500},{"a":24}),{})
case("vot11","lost-majority takes precedence over held-time enable",
     vote(500+WEEK2,set(),{"a":500},{"a":10}),{"a":TF_LOST})
case("vot12","pre-fix threshold drives got-majority at 27/35",
     vote(1000,set(),{},{"a":27},fix=False),{"a":TF_GOT})

# needValidatedLedger / doValidatedLedger
def need(last,seqn):
    t=T(); t.last_update=last; return t.need_validated(seqn)
case("nvl01","same 256-block no update needed",need(300,400),False)
case("nvl02","crossing 256 boundary needs update",need(256,257),True)
case("nvl04","512->513 crossing",need(512,513),True)
case("dvl01","unsupported majority sets firstUnsupportedExpected +2wk",
     seq(lambda t:t.do_validated(1000,set(),{"z":500})),500+WEEK2)
case("dvl02","earliest unsupported majority wins",
     seq(lambda t:t.do_validated(1000,set(),{"z":900,"y":500})),500+WEEK2)
case("dvl04","enabled in validated ledger enables + majority entry skipped",
     seq(lambda t:(t.do_validated(1000,{"z"},{"z":500}),t.is_enabled("z"),t.first_unsupported)),
     (None,True,None))
case("dvl05","expectation resets when majority disappears",
     seq(lambda t:(t.do_validated(1000,set(),{"z":500}),t.do_validated(2000,set(),{}))[1]),None)

# TrustedVotes
def tv(fn):
    v=TrustedVotes(["v1","v2","v3"]); return fn(v)
case("trv01","record trusted votes counts + available",
     tv(lambda v:(v.record({"v1":["a"],"v2":["a","b"]},1000),v.get_votes())[1]),
     (2,{"a":2,"b":1}))
case("trv02","untrusted validation ignored",
     tv(lambda v:(v.record({"vx":["a"]},1000),v.get_votes())[1]),(0,{}))
case("trv03","absent sfAmendments clears upvotes, still available",
     tv(lambda v:(v.record({"v1":["a"]},1000),v.record({"v1":None},2000),v.get_votes())[2]),
     (1,{}))
case("trv04","votes expire strictly after 24h timeout",
     tv(lambda v:(v.record({"v1":["a"]},1000),
                  v.record({},1000+24*3600),v.get_votes(),
                  v.record({},1001+24*3600),v.get_votes())[2:5:2]),
     ((1,{"a":1}),(0,{})))
case("trv05","trustChanged drops removed, adds empty, preserves kept",
     tv(lambda v:(v.record({"v1":["a"],"v2":["b"]},1000),
                  v.trust_changed(["v1","v9"]),v.get_votes())[2]),
     (1,{"a":1}))

# Change::applyAmendment ledger entry
case("chg01","got-majority inserts majority entry with parent close time",
     apply_amendment(None,"a",TF_GOT,777,True),
     ("tesSUCCESS",{"amendments":[],"majorities":[("a",777)]},False))
case("chg02","lost-majority removes entry, field absent when empty",
     apply_amendment({"amendments":[],"majorities":[("a",500)]},"a",TF_LOST,900,True),
     ("tesSUCCESS",{"amendments":[],"majorities":None},False))
case("chg03","no flags enables: appends sfAmendments, drops its majority",
     apply_amendment({"amendments":[],"majorities":[("a",500),("b",600)]},"a",0,900,True),
     ("tesSUCCESS",{"amendments":["a"],"majorities":[("b",600)]},False))
case("chg04","enable unsupported amendment flags blocked",
     apply_amendment(None,"z",0,900,False),
     ("tesSUCCESS",{"amendments":["z"],"majorities":None},True))
case("chg05","already enabled -> tefALREADY before flag check",
     apply_amendment({"amendments":["a"],"majorities":None},"a",TF_GOT|TF_LOST,900,True)[0],
     "tefALREADY")
case("chg06","both majority flags -> temINVALID_FLAG",
     apply_amendment(None,"a",TF_GOT|TF_LOST,900,True)[0],"temINVALID_FLAG")
case("chg07","got-majority when majority already recorded -> tefALREADY",
     apply_amendment({"amendments":[],"majorities":[("a",500)]},"a",TF_GOT,900,True)[0],
     "tefALREADY")
case("chg08","lost-majority with no recorded majority -> tefALREADY",
     apply_amendment(None,"a",TF_LOST,900,True)[0],"tefALREADY")
case("chg09","other majorities pass through on got-majority",
     apply_amendment({"amendments":[],"majorities":[("b",600)]},"a",TF_GOT,777,True)[1],
     {"amendments":[],"majorities":[("b",600),("a",777)]})

# ledger-entry readers / config parse
case("led02","getEnabledAmendments reads sfAmendments",
     get_enabled({"amendments":["a","b"]}),{"a","b"})
case("led03","getMajorityAmendments maps id to close time",
     get_majorities({"majorities":[("a",500),("b",600)]}),{"a":500,"b":600})
case("led04","getMajorityAmendments absent field empty",get_majorities({"amendments":[]}),{})
case("cfg01","config section line parses 64-hex id + name",
     parse_section(["  "+"AB"*32+"  SomeFeature"]),[("ab"*32,"SomeFeature")])
def cfg_bad():
    try: parse_section(["not-a-valid-line"]); return "no-error"
    except ValueError: return "ValueError"
case("cfg02","malformed config line rejected",cfg_bad(),"ValueError")

def norm(x):
    if isinstance(x,set): return sorted(x)
    if isinstance(x,tuple): return [norm(i) for i in x]
    if isinstance(x,dict): return {k:norm(v) for k,v in x.items()}
    if isinstance(x,list): return [norm(i) for i in x]
    return x

def main():
    results=[]; passed=0
    print("amendment-voting synthetic harness (stdlib only; does not execute postfiatd)")
    for cid,desc,actual,expected in CASES:
        ok=norm(actual)==norm(expected); passed+=ok
        results.append({"id":cid,"description":desc,"actual":norm(actual),
                        "expected":norm(expected),"pass":ok})
        print(f"{'PASS' if ok else 'FAIL'} {cid} {desc}")
    digest=hashlib.sha256(json.dumps(results,sort_keys=True,
        separators=(",",":")).encode()).hexdigest()
    print(f"passed {passed}/{len(CASES)}")
    print(f"digest sha256 {digest}")
    if len(sys.argv)>1:
        doc={"harness":"amendment-voting synthetic model",
             "executes_postfiatd":False,"passed":passed,"total":len(CASES),
             "digest_sha256":digest,"results":results}
        with open(sys.argv[1],"w") as f:
            json.dump(doc,f,indent=2,sort_keys=True); f.write("\n")
    return 0 if passed==len(CASES) else 1

if __name__=="__main__":
    sys.exit(main())
